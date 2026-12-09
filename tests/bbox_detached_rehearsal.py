"""Opt-in synthetic-only detach, timeout and cleanup rehearsal for bounded_runner."""
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time

RUNNER = Path(__file__).resolve().parents[1] / "tools/bounded_runner.py"


def run(receipt):
    # Child defaults to TERM; parent joins it and refuses TERM itself. The
    # manager must enforce RuntimeMaxSec then SIGKILL the remaining main task.
    worker = """
import os, pathlib, signal, subprocess, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
p = subprocess.Popen(['/usr/bin/sleep', '120'], preexec_fn=lambda: signal.signal(signal.SIGTERM, signal.SIG_DFL))
pathlib.Path(sys.argv[1]).write_text(f'{os.getpid()} {p.pid}')
p.wait(timeout=16)
pathlib.Path(sys.argv[2]).write_text(str(p.returncode))
time.sleep(60)
"""
    pids, child_end = receipt / "pids", receipt / "child-end"
    submitter = """
import subprocess, sys, time
subprocess.run(sys.argv[1:], check=True)
print('submitted', flush=True)
time.sleep(60)
"""
    controller = subprocess.Popen([sys.executable, "-c", submitter, sys.executable, str(RUNNER),
                                   "launch", str(receipt), "--seconds", "6", "--", sys.executable,
                                   "-c", worker, str(pids), str(child_end)],
                                  stdout=subprocess.PIPE)
    unit = None
    try:
        if not select.select([controller.stdout], [], [], 8)[0]:
            raise RuntimeError("submission deadline")
        request = json.loads(controller.stdout.readline())
        unit = request["unit"]
        deadline = time.monotonic() + 3
        while not pids.is_file() or len(pids.read_text().split()) != 2:
            if time.monotonic() >= deadline:
                raise RuntimeError("fixture readiness deadline")
            time.sleep(.02)
        main_pid, child_pid = pids.read_text().split()
        group = Path("/sys/fs/cgroup") / json.loads((receipt / "started.json").read_text())["cgroup"].lstrip("/")
        controller.kill()
        assert controller.wait(2) == -signal.SIGKILL
        limits = dict(row.split("=", 1) for row in subprocess.check_output(
            ["systemctl", "--user", "show", unit, "-pCPUQuotaPerSecUSec", "-pMemoryMax",
             "-pMemorySwapMax", "-pRuntimeMaxUSec", "-pTimeoutStopUSec", "-pKillMode", "-pNice"],
            text=True, timeout=2).splitlines())
        assert limits == {"CPUQuotaPerSecUSec": "1s", "MemoryMax": "2147483648", "MemorySwapMax": "0",
                          "RuntimeMaxUSec": "6s", "TimeoutStopUSec": "10s",
                          "KillMode": "control-group", "Nice": "15"}, limits
        assert set((group / "cgroup.procs").read_text().split()) == {main_pid, child_pid}
        result = subprocess.run([sys.executable, str(RUNNER), "collect", str(receipt), "--wait", "22"],
                                timeout=24, capture_output=True, text=True)
        assert result.returncode == 1, result
        evidence = json.loads(result.stdout)
        assert evidence["terminal"] == {"SERVICE_RESULT": "timeout", "EXIT_CODE": "killed", "EXIT_STATUS": "KILL"}
        assert evidence["subtree_empty"] is True and child_end.read_text() == "-15"
        assert all(not Path("/proc", pid).exists() for pid in (main_pid, child_pid))
        print(json.dumps({"limits": limits, "terminal": evidence["terminal"], "submitter_sigkill": True,
                          "owned_pids_gone": True, "cleanup_basis": evidence["basis"]}))
    finally:
        if controller.poll() is None:
            controller.kill()
        controller.wait(2)
        if unit is None and (receipt / "request.json").is_file():
            unit = json.loads((receipt / "request.json").read_text())["unit"]
        if unit is not None:
            for verb in ("stop", "reset-failed"):
                subprocess.run(["systemctl", "--user", verb, unit], capture_output=True, timeout=13)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        sys.exit("usage: python3 tests/bbox_detached_rehearsal.py NEW_PRIVATE_RECEIPT")
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve())
