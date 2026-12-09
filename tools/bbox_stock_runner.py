"""Guarded CANopy stock F1. Recorder mode needs coordinator one-use admission."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys
import time
import uuid

from .bbox_staging import StagingChannel
from .bbox_stock_accept import evidence, launch_and_arm, recover, run_stream
from .bbox_stock_observe import identity_query, open_capture, parse_identity, socket_drops
from .bbox_stock_plan import launch_argv
from .bbox_stock_preflight import ELFS, pinned_elf, stock_pins
from .bounded_runner import put
from .qnx_host_guard import ATTEMPT, HOST, STATE, boot

GUARD = HOST / "bin/qnx-host-guard"
QUEUES = HOST / "canopy-f1-queues.json"
SECONDS = 1020
PYTHON = "/usr/bin/python3"
REPO = Path(__file__).resolve().parents[1]
CGROUP = Path("/sys/fs/cgroup")
PROMPT = b"# "


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def scope_command(unit, command):
    # A scope registers the locally started process. Unlike a service, the
    # manager does not exec any worker. No manager RPC is made inside guard.
    return ["/usr/bin/systemd-run", "--user", "--scope", "--quiet", "--unit", unit,
            "-p", "CPUQuota=100%", "-p", "MemoryMax=2G", "-p", "MemorySwapMax=0",
            "-p", "TasksMax=64", "--", "/usr/bin/nice", "-n", "15", *command]


def caps(unit):
    rows = Path("/proc/self/cgroup").read_text().splitlines()
    require(len(rows) == 1 and rows[0].startswith("0::/"), "cgroup v2 required")
    relative = rows[0][3:]
    require(Path(relative).name == unit, "wrong scope")
    group = CGROUP / relative.lstrip("/")
    values = {k: (group / k).read_text().strip() for k in
              ("cpu.max", "memory.max", "memory.swap.max", "pids.max")}
    quota, period = values["cpu.max"].split()
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    require(0 < int(quota) <= int(period) and values["memory.max"] == "2147483648"
            and values["memory.swap.max"] == "0" and values["pids.max"] == "64"
            and nice >= 15 and "populated 1" in (group / "cgroup.events").read_text().splitlines(),
            "effective caps or populated scope not verified")
    return {"path": relative, "limits": values, "nice": nice}


def admission_check(guard):
    subprocess.run([*guard, "require"], check=True, timeout=4)
    token = os.environ.get(ATTEMPT, "")
    require(re.fullmatch("[a-f0-9]{32}", token), "missing attempt binding")
    return token


def private_directory(path):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
            and info.st_mode & 0o077 == 0, "private owned directory required")


def terminal_transfer(entry):
    """Recognize only reviewed EDU job kinds with a bound terminal result."""
    if not entry.name.endswith(".done"):
        return False
    result = entry.parent.parent / (entry.stem + ".result.json")
    try:
        for path in (entry, result):
            st = path.lstat()
            if not stat.S_ISREG(st.st_mode) or st.st_size > (1048576 if path == result else 65536) or st.st_nlink != 1:
                return False
        job, receipt = (json.loads(path.read_bytes()) for path in (entry, result))
        if (type(job) is not dict or type(receipt) is not dict
                or receipt.get("id") != entry.stem or receipt.get("status") != "DONE"
                or job.get("kind") != receipt.get("kind")):
            return False
        kind = job.get("kind")
        if kind == "send":
            text = job.get("text")
            return (isinstance(text, str) and text == receipt.get("text")
                    and isinstance(receipt.get("output"), str)
                    and hashlib.sha256(text.encode()).hexdigest() in
                    (REPO / "tools/bbox_edu_serial_commands.txt").read_text().splitlines())
        if kind == "guest-shutdown":
            return (set(job) == {"kind"} and isinstance(receipt.get("output"), str)
                    and "F2_GUEST_SHUTDOWN" in receipt["output"].splitlines())
        if kind == "fast-transfer":
            return (type(job.get("bytes")) is int and job["bytes"] >= 0
                    and type(receipt.get("bytes")) is int and job["bytes"] == receipt["bytes"]
                    and isinstance(job.get("sha256"), str)
                    and re.fullmatch(r"[0-9a-f]{64}", job["sha256"]) is not None
                    and job["sha256"] == receipt.get("sha256")
                    and receipt.get("verified_before_execution") is True
                    and receipt.get("integrity_method") == "guest-od-exact-byte-compare-host-sha256")
        return (type(job) is dict and type(receipt) is dict
                and job.get("kind") == receipt.get("kind") == "transfer"
                and receipt.get("id") == entry.stem and receipt.get("status") == "DONE"
                and type(receipt.get("bytes")) is int and receipt["bytes"] >= 0
                and isinstance(job.get("sha256"), str)
                and re.fullmatch(r"[0-9a-f]{64}", job["sha256"]) is not None
                and job["sha256"] == receipt.get("source_sha256")
                and all(isinstance(job.get(k), str) and job[k]
                        and job[k] == receipt.get(k) for k in ("source", "target")))
    except (OSError, ValueError):
        return False


ABANDONED_EDU_SHA = "d79f3a5f22235fc4e4bba4d2fa9117dfe91c6e6dc2ef4086d6f30f0c4417e789"
SDK_TERMINAL = (".sh.done", ".sh.failed-preserved", ".sh.cancelled-boot-emergency")


def abandoned_edu_transfer(entry, queue28):
    return (entry.parent == queue28 and entry.name == "edu_async-transfer.done"
            and entry.is_file() and not entry.is_symlink()
            and entry.stat().st_size <= 65536
            and hashlib.sha256(entry.read_bytes()).hexdigest() == ABANDONED_EDU_SHA)


def retired_sdk_listing(entries, reviewed_digest, retirement_verified, consumer_idle):
    """Only an independently reviewed full listing may admit retired SDK evidence."""
    if not retirement_verified or not consumer_idle or not reviewed_digest:
        return False
    rows = []
    for entry in sorted(entries):
        if (not entry.name.endswith(SDK_TERMINAL) or not entry.is_file()
                or entry.is_symlink() or entry.stat().st_size > 1048576):
            return False
        rows.append([entry.name, hashlib.sha256(entry.read_bytes()).hexdigest()])
    actual = hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
    return actual == reviewed_digest


def host_idle():
    # The coordinator owns completeness of the inventory and freezes old
    # entry points. Read-only snapshots cannot replace that freeze.
    st = QUEUES.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid()
            and st.st_mode & 0o077 == 0 and st.st_size <= 16384, "private queue inventory required")
    queues = json.loads(QUEUES.read_bytes())
    require(type(queues) is list and queues and len(queues) == len(set(queues))
            and all(type(q) is str and Path(q).is_absolute() and Path(q) != Path("/")
                    for q in queues), "absolute reviewed queue directories required")
    refusals = []
    for q in map(Path, queues):
        if not q.is_dir() or q.resolve() != q:
            refusals.append(f"queue missing or aliased: {q}")
            continue
        refusals.extend(f"unverified queue entry: {entry.name} ({q})"
                        for entry in sorted(q.iterdir())
                        if not terminal_transfer(entry)
                        and not abandoned_edu_transfer(entry, Path(queues[27]) if len(queues) == 32 else None))
    require(not refusals, "\n".join(refusals))
    for proc in Path("/proc").iterdir():
        if not proc.name.isdecimal():
            continue
        try:
            command = (proc / "comm").read_text().strip()
            argv0 = (proc / "cmdline").read_bytes().split(b"\0", 1)[0].rsplit(b"/", 1)[-1]
        except (FileNotFoundError, ProcessLookupError):
            continue
        except PermissionError:
            # Linux comm remains readable across users on the reviewed host.
            # If it was not read, the census is incomplete.
            raise RuntimeError("process census inaccessible")
        require(not command.startswith(("qemu-system", "qemu-kvm", "lkvm"))
                and not argv0.startswith((b"qemu-system", b"qemu-kvm", b"lkvm")),
                "conflicting VM process")


def stock_capture():
    link = subprocess.run(["/usr/sbin/ip", "-j", "-d", "link", "show", "dev", "vcan1"],
                          check=True, capture_output=True, timeout=3)
    rows = json.loads(link.stdout)
    require(len(rows) == 1 and rows[0].get("ifname") == "vcan1"
            and rows[0].get("linkinfo", {}).get("info_kind") == "vcan"
            and "UP" in rows[0].get("flags", []), "dedicated local vcan required")
    return open_capture(timestamp=True)


def read_prompt(fd, seconds, cap, *, prefix=b""):
    end = time.monotonic() + seconds
    data = bytearray(prefix)
    while not data.endswith(PROMPT) or (len(data) > 2 and data[-3] != 10):
        remaining = end - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            raise TimeoutError("stock serial prompt")
        chunk = os.read(fd, 8192)
        require(chunk, "stock serial EOF")
        data.extend(chunk)
        require(len(data) <= cap, "stock serial limit")
    return bytes(data)


class StockStaging(StagingChannel):
    """Exactly one shell prompt is consumed and restored on every exchange."""
    def _finish_reply(self, raw, end, cap):
        marker_body, tail = raw.rsplit(b"\n", 1)
        require(PROMPT.startswith(tail), "unexpected staging tail")
        read_prompt(self.reader, end - time.monotonic(), 2, prefix=tail)
        return marker_body + b"\n"


def control(channel, body):
    nonce = uuid.uuid4().hex.encode()
    marker = b"F1_OK_" + nonce
    wire = body + b" && printf '\\nF1_OK_%s\\n' '" + nonce + b"'\n"
    channel.exchange(wire, marker, 20)


def observe(channel):
    nonce = uuid.uuid4().hex.encode()
    canonical = identity_query(nonce)
    wire = canonical.rsplit(b"echo E", 1)[0] + b"printf '%s%s\\n' E " + nonce
    raw = channel._request(wire + b"\n", b"E" + nonce, 15, 8192)
    first, sep, tail = raw.partition(b"\n")
    require(sep and first.rstrip(b"\r") == wire, "stock identity echo mismatch")
    return parse_identity(PROMPT + canonical + b"\n" + tail + PROMPT, nonce)


def stage(channel, payloads, guest_dir, receipt):
    control(channel, b"umask 077; mkdir " + guest_dir.encode())
    deadline = time.monotonic() + 900
    report = {}
    with (receipt / "stage-events.jsonl").open("x") as events:
        for name, data in payloads:
            def log(row):
                events.write(json.dumps({"artifact": name, **row}) + "\n")
                events.flush()
                os.fsync(events.fileno())
            report[name] = channel.stage(data, guest_dir + "/" + name, log,
                                         deadline - time.monotonic())
    put(receipt / "staged.json", report)
    return report


@contextmanager
def child_serial(argv, receipt, *, pipe_diagnostics=False):
    with (receipt / "target-stderr.log").open("xb") as err:
        child = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE if pipe_diagnostics else err, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        try:
            os.set_blocking(child.stdout.fileno(), False)
            os.set_blocking(child.stdin.fileno(), False)
            yield child
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(3)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(1)
            if pipe_diagnostics:
                with child.stderr:
                    err.write(child.stderr.read(65537))
            put(receipt / "child-joined.json", {"returncode": child.returncode})
            child.stdin.close()
            child.stdout.close()


def transaction(guard, unit, receipt, *, prepare, idle, capture, inspect, recorder=False):
    """Shared transaction; production CLI supplies only hard-wired adapters."""
    token = admission_check(guard)
    limits = caps(unit)
    receipt.mkdir(mode=0o700)
    put(receipt / "started.json", {"boot": boot(), "attempt": token, "scope": limits})
    argv, payloads = prepare()
    idle()
    try:
        with capture() as bus:
            require(admission_check(guard) == token, "guard attempt changed")
            with child_serial(argv, receipt, pipe_diagnostics=recorder) as child:
                if recorder:
                    inspect(child, payloads, bus)
                else:
                    inspect(child, payloads)
            if recorder:
                require((receipt / "target-stderr.log").stat().st_size == 0, "target teardown diagnostics")
            else:
                require(socket_drops(bus) == 0, "capture dropped frames")
    finally:
        idle()
    put(receipt / "result.json", {"stage_and_observe": "verified",
        "recorder_evidence": "ready for desk and coordinator review" if recorder else "not requested",
        "native_f1_pass": False})


def consume_admission(path, receipt, expected):
    private_directory(path.parent)
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1
            and stat.S_IMODE(st.st_mode) == 0o600 and st.st_size <= 4096, "private one-use admission required")
    require(json.loads(path.read_bytes()) == expected, "admission does not bind this stock run")
    # Under the guard and coordinator's freeze. Rename makes this unavailable
    # to another attempt; cross-device moves fail closed. Do not reissue on failure.
    path.rename(receipt / "native-admission-consumed.json")
    for directory in (path.parent, receipt):
        fd = os.open(directory, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def stock_worker(unit, root, ifs, disk, elf_dir, recorder):
    receipt = root / "worker"
    qtest = receipt / "qtest"

    def prepare():
        source = subprocess.check_output(["/usr/bin/git", "rev-parse", "HEAD"], cwd=REPO,
                                         timeout=3, text=True).strip()
        require(re.fullmatch("[a-f0-9]{40}", source), "invalid source identity")
        subprocess.run(["/usr/bin/git", "diff", "--quiet", "HEAD", "--"], cwd=REPO,
                       check=True, timeout=3)
        pins = stock_pins(ifs, disk, qtest)
        del pins["launch_plan_only"]
        put(receipt / "image-pins.json", pins)
        files = [(spec[0].removeprefix("canopy-"), pinned_elf(elf_dir / spec[0], spec))
                 for spec in ELFS]
        if recorder:
            require(Path("/usr/bin/node").is_file(), "independent verifier unavailable")
        consume_admission(HOST / "canopy-f1-admission.json", receipt, {
            "version": 1, "boot": boot(), "source": source, "receipt": str(root), "ifs": str(ifs),
            "disk": str(disk), "elf_dir": str(elf_dir), "authorize_one_trigger": recorder})
        return launch_argv(str(ifs), str(disk), str(qtest)), [("bbox-probe", b"\0\xff"), *files]

    def inspect(child, payloads, bus=None):
        reader, writer = child.stdout.fileno(), child.stdin.fileno()
        evidence(receipt, "boot.serial", read_prompt(reader, 90, 65536))
        channel = StockStaging(reader, writer, allow_exact_echo=True)
        before = observe(channel)
        guest_dir = "/tmp/cb-" + uuid.uuid4().hex[:16]
        stage(channel, payloads, guest_dir, receipt)
        require(observe(channel) == before, "stock identity unstable")
        put(receipt / "observation.json", {"identity": before.__dict__, "guest_execution": False})
        if recorder:
            pid = launch_and_arm(channel, guest_dir, before, receipt)

            def sender():
                return subprocess.Popen([PYTHON, "-m", "tools.bbox_send", "vcan1", "--count", "2000"],
                                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})

            authorized = True

            def authorize(_action):
                nonlocal authorized
                require(authorized and (receipt / "native-admission-consumed.json").is_file(),
                        "trigger not authorized or already attempted")
                authorized = False

            result = run_stream(child, sender, bus, before, authorize, receipt)
            require(observe(channel) == type(before)(result["new_pid"], result["new_pid"],
                    before.io_sock_pid, before.driver_path), "post-capture process identity changed")
            recover(channel, pid, result, receipt)

    transaction([str(GUARD)], unit, receipt, prepare=prepare, idle=host_idle,
                capture=stock_capture, inspect=inspect, recorder=recorder)


def verify_terminal(root, state, unit, rc):
    receipt = root / "worker"
    start = json.loads((receipt / "started.json").read_bytes())
    token = start["attempt"]
    require(re.fullmatch("[a-f0-9]{32}", token), "invalid terminal attempt")
    terminal = json.loads((state / (token + ".json")).read_bytes())
    claim = terminal["claim"]
    require(claim["attempt"] == token and claim["boot"] == start["boot"] == boot()
            and terminal["verdict"] == "reaped" and terminal["status"] == rc,
            "guard verdict missing or mismatched")
    relative = start["scope"]["path"]
    require(relative.startswith("/") and Path(relative).name == unit
            and ".." not in Path(relative).parts, "invalid receipt scope")
    group = CGROUP / relative.lstrip("/")
    end = time.monotonic() + 3
    while group.exists():
        require(time.monotonic() < end, "previously populated scope still present")
        time.sleep(.05)
    put(root / "terminal.json", {"attempt": token, "guard": terminal,
                                 "verified_scope_removed": True, "returncode": rc})


def outer(guard, state, root, worker, *, seconds=SECONDS):
    private_directory(root.parent)
    root.mkdir(mode=0o700)
    unit = "canopy-stock-f1-" + uuid.uuid4().hex + ".scope"
    rc = subprocess.run(scope_command(unit, [*guard, "run", "--seconds", str(seconds),
                        "--log", str(root / "guard.log"), "--", *worker(unit)])).returncode
    if (root / "worker" / "started.json").exists():
        verify_terminal(root, state, unit, rc)
    if rc == 0:
        require((root / "terminal.json").is_file() and (root / "worker/result.json").is_file(),
                "successful result lacks durable cleanup proof")
    return rc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "_worker"))
    for name in ("receipt", "ifs", "disk", "elf_dir"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--unit")
    parser.add_argument("--recorder", action="store_true")
    a = parser.parse_args()
    os.umask(0o077)
    require(all(p.is_absolute() and p == p.resolve() for p in (a.receipt, a.ifs, a.disk, a.elf_dir)),
            "canonical absolute paths required")
    if a.action == "_worker":
        require(a.unit and re.fullmatch(r"canopy-stock-f1-[a-f0-9]{32}\.scope", a.unit), "invalid scope")
        stock_worker(a.unit, a.receipt, a.ifs, a.disk, a.elf_dir, a.recorder)
        return 0
    require(a.unit is None, "outer chooses scope")
    return outer([str(GUARD)], STATE, a.receipt,
                 lambda unit: [PYTHON, "-m", __spec__.name, "_worker", str(a.receipt),
                               str(a.ifs), str(a.disk), str(a.elf_dir), "--unit", unit, *(["--recorder"] if a.recorder else [])])


if __name__ == "__main__":
    sys.exit(main())
