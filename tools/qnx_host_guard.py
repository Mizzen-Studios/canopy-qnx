#!/usr/bin/python3
"""One Linux host admission gate for trusted, direct-descendant workloads."""
import argparse
from contextlib import contextmanager
import ctypes
import fcntl
import json
import os
from pathlib import Path
import select
import signal
import stat
import subprocess
import sys
import tempfile
import time
import uuid

HOST = Path("/home/ubuntu/qnx-host")
LOCK = HOST / "native-test.lock"
STATE = HOST / "lease-guard-v1"
ATTEMPT = "QNX_HOST_GUARD_ATTEMPT"
REFUSED, UNRESOLVED = 75, 76
PR_SET_CHILD_SUBREAPER = 36
GRACE, TEARDOWN = 0.6, 5.0


class Refused(RuntimeError):
    pass


def clock():
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def boot():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def identity(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return int(fields[1]), int(fields[19])  # ppid and starttime


def put(path, value):
    # Persist both the new contents and the rename before considering it durable.
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(temporary).unlink(missing_ok=True)


class Store:
    def __init__(self, lock, state):
        self.lock = lock
        self.state = state
        self.journal = state / "guard.json"

    def check_dir(self):
        info = self.state.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise Refused("guard state directory must be private and owned by this UID")

    @contextmanager
    def held(self):
        self.check_dir()
        fd = os.open(self.lock, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            info, current = os.fstat(fd), self.lock.lstat()
            key = [info.st_dev, info.st_ino]
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                    key != [current.st_dev, current.st_ino]):
                raise Refused("canonical lock inode changed or is not a regular file")
            yield {"version": 1, "lock": key, "state": "idle"}, fd
        finally:
            os.close(fd)

    def read(self):
        self.check_dir()
        info = self.journal.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise Refused("invalid journal ownership or mode")
        return json.loads(self.journal.read_text())

    def require(self):
        # Valid only for trusted payload code in this guardian's process tree;
        # a copied environment alone cannot authenticate a detached launch.
        entry = self.read()
        if (entry.get("state") != "unresolved" or entry.get("boot") != boot() or
                entry.get("version") != 1 or not os.environ.get(ATTEMPT) or
                entry.get("attempt") != os.environ[ATTEMPT]):
            raise Refused("no matching active guard attempt")
        info = self.lock.lstat()
        if not stat.S_ISREG(info.st_mode) or entry["lock"] != [info.st_dev, info.st_ino]:
            raise Refused("guard lock inode changed")
        pid = os.getppid()
        while pid > 1:
            parent, birth = identity(pid)
            if pid == entry["guardian_pid"] and birth == entry["guardian_birth"]:
                return
            pid = parent
        raise Refused("not a descendant of the guarded owner")


def signal_children(sig):
    # Only direct children are signalled. Killing a parent causes its orphans
    # to become direct children of this subreaper, including setsid() daemons.
    # No waitpid between the snapshot and signalling: unreaped child PIDs
    # cannot be reused. Repeat to catch reparenting and concurrent exits.
    for raw in Path("/proc/thread-self/children").read_text().split():
        pid = int(raw)
        try:
            fd = os.pidfd_open(pid)
        except ProcessLookupError:
            continue
        try:
            if identity(pid)[0] == os.getpid():
                signal.pidfd_send_signal(fd, sig)
        except (FileNotFoundError, ProcessLookupError):
            pass
        finally:
            os.close(fd)


def supervise(store, seconds, argv, caller):
    stop = False

    def stopping(signum, frame):
        nonlocal stop
        stop = True

    for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, stopping)
    rc = ctypes.CDLL(None, use_errno=True).prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0)
    if rc:
        raise OSError(ctypes.get_errno(), "cannot establish Linux subreaper")
    watch = select.poll()
    if "Pid:" not in Path(f"/proc/self/fdinfo/{caller}").read_text():
        raise Refused("caller descriptor is not a pidfd")
    watch.register(caller, select.POLLIN)
    with store.held() as (idle, lock_fd):
        if store.read() != idle:
            raise Refused("journal is unresolved or invalid; no new dispatch")
        claim = {**idle, "state": "unresolved", "attempt": uuid.uuid4().hex,
                 "boot": boot(), "guardian_pid": os.getpid(),
                 "guardian_birth": identity(os.getpid())[1]}
        put(store.journal, claim)

        def finish(status, verdict):
            put(store.state / (claim["attempt"] + ".json"),
                {"claim": claim, "verdict": verdict, "status": status})
            put(store.journal, idle)
            return status

        if stop or watch.poll(0):
            return finish(125, "not-dispatched")
        end = clock() + seconds
        # Fork without a synchronous exec handshake so a stalled filesystem
        # during exec cannot stop the guardian from enforcing its deadline.
        try:
            leader = os.fork()
        except OSError:
            return finish(125, "not-dispatched")
        if leader == 0:
            try:
                os.close(lock_fd)
                os.close(caller)
                for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGPIPE):
                    signal.signal(signum, signal.SIG_DFL)
                os.execvpe(argv[0], argv, {**os.environ, ATTEMPT: claim["attempt"]})
            except BaseException:
                os._exit(125)
        leader_rc = None
        teardown = None
        reason = 0
        term_sent = False
        while True:
            now = clock()
            if teardown is None:
                if stop or watch.poll(0):
                    reason = 125
                elif now >= end:
                    reason = 124
                elif leader_rc is not None:
                    reason = 125  # unexpected residual children
                if reason:
                    teardown = min(now, end)
            if teardown is not None and now >= teardown + TEARDOWN:
                # Kernel-stuck children, or an incomplete census: keep the
                # durable blocker even when this guardian has to exit.
                return UNRESOLVED
            try:
                child, status = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:  # ECHILD is the only normal release proof.
                if leader_rc is None:
                    return UNRESOLVED
                return finish(reason or (leader_rc if leader_rc >= 0 else 128 - leader_rc), "reaped")
            if child == leader:
                leader_rc = os.waitstatus_to_exitcode(status)
                # First check for ECHILD; an ordinary exit is not teardown.
                try:
                    os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
                except ChildProcessError:
                    return finish(reason or (leader_rc if leader_rc >= 0 else 128 - leader_rc), "reaped")
            if teardown is not None:
                if now >= teardown + GRACE:
                    signal_children(signal.SIGKILL)
                elif not term_sent:
                    signal_children(signal.SIGTERM)
                    term_sent = True
            if not child:
                time.sleep(0.025)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-lock", type=Path)
    parser.add_argument("--fixture-state", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("require")
    sub.add_parser("check-idle")
    sub.add_parser("bootstrap-fixture")
    for name in ("run", "_guardian"):
        run = sub.add_parser(name)
        run.add_argument("--seconds", type=int, required=True)
        if name == "run":
            run.add_argument("--log", type=Path, required=True)
        else:
            run.add_argument("--caller", type=int, required=True)
        run.add_argument("argv", nargs=argparse.REMAINDER)
    a = parser.parse_args()
    fixture = a.fixture_lock is not None and a.fixture_state is not None
    if not fixture and (a.fixture_lock is not None or a.fixture_state is not None):
        parser.error("fixture lock and state must be supplied together")
    if fixture and any(path.resolve().is_relative_to(HOST.resolve())
                       for path in (a.fixture_lock, a.fixture_state)):
        parser.error("no fixture override inside the production host tree")
    if a.action == "bootstrap-fixture" and not fixture:
        parser.error("production state is provisioned only at coordinated cutover")
    store = Store(a.fixture_lock or LOCK, a.fixture_state or STATE)
    try:
        if a.action == "require":
            store.require()
            return 0
        if a.action in {"bootstrap-fixture", "check-idle"}:
            with store.held() as (idle, _):
                if a.action == "bootstrap-fixture":
                    if os.path.lexists(store.journal):
                        raise Refused("refusing to overwrite existing journal")
                    put(store.journal, idle)
                elif store.read() != idle:
                    raise Refused("journal not idle")
            return 0
        cmd = a.argv[1:] if a.argv[:1] == ["--"] else a.argv
        if not cmd or not 1 <= a.seconds <= 1800:
            parser.error("expected a direct command and 1–1800 seconds")
        if a.action == "_guardian":
            return supervise(store, a.seconds, cmd, a.caller)
        fd = os.pidfd_open(os.getpid())
        try:
            prefix = ["--fixture-lock", str(store.lock), "--fixture-state", str(store.state)] if fixture else []
            log = os.open(a.log, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(log, "wb") as output:
                worker = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), *prefix,
                                           "_guardian", "--seconds", str(a.seconds),
                                           "--caller", str(fd), "--", *cmd],
                                          start_new_session=True, pass_fds=(fd,), stdin=subprocess.DEVNULL,
                                          stdout=output, stderr=output)
            rc = worker.wait()
            return rc if rc >= 0 else UNRESOLVED
        finally:
            os.close(fd)
    except (OSError, Refused, ValueError, TypeError, AttributeError, KeyError) as exc:
        print(f"guard: {exc}", file=sys.stderr)
        return REFUSED


if __name__ == "__main__":
    sys.exit(main())
