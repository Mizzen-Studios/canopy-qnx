"""Fail-closed lease reconciliation without executing a systemd unit."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bbox_host_integration as runner
from tools.bounded_runner import put


class TestLease(unittest.TestCase):
    def test_lease_survives_missing_stop_and_unreaped_pid(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner, "LOCAL", Path(tmp)):
            root = Path(tmp)
            attempt = root / "attempt"
            attempt.mkdir()
            lease_path = root / "bbox-f1-test-lease"
            with runner.Lease(lease_path) as lease:
                lease.reserve(attempt, "loss")
            with runner.Lease(lease_path) as lease:
                with self.assertRaisesRegex(RuntimeError, "held"):
                    lease.reserve(root / "different", "observe")
            group = "/fixture/only"
            put(attempt / "request.json", {})
            put(attempt / "started.json", {"cgroup": group, "pid": 42})
            put(attempt / "controller.json", {"pid": 42, "birth": 99})
            put(attempt / "shell.json", {"pid": 43, "birth": 100})
            stopped = {"subtree_empty": True, "terminal": {"SERVICE_RESULT": "signal"}}
            with patch.object(runner, "collect", return_value=stopped):
                self.assertIsNone(runner.reconcile(attempt))
                put(attempt / "stop-scope.json", {"cgroup": group, "verifier_only": True})
                self.assertIsNone(runner.reconcile(attempt))  # missing census
                put(attempt / "descendants.json", {"44": 101, "45": 102})
                with patch.object(runner, "birth", side_effect=lambda p: 102 if p == "45" else None):
                    self.assertIsNone(runner.reconcile(attempt))
                    self.assertTrue((lease_path / "owner.json").exists())
                with patch.object(runner, "birth", return_value=None):
                    self.assertEqual(runner.reconcile(attempt)["status"], "FAILED_REAPED")
                self.assertFalse((lease_path / "owner.json").exists())
                self.assertEqual(runner.reconcile(attempt)["status"], "FAILED_REAPED")
