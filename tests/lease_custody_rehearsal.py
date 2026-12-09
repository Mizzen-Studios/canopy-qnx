"""Opt-in Linux user-systemd host-only rehearsal. No alternate lock or command."""
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

from tools import bounded_runner as runner
from tools.bbox_reap import pid_birth
from tools.lease_custodian import Custodian, Refused

MODULE = "tests.lease_custody_rehearsal"


def payload(receipt):
    child = subprocess.Popen(["sleep", "90"], start_new_session=True)
    ids = {str(pid): pid_birth(pid) for pid in (os.getpid(), child.pid)}
    runner.put(receipt / "identities.json", ids)
    # Never join the child here: systemd must stop the whole service tree.
    time.sleep(90)


def census(receipt):
    try:
        ids = runner.read(receipt / "identities.json")
    except FileNotFoundError:
        return None
    return ids if len(ids) == 2 else None


def custody(root, attempt):
    lock = Custodian(root / "fixture.lock", root)
    lock.run(attempt, 45, [sys.executable, "-m", MODULE, "_payload", str(root / attempt)],
             census, fixture_caps=True)


def controller(root, attempt):
    runner.launch(root / "outer", 80,
                  [sys.executable, "-m", MODULE, "_custody", str(root), attempt],
                  fixture_caps=True)
    time.sleep(90)


def until(get, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if result := get():
                return result
        except FileNotFoundError:
            pass
        time.sleep(0.05)
    raise AssertionError("fixture event did not arrive")


def refuse(lock, attempt, why):
    try:
        lock.run(attempt, 1, ["false"], census)
    except Refused as exc:
        assert why in str(exc), str(exc)
    else:
        raise AssertionError("unexpected admission")


def kill_unit(unit):
    subprocess.run(["systemctl", "--user", "kill", "--signal=KILL", "--kill-whom=all", unit],
                   check=True)


def stop_unit(unit):
    subprocess.run(["systemctl", "--user", "stop", unit], check=True)


def scenario(lose_custodian):
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="canopy-lease-fixture-") as tmp:
        root = Path(tmp)
        lock = Custodian(root / "fixture.lock", root)
        lock.lock.touch(mode=0o600, exist_ok=False)
        with lock._held() as idle:
            runner.put(lock.journal, idle)
        attempt, other = uuid4().hex, uuid4().hex
        receipt = root / attempt
        ctl = subprocess.Popen([sys.executable, "-m", MODULE, "_controller", tmp, attempt])
        outer, unit = None, None
        try:
            outer = until(lambda: runner.read(root / "outer/request.json"))["unit"]
            unit = until(lambda: runner.read(receipt / "request.json"))["unit"]
            ids = until(lambda: census(receipt))
            started = runner.read(receipt / "started.json")
            custodian = runner.read(root / "outer/started.json")
            assert not custodian["cgroup"].startswith(started["cgroup"] + "/")
            assert custodian["cgroup"] != started["cgroup"]
            assert until(lambda: runner.read(receipt / "launch.json"))["returncode"] == 0
            ctl.kill()
            ctl.wait(timeout=2)
            assert pid_birth(custodian["pid"]) is not None
            refuse(lock, other, "flock busy")
            if lose_custodian:
                kill_unit(outer)
                # An old plain-flock-only caller now could enter. A cooperating
                # caller still refuses even though the kernel lock is available.
                with lock.lock.open("r+") as probe:
                    until(lambda: try_flock(probe))
                assert all(pid_birth(int(pid)) == tick for pid, tick in ids.items())
                refuse(lock, other, "unresolved")
                assert not lock.recover(attempt, census)
            stop_unit(unit)
            if lose_custodian:
                refuse(lock, other, "unresolved")
                assert not lock.recover(attempt, lambda _: None)
                until(lambda: lock.recover(attempt, census))
            else:
                until(lambda: runner.read(lock.journal)["state"] == "idle")
            verdict = runner.read(receipt / "custody-verdict.json")
            assert verdict["status"] == "reaped" and verdict["census_size"] == 2
            assert all(pid_birth(int(pid)) != tick for pid, tick in ids.items())
            assert not (root / other).exists()
            # New entrant can take the physical lock only after the original
            # verdict and idle journal have both been published.
            until(lambda: unlocked_idle(lock))
            print(("custodian" if lose_custodian else "controller") +
                  " loss: concurrent refusal, positive teardown, lease reusable")
        finally:
            for log in (root / "outer/stderr-private.log", receipt / "stderr-private.log"):
                if log.is_file() and log.stat().st_size:
                    print(log.read_text(), file=sys.stderr)
            if ctl.poll() is None:
                ctl.kill()
                ctl.wait(timeout=2)
            for item in (unit, outer):
                if item:
                    subprocess.run(["systemctl", "--user", "stop", item],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def try_flock(file):
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def unlocked_idle(lock):
    try:
        with lock._held() as idle:
            return runner.read(lock.journal) == idle
    except Refused:
        return False


if __name__ == "__main__":
    if len(sys.argv) == 1:
        scenario(False)
        scenario(True)
    elif len(sys.argv) == 3 and sys.argv[1] == "_payload":
        payload(Path(sys.argv[2]))
    elif len(sys.argv) == 4 and sys.argv[1] in ("_custody", "_controller"):
        # Internal workers accept only this rehearsal's disposable workspace.
        root = Path(sys.argv[2]).resolve()
        assert root.parent == Path("/tmp")
        assert root.name.startswith("canopy-lease-fixture-")
        (custody if sys.argv[1] == "_custody" else controller)(root, sys.argv[3])
    else:
        raise SystemExit("run the module without arguments")
