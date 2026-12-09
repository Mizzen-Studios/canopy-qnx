"""Disposable subprocess integration tests; no native or canonical resources."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

GUARD = Path(__file__).resolve().parents[1] / "tools/qnx_host_guard.py"
PY = sys.executable


@unittest.skipUnless(sys.platform == "linux" and hasattr(os, "pidfd_open"), "Linux pidfds required")
class GuardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.lock = self.root / "lock"
        self.lock.touch()
        self.inode = self.lock.stat().st_ino
        self.state = self.root / "state"
        self.state.mkdir(mode=0o700)
        self.journal = self.state / "guard.json"
        self.cmd = [PY, str(GUARD), "--fixture-lock", str(self.lock),
                    "--fixture-state", str(self.state)]
        self.assertEqual(self.call("bootstrap-fixture"), 0)

    def call(self, *args, **kwargs):
        return subprocess.run([*self.cmd, *args], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=4, **kwargs).returncode

    def raw_probe(self):
        return subprocess.run(["flock", "-n", str(self.lock), "true"], timeout=2).returncode

    def start(self, name, code, seconds=12, *args):
        p = subprocess.Popen([*self.cmd, "run", "--seconds", str(seconds),
                              "--log", str(self.root / name), "--", PY, "-c", code, *args])
        self.addCleanup(self.stop, p)
        return p

    @staticmethod
    def stop(p):
        if p.poll() is None:
            p.kill()
        p.wait(timeout=2)

    def wait_for(self, check, seconds=4):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if check():
                return
            time.sleep(.02)
        self.fail("condition did not become true")

    def test_launcher_sigkill_keeps_raw_lock_through_orphan_reap(self):
        parent = self.root / "parent"
        daemon = self.root / "daemon"
        p = self.start("tree.log", """
import os, signal, sys, time
from pathlib import Path
signal.signal(signal.SIGTERM, signal.SIG_IGN)
if os.fork() == 0:
    if os.fork() != 0:
        os._exit(0)
    os.setsid()
    Path(sys.argv[2]).write_text(str(os.getpid()))
else:
    Path(sys.argv[1]).write_text(str(os.getpid()))
while True:
    time.sleep(.03)
""", 12, str(parent), str(daemon))
        self.wait_for(lambda: parent.exists() and daemon.exists()
                      and parent.stat().st_size and daemon.stat().st_size)
        proc, orphan = map(lambda path: Path("/proc") / path.read_text(), (parent, daemon))
        claim = json.loads(self.journal.read_text())
        self.wait_for(lambda: f"PPid:\t{claim['guardian_pid']}\n" in
                      (orphan / "status").read_text())
        self.assertNotEqual(self.raw_probe(), 0)
        self.assertEqual(self.call("check-idle"), 75)
        p.kill()
        self.assertEqual(p.wait(timeout=1), -signal.SIGKILL)
        probes = 0
        end = time.monotonic() + 4
        while time.monotonic() < end:
            live_before = proc.exists() or orphan.exists()
            rc = self.raw_probe()
            if rc == 0:
                self.assertFalse(proc.exists() or orphan.exists(), "lock acquired before reap")
                break
            probes += live_before
        else:
            self.fail("guard did not release after teardown")
        self.assertGreater(probes, 1)
        self.assertEqual(self.call("check-idle"), 0)
        self.assertEqual(self.lock.stat().st_ino, self.inode)

    def test_guardian_sigkill_blocks_other_cooperating_launch(self):
        marker = self.root / "live"
        p = self.start("loss.log", """
import os, sys, time
from pathlib import Path
Path(sys.argv[1]).write_text(str(os.getpid()))
time.sleep(4)
""", 12, str(marker))
        self.wait_for(lambda: marker.exists() and marker.stat().st_size)
        recorded = self.journal.read_bytes()
        claim = json.loads(recorded)
        with os.fdopen(os.pidfd_open(int(marker.read_text())), "rb") as payload:
            with os.fdopen(os.pidfd_open(claim["guardian_pid"]), "rb") as guardian:
                signal.pidfd_send_signal(guardian.fileno(), signal.SIGKILL)
            self.assertEqual(p.wait(timeout=2), 76)
            try:
                self.assertTrue(Path("/proc", marker.read_text()).exists())
                self.assertEqual(self.raw_probe(), 0)
                second = self.start("refused.log", "raise SystemExit(42)", 2)
                self.assertEqual(second.wait(timeout=2), 75)
                self.assertEqual(self.journal.read_bytes(), recorded)
                self.assertEqual(self.call("bootstrap-fixture"), 75)
            finally:
                try:
                    signal.pidfd_send_signal(payload.fileno(), signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self.assertEqual(self.call("check-idle"), 75)

    def test_deadline_and_attempt_bound_require(self):
        marker = self.root / "child"
        p = self.start("deadline.log", """
import os, signal, subprocess, sys, time
from pathlib import Path
subprocess.run(sys.argv[2:], check=True)
signal.signal(signal.SIGTERM, signal.SIG_IGN)
Path(sys.argv[1]).write_text(str(os.getpid()))
while True:
    time.sleep(.03)
""", 2, str(marker), *self.cmd, "require")
        self.wait_for(lambda: marker.exists() and marker.stat().st_size)
        self.assertEqual(self.call("require", env={**os.environ, "QNX_HOST_GUARD_ATTEMPT":
                         json.loads(self.journal.read_text())["attempt"]}), 75)
        self.assertEqual(p.wait(timeout=5), 124)
        self.assertFalse(Path("/proc", marker.read_text()).exists())
        self.assertEqual(self.call("check-idle"), 0)

    def test_failed_exec_missing_journal_and_replaced_inode(self):
        bad = subprocess.run([*self.cmd, "run", "--seconds", "2", "--log",
                              str(self.root / "missing.log"), "--", "/does-not-exist"], timeout=4)
        self.assertEqual(bad.returncode, 125)
        self.assertEqual(self.call("check-idle"), 0)
        self.lock.rename(self.root / "old-inode")
        self.lock.touch()
        self.assertEqual(self.call("check-idle"), 75)
        self.journal.unlink()
        self.assertEqual(self.call("check-idle"), 75)

    def test_normal_exit_status(self):
        p = self.start("normal.log", "raise SystemExit(7)")
        self.assertEqual(p.wait(timeout=4), 7)
        self.assertEqual(self.call("check-idle"), 0)
