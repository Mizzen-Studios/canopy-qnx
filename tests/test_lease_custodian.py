import sys
from pathlib import Path
from subprocess import TimeoutExpired
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from tools import bounded_runner as runner
from tools.lease_custodian import Custodian, Refused


class CustodyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.custody = Custodian(self.root / "lock", self.root)
        self.custody.lock.touch()
        self.attempt = uuid4().hex
        self.receipt = self.root / self.attempt

    def initialize(self):
        with self.custody._held() as idle:
            runner.put(self.custody.journal, idle)

    def run_attempt(self):
        self.custody.run(self.attempt, 1, [sys.executable, "-m", "tests.lease_custody_rehearsal", "_payload",
                                           str(self.root / self.attempt)], lambda _: None, fixture_caps=True)

    def recover(self):
        return self.custody.recover(self.attempt, lambda _: None)

    def test_missing_or_malformed_journal_never_admits(self):
        with self.assertRaises(FileNotFoundError):
            self.run_attempt()
        runner.put(self.custody.journal, {"state": "idle"})
        with self.assertRaises(Refused):
            self.run_attempt()
        self.assertFalse(self.receipt.exists())

    def test_replacement_inode_never_admits(self):
        self.initialize()
        self.custody.lock.rename(self.root / "former")
        self.custody.lock.touch()
        with self.assertRaises(Refused):
            self.run_attempt()
        self.assertFalse(self.receipt.exists())

    def test_known_pre_exec_error_durably_resolves(self):
        self.initialize()
        with patch("tools.bounded_runner.subprocess.Popen", side_effect=FileNotFoundError):
            self.run_attempt()
        self.assertEqual(runner.read(self.receipt / "custody-verdict.json")["status"],
                         "not-dispatched")
        self.assertEqual(runner.read(self.custody.journal)["state"], "idle")

    def test_uncertain_dispatch_cannot_be_retried_or_recovered_by_age(self):
        self.initialize()

        class Submit:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def communicate(self, timeout):
                if timeout == 25:
                    raise TimeoutExpired("systemd-run", timeout)

            def kill(self):
                pass

        # Escape the monitor as if it died while the manager outcome was unknown.
        with patch("tools.bounded_runner.subprocess.Popen", return_value=Submit()), \
             patch("tools.lease_custodian.time.sleep", side_effect=SystemExit):
            with self.assertRaises(SystemExit):
                self.run_attempt()
        self.assertEqual(runner.read(self.receipt / "launch.json")["status"], "UNCONFIRMED")
        with patch("tools.lease_custodian.runner.launch") as launch:
            with self.assertRaises(Refused):
                self.custody.run(uuid4().hex, 1, ["false"], lambda _: None)
            with self.assertRaises(Refused):
                self.custody.recover(uuid4().hex, lambda _: None)
            self.assertFalse(self.recover())
            launch.assert_not_called()
        with patch("tools.lease_custodian.boot_id", return_value="different-boot"):
            with self.assertRaisesRegex(Refused, "boot changed"):
                self.recover()
        self.assertEqual(runner.read(self.custody.journal)["state"], "unresolved")

    def test_verdict_write_precedes_idle_and_recovery_is_idempotent(self):
        self.initialize()
        journal = self.custody.journal
        put = runner.put

        def crash_before_idle(path, value):
            if path == journal and value["state"] == "idle":
                raise SystemExit()
            put(path, value)

        with patch("tools.bounded_runner.subprocess.Popen", side_effect=FileNotFoundError), \
             patch("tools.bounded_runner.put", side_effect=crash_before_idle):
            with self.assertRaises(SystemExit):
                self.run_attempt()
        verdict = self.receipt / "custody-verdict.json"
        before = verdict.read_bytes()
        self.assertEqual(runner.read(journal)["state"], "unresolved")
        self.assertTrue(self.recover())
        self.assertEqual(verdict.read_bytes(), before)
        self.assertEqual(runner.read(journal)["state"], "idle")
