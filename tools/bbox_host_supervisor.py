"""Disposable systemd service rehearsal only; no command/target passthrough."""
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

CAPS = {
    "CPUQuota": "100%", "MemoryMax": "128M", "TasksMax": "16",
    "RuntimeMaxSec": "3s", "TimeoutStopSec": "1s", "KillMode": "control-group",
    "SendSIGKILL": "yes", "Restart": "no", "LimitFSIZE": "64K",
}


def cgroup():
    path = Path("/proc/self/cgroup").read_text().strip().removeprefix("0::")
    if not re.fullmatch(r"/[^\n]+/canopy-f1-host-[a-f0-9]{32}\.service", path):
        raise RuntimeError("unexpected fixture cgroup")
    return Path("/sys/fs/cgroup" + path)


def stop_receipt():
    group = cgroup()
    # systemd runs ExecStopPost in the same unit. A recursive zero cannot
    # occur while this verifier is alive: require the verifier alone.
    procs = group / "cgroup.procs"
    empty_except_self = (procs.read_text().split() == [str(os.getpid())]
                         and not any(p.is_dir() for p in group.iterdir()))
    print(json.dumps({"kind": "stop", "only_verifier": empty_except_self,
                      "service_result": os.environ["SERVICE_RESULT"]}), flush=True)
    return 0 if empty_except_self else 1


def fixture(mode):
    group = cgroup()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(44))
    child = subprocess.Popen([sys.executable, "-c",
                              "import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(30)"],
                             stdin=subprocess.DEVNULL)
    try:
        print(json.dumps({"kind": "ready", "main": os.getpid(), "child": child.pid,
                          "cgroup": str(group)}), flush=True)
        if mode == "timeout":
            time.sleep(30)
        # The controller owns the only write end. EOF is terminal, not a retry.
        return 43 if os.read(0, 1) else 42
    finally:
        child.kill()
        child.wait(timeout=0.5)


def controller(unit, mode, evidence):
    if not re.fullmatch(r"canopy-f1-host-[a-f0-9]{32}", unit) or mode not in ("timeout", "loss"):
        raise ValueError("invalid host fixture")
    read_fd, write_fd = os.pipe()
    try:
        script = str(Path(__file__).resolve())
        post = subprocess.list2cmdline([sys.executable, script, "stop"])
        with open(evidence, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as log:
            launch = subprocess.Popen([
                "systemd-run", "--user", "--quiet", "--wait", "--pipe", "--unit", unit,
                *(f"--property={k}={v}" for k, v in CAPS.items()),
                "--property=ExecStopPost=" + post,
                sys.executable, script, "fixture", mode,
            ], stdin=read_fd, stdout=log, stderr=log)
        os.close(read_fd)
        read_fd = None
        return launch.wait(timeout=12)
    finally:
        os.close(write_fd)
        if read_fd is not None:
            os.close(read_fd)


if __name__ == "__main__":
    if sys.argv[1:] == ["stop"]:
        sys.exit(stop_receipt())
    if sys.argv[1:] in (["fixture", "timeout"], ["fixture", "loss"]):
        sys.exit(fixture(sys.argv[2]))
    if len(sys.argv) == 5 and sys.argv[1] == "controller":
        sys.exit(controller(*sys.argv[2:]))
    sys.exit(2)
