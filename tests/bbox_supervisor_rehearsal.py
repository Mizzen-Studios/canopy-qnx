"""Opt-in: only disposable synthetic processes in uniquely named user units."""
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid

SCRIPT = Path(__file__).resolve().parents[1] / "tools/bbox_host_supervisor.py"


def systemctl(*args, check=True):
    return subprocess.run(["systemctl", "--user", *args], check=check, text=True,
                          capture_output=True, timeout=5).stdout


def until(read):
    end = time.monotonic() + 8
    while time.monotonic() < end:
        result = read()
        if result:
            return result
        time.sleep(.02)
    raise RuntimeError("bounded observation expired")


def rehearse(mode, directory):
    unit = "canopy-f1-host-" + uuid.uuid4().hex
    log = directory / (mode + ".jsonl")
    controller = subprocess.Popen([sys.executable, SCRIPT, "controller", unit, mode, log])

    def receipt(kind):
        if log.exists():
            for line in log.read_bytes().splitlines(keepends=True):
                if line.startswith(b"{") and line.endswith(b"\n"):
                    value = json.loads(line)
                    if value["kind"] == kind:
                        return value

    def properties(*names):
        return dict(row.split("=", 1) for row in systemctl(
            "show", unit, *["-p" + name for name in names]).splitlines())

    try:
        ready = until(lambda: receipt("ready"))
        group = Path(ready["cgroup"])
        assert set((group / "cgroup.procs").read_text().split()) == {
            str(ready["main"]), str(ready["child"])}
        live = properties("CPUQuotaPerSecUSec", "MemoryMax", "TasksMax", "RuntimeMaxUSec",
                          "TimeoutStopUSec", "KillMode")
        assert live == {"CPUQuotaPerSecUSec": "1s", "MemoryMax": "134217728",
                        "TasksMax": "16", "RuntimeMaxUSec": "3s", "TimeoutStopUSec": "1s",
                        "KillMode": "control-group"}, live
        if mode == "loss":
            controller.kill()
        rc = controller.wait(timeout=8)
        assert rc == (-9 if mode == "loss" else 1), rc
        stop = until(lambda: receipt("stop"))
        assert stop["only_verifier"] is True, stop
        assert stop["service_result"] == {"timeout": "timeout", "loss": "exit-code"}[mode], stop
        terminal = until(lambda: (row if (row := properties(
            "MainPID", "Result", "ActiveState", "ExecMainStatus"))["ActiveState"] == "failed" else None))
        assert terminal["Result"] == stop["service_result"] and terminal["MainPID"] == "0", terminal
        assert terminal["ExecMainStatus"] == {"timeout": "44", "loss": "42"}[mode], terminal
        assert not group.exists() and all(not Path(f"/proc/{ready[key]}").exists() for key in ("main", "child"))
        return {"mode": mode, "limits": live, "terminal": terminal,
                "verified_only_stop_verifier": True, "owned_pids_gone": True}
    finally:
        # Exact unique unit only, including when an assertion fails.
        systemctl("stop", unit, check=False)
        if controller.poll() is None:
            controller.kill()
        controller.wait(timeout=5)
        systemctl("reset-failed", unit, check=False)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        sys.exit("usage: python3 tests/bbox_supervisor_rehearsal.py NEW_PRIVATE_DIR (without -O)")
    output = Path(sys.argv[1])
    output.mkdir(mode=0o700)
    for mode in ("timeout", "loss"):
        print(json.dumps(rehearse(mode, output), sort_keys=True), flush=True)
