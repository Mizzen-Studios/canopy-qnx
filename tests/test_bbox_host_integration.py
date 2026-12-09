import sys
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
            unit = "qnx-run-" + "a"*32 + ".service"
            group = "/fixture/" + unit
            put(attempt / "request.json", {"unit": unit})
            put(attempt / "started.json", {"cgroup": group, "pid": 42, "populated": True})
            put(attempt / "controller.json", {"pid": 42, "birth": 99})
            put(attempt / "shell.json", {"pid": 43, "birth": 100})
            terminal = {"SERVICE_RESULT": "signal", "EXIT_CODE": "killed", "EXIT_STATUS": "KILL"}
            put(attempt / "terminal.json", terminal)
            stopped = {"unit": unit, "subtree_empty": True, "terminal": terminal}
            with patch.object(runner, "collect", return_value=stopped):
                self.assertIsNone(runner.reconcile(attempt))
                put(attempt / "stop-scope.json", {"cgroup": group, "verifier_only": True})
                self.assertIsNone(runner.reconcile(attempt))  # missing census
                put(attempt / "descendants.json", {"44": 101, "45": 102})
                with patch.object(runner, "birth", side_effect=lambda p: 102 if p == 45 else None):
                    self.assertIsNone(runner.reconcile(attempt))
                    self.assertTrue((lease_path / "owner.json").exists())
                with patch.object(runner, "birth", return_value=None):
                    self.assertEqual(runner.reconcile(attempt)["status"], "FAILED_REAPED")
                self.assertFalse((lease_path / "owner.json").exists())
                self.assertEqual(runner.reconcile(attempt)["status"], "FAILED_REAPED")

    def test_proven_no_dispatch_releases_only_the_test_reservation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner, "LOCAL", Path(tmp)):
            root = Path(tmp)
            attempt = root / "attempt"
            with runner.Lease(root / "bbox-f1-test-lease") as lease:
                with patch("tools.bounded_runner.subprocess.Popen", side_effect=FileNotFoundError):
                    with self.assertRaises(FileNotFoundError):
                        runner.launch(attempt, 1, [sys.executable, str(runner.REPO / "tests/bbox_host_integration.py"),
                                                  "_worker", str(attempt), "complete"], fixture_caps=True,
                                      before_dispatch=lambda: lease.reserve(attempt, "complete"))
            self.assertEqual(runner.reconcile(attempt)["status"], "NOT_DISPATCHED")
            self.assertFalse((root / "bbox-f1-test-lease/owner.json").exists())

    def test_early_failure_can_release_with_positive_no_spawn_and_stop_proof(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(runner, "LOCAL", Path(tmp)):
            root = Path(tmp)
            attempt = root / "attempt"
            attempt.mkdir()
            with runner.Lease(root / "bbox-f1-test-lease") as lease:
                lease.reserve(attempt, "complete")
            unit = "qnx-run-" + "b"*32 + ".service"
            group = "/fixture/" + unit
            put(attempt / "request.json", {"unit": unit})
            put(attempt / "started.json", {"cgroup": group, "pid": 42, "populated": True})
            put(attempt / "controller.json", {"pid": 42, "birth": 99})
            put(attempt / "shell.json", {"pid": 43, "birth": 100})
            put(attempt / "stop-scope.json", {"cgroup": group, "verifier_only": True})
            terminal = {"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited", "EXIT_STATUS": "1"}
            put(attempt / "terminal.json", terminal)
            stopped = {"unit": unit, "subtree_empty": True, "terminal": terminal}
            with patch.object(runner, "collect", return_value=stopped), patch.object(
                    runner, "birth", return_value=None):
                self.assertIsNone(runner.reconcile(attempt))
                put(attempt / "lane.json", {"status": "FAILED", "no_spawn": ["sender"]})
                self.assertEqual(runner.reconcile(attempt)["status"], "FAILED_REAPED")
            self.assertFalse((root / "bbox-f1-test-lease/owner.json").exists())


class TestComposedFixture(unittest.TestCase):
    def test_production_lengths_are_not_production_elfs_and_corruption_is_rejected(self):
        from bbox_composed_fixture import full_payloads
        data = full_payloads("complete")
        self.assertEqual([len(x) for x in data.values()], [2, 24384, 9544])
        self.assertTrue(all(not item.startswith(b"\x7fELF") for item in data.values()))
        with self.assertRaisesRegex(RuntimeError, "inert fixture pin mismatch"):
            full_payloads("attestation")

    def test_binding_rejects_missing_and_changed_stream_bytes(self):
        from bbox_composed_fixture import check_binding, digest, STREAMS
        with tempfile.TemporaryDirectory() as tmp:
            attempt = Path(tmp)
            names = {name: name + "-private.bin" for name in (*STREAMS, "shell")}
            names.update({name: name + ".json" for name in ("attestation", "staged", "observer", "model-effect", "model-applied", "lane", "request")})
            binding = {name: digest(filename.encode()) for name, filename in names.items()}
            self.assertFalse(check_binding(attempt, "ack", binding))
            for filename in names.values():
                (attempt / filename).write_bytes(filename.encode())
            self.assertTrue(check_binding(attempt, "ack", binding))
            self.assertFalse(check_binding(attempt, "complete", binding))
            (attempt / names["capture"]).write_bytes(b"changed")
            self.assertFalse(check_binding(attempt, "ack", binding))
