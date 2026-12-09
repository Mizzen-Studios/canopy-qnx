"""Host-only contract tests: temporary queues and fake /proc, no dispatch."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import bbox_stock_runner as runner


class QueueFreezeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.manifest = self.root / "inventory.json"
        self.queues = [self.root / name for name in ("canopy", "hostshare", "edu")]
        self.proc = self.root / "proc"
        for directory in [self.proc, *self.queues]:
            directory.mkdir()
        for override in (patch.object(runner, "QUEUES", self.manifest),
                         patch.object(runner, "Path", side_effect=self.fixture_path)):
            override.start()
            self.addCleanup(override.stop)

    def fixture_path(self, value):
        return self.proc if value == "/proc" else Path(value)

    def write_inventory(self, queues=None):
        self.manifest.write_text(json.dumps([str(q) for q in (
            self.queues if queues is None else queues)]))
        self.manifest.chmod(0o600)

    def test_preserved_launch_scripts_still_refuse(self):
        self.write_inventory()
        receipts = {self.queues[i] / ("job.sh." + status): b"fixture receipt"
                    for i, status in enumerate(
                        ("failed-preserved", "cancelled-boot-emergency"))}
        for path, data in receipts.items():
            path.write_bytes(data)
        with self.assertRaisesRegex(RuntimeError, "unverified queue entry"):
            runner.host_idle()
        self.assertEqual({p: p.read_bytes() for p in receipts}, receipts)

    def test_old_transfer_requires_matching_terminal_receipt(self):
        self.write_inventory()
        done = self.queues[2] / "002-transfer.done"
        record = {"kind": "transfer", "source": "/source", "target": "/target"}
        done.write_text(json.dumps(dict(record, sha256="a" * 64)))
        with self.assertRaisesRegex(RuntimeError, "unverified queue entry: 002-transfer.done"):
            runner.host_idle()
        receipt = self.root / "002-transfer.result.json"
        receipt.write_text(json.dumps(dict(record, id=done.stem, status="DONE",
                                           source_sha256="a" * 64, bytes=2)))
        runner.host_idle()
        unknown = self.queues[2] / "003-unknown.done"
        unknown.write_text("{}")
        with self.assertRaisesRegex(RuntimeError, "unverified queue entry: 003-unknown.done"):
            runner.host_idle()
        self.assertEqual(unknown.read_text(), "{}")

    def test_absent_inventory_refused(self):
        with self.assertRaises(FileNotFoundError):
            runner.host_idle()

    def test_tampered_inventory_refused(self):
        self.write_inventory()
        self.manifest.chmod(0o644)
        with self.assertRaisesRegex(RuntimeError, "private queue inventory required"):
            runner.host_idle()
        self.manifest.chmod(0o600)
        self.manifest.write_bytes(b"{")
        with self.assertRaises(json.JSONDecodeError):
            runner.host_idle()
        for queues in ([], ["relative"], [self.queues[0]] * 2):
            with self.subTest(queues=queues):
                self.write_inventory(queues)
                with self.assertRaisesRegex(RuntimeError, "absolute reviewed"):
                    runner.host_idle()

    def test_alias_and_pending_work_refused_without_consuming_receipts(self):
        alias = self.root / "alias"
        alias.symlink_to(self.queues[0], target_is_directory=True)
        self.write_inventory([alias, *self.queues[1:]])
        with self.assertRaisesRegex(RuntimeError, "aliased"):
            runner.host_idle()
        self.write_inventory()
        for name in ("job.sh", "job.sh.running", "command.json", "job.tmp", "job.sh.done"):
            with self.subTest(name=name):
                pending = self.queues[0] / name
                pending.write_bytes(b"preserve me")
                with self.assertRaisesRegex(RuntimeError, "unverified queue entry"):
                    runner.host_idle()
                self.assertEqual(pending.read_bytes(), b"preserve me")
                pending.unlink()

    def test_offline_digest_detects_well_formed_substitution(self):
        self.write_inventory()
        reviewed_digest = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        self.write_inventory(self.queues[1:])
        # The production gate validates structure, not provenance. A digest
        # retained independently by the reviewer detects this valid rewrite.
        runner.host_idle()
        self.assertNotEqual(hashlib.sha256(self.manifest.read_bytes()).hexdigest(),
                            reviewed_digest)
