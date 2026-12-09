"""Detached, capped user service with durable metadata and external reap proof."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

CGROUP = Path('/sys/fs/cgroup')


def put(path, value):
    tmp = path.with_name('.' + path.name + '-' + uuid.uuid4().hex)
    with tmp.open('x') as stream:
        json.dump(value, stream)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(path):
    return json.loads(path.read_text())


def fixture_command(argv):
    """Allow only shipped host-only entry points, never caller-provided code."""
    root = Path(__file__).resolve().parents[1]
    return (type(argv) is list and len(argv) >= 4
            and argv[0] == sys.executable
            and ((len(argv) == 5 and argv[1] == str(root / "tests/bbox_host_integration.py")
                  and argv[2] == "_worker")
                 or (argv[1:3] == ["-m", "tests.lease_custody_rehearsal"]
                     and argv[3] in ("_payload", "_custody", "_fd_service"))))


def launch(receipt, seconds, argv, env=None, cwd=None, *, fixture_caps=False, before_dispatch=None):
    if not fixture_caps or not fixture_command(argv):
        raise RuntimeError("retired raw dispatch; only fixed inert fixtures are allowed")
    receipt = receipt.resolve()
    cwd = Path(cwd or Path.cwd()).resolve()
    if not argv or not 1 <= seconds <= 1800:
        raise ValueError('expected command and runtime bound of 1–1800 seconds')
    os.umask(0o077)
    receipt.mkdir(mode=0o700, parents=True, exist_ok=False)
    unit = 'qnx-run-' + uuid.uuid4().hex + '.service'
    put(receipt / 'request.json', {'unit': unit, 'runtime_seconds': seconds})
    put(receipt / 'command-private.json', {'argv': argv, 'env': env or {}})
    entry = [sys.executable, str(Path(__file__).resolve())]
    # ExecStopPost is parsed by systemd, NOT by a shell.
    def quote(s):
        if any(ord(c) < 32 for c in s):
            raise ValueError('control character in service path')
        return '"' + s.replace('\\', '\\\\').replace('"', '\\"').replace('%', '%%').replace('$', '$$') + '"'
    stop = ' '.join(map(quote, [*entry, '_stop', str(receipt)]))
    extra = ['-p', 'TasksMax=16', '-p', 'LimitFSIZE=1M'] if fixture_caps else []
    cmd = ['systemd-run', '--user', '--quiet', '--unit=' + unit,
           '--working-directory=' + str(cwd).replace('%', '%%'), '--expand-environment=no',
           '-p', 'Type=exec', '-p', 'Restart=no', '-p', 'KillMode=control-group',
           '-p', 'SendSIGKILL=yes', '-p', 'TimeoutStartSec=15s',
           '-p', 'TimeoutStopSec=10s', '-p', f'RuntimeMaxSec={seconds}s',
           '-p', 'CPUQuota=100%', '-p', 'MemoryMax=2G', '-p', 'MemorySwapMax=0',
           '-p', 'Nice=15', '-p', 'UMask=0077', '-p', 'StandardInput=null',
           '-p', 'StandardOutput=null',
           '-p', 'StandardError=append:' + str(receipt / 'stderr-private.log').replace('%', '%%'),
           *extra, '-p', 'ExecStopPost=' + stop, '--', *entry, '_run', str(receipt)]
    if before_dispatch is not None:
        before_dispatch()
    try:
        submit = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except OSError:
        # Popen could not execute systemd-run; no request reached the manager.
        put(receipt / 'launch.json', {'status': 'NOT_DISPATCHED'})
        raise
    with submit:
        try:
            stdout, stderr = submit.communicate(timeout=25)
        except subprocess.TimeoutExpired:
            put(receipt / 'launch.json', {'status': 'UNCONFIRMED'})
            submit.kill()
            submit.communicate(timeout=2)
            raise
    outcome = subprocess.CompletedProcess(cmd, submit.returncode, stdout, stderr)
    put(receipt / 'launch.json', {'returncode': outcome.returncode, 'stderr': outcome.stderr})
    outcome.check_returncode()
    return unit


def worker(receipt):
    unit = read(receipt / 'request.json')['unit']
    rel = next(x[3:] for x in Path('/proc/self/cgroup').read_text().splitlines()
               if x.startswith('0::'))
    if not rel.startswith('/') or Path(rel).name != unit:
        raise RuntimeError('runner outside requested service subtree')
    events = (CGROUP / rel.lstrip('/') / 'cgroup.events').read_text().splitlines()
    if 'populated 1' not in events:
        raise RuntimeError('service subtree was not observed populated')
    put(receipt / 'started.json', {'cgroup': rel, 'populated': True, 'pid': os.getpid()})
    launch_config = read(receipt / 'command-private.json')
    argv = launch_config['argv']
    if not fixture_command(argv):
        raise RuntimeError('retired command refused')
    os.execve(argv[0], argv, {'PATH': '/usr/bin:/bin', 'PYTHONPATH': str(Path(__file__).resolve().parents[1]),
                           'XDG_RUNTIME_DIR': f'/run/user/{os.getuid()}'})


def stopped(receipt):
    values = {k: os.environ.get(k) for k in ('SERVICE_RESULT', 'EXIT_CODE', 'EXIT_STATUS')}
    # Positive stop-phase observation independently of cgroup removal.
    # Keep legacy collection semantics; a lane may require this extra proof.
    start = receipt / 'started.json'
    if start.is_file():
        rel = read(start)['cgroup']
        actual = Path('/proc/self/cgroup').read_text().splitlines()
        if '0::' + rel in actual and Path(rel).name == read(receipt / 'request.json')['unit']:
            group = CGROUP / rel.lstrip('/')
            only_self = ((group / 'cgroup.procs').read_text().split() == [str(os.getpid())]
                         and not any(path.is_dir() for path in group.iterdir()))
            put(receipt / 'stop-scope.json', {'cgroup': rel, 'verifier_only': only_self})
    put(receipt / 'terminal.json', values)


def collect(receipt):
    if (receipt / 'reaped.json').is_file():
        return read(receipt / 'reaped.json')
    req = read(receipt / 'request.json')
    start_file, end_file = receipt / 'started.json', receipt / 'terminal.json'
    if not start_file.is_file() or not end_file.is_file():
        return None
    start = read(start_file)
    rel = Path(start['cgroup'])
    if not rel.is_absolute() or '..' in rel.parts or rel.name != req['unit'] or not start['populated']:
        raise ValueError('invalid captured cgroup')
    path = CGROUP / rel.relative_to('/')
    try:
        events = (path / 'cgroup.events').read_text().splitlines()
    except FileNotFoundError:
        if path.exists():
            return None
        # A previously populated cgroup was removed by the kernel/manager.
        basis = 'captured-cgroup-removed'
    else:
        if 'populated 0' not in events:
            return None
        basis = 'cgroup.events-populated-0'
    result = {'unit': req['unit'], 'terminal': read(end_file), 'subtree_empty': True,
              'basis': basis}
    put(receipt / 'reaped.json', result)
    return result


def main():
    if len(sys.argv) == 3 and sys.argv[1] in ('_run', '_stop'):
        return (worker if sys.argv[1] == '_run' else stopped)(Path(sys.argv[2]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('launch', 'collect'))
    parser.add_argument('receipt', type=Path)
    parser.add_argument('--seconds', type=int, default=1800)
    parser.add_argument('--wait', type=int, default=0)
    args = sys.argv[1:]
    try:
        end = args.index('--')
    except ValueError:
        end = len(args)
    command = args[end+1:]
    opts = parser.parse_intermixed_args(args[:end])
    if opts.action == 'launch':
        print('Retired raw dispatch; no worker started', file=sys.stderr)
        return 75
    else:
        deadline = time.monotonic() + opts.wait
        while True:
            if (result := collect(opts.receipt)) is not None:
                print(json.dumps(result))
                return 0 if result['terminal'] == {
                    'SERVICE_RESULT': 'success', 'EXIT_CODE': 'exited', 'EXIT_STATUS': '0'} else 1
            if time.monotonic() >= deadline:
                print('Terminal state and subtree emptiness not yet verified', file=sys.stderr)
                return 2
            time.sleep(0.2)


if __name__ == '__main__':
    sys.exit(main())
