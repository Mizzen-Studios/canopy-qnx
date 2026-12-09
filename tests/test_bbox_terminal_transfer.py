import json
from pathlib import Path
import tempfile
import unittest

from tools.bbox_stock_runner import terminal_transfer


class TerminalTransfer(unittest.TestCase):
    def test_requires_inert_name_and_bound_terminal_result(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            queue = root / "queue"
            queue.mkdir()
            done = queue / "002-transfer.done"
            value = {"kind": "transfer", "source": "/source", "target": "/target"}
            done.write_text(json.dumps(dict(value, sha256="a" * 64)))
            result = root / "002-transfer.result.json"
            self.assertFalse(terminal_transfer(done))
            record = dict(value, id=done.stem, status="DONE", bytes=2, source_sha256="a" * 64)
            result.write_text(json.dumps(record))
            self.assertTrue(terminal_transfer(done))
            pending = done.with_suffix(".json")
            pending.write_bytes(done.read_bytes())
            self.assertFalse(terminal_transfer(pending))
            result.write_text(json.dumps(dict(record, status="RUNNING")))
            self.assertFalse(terminal_transfer(done))
            result.write_text(json.dumps(dict(record, target="/wrong")))
            self.assertFalse(terminal_transfer(done))
            done.write_text(json.dumps({"kind": "command"}))
            self.assertFalse(terminal_transfer(done))

    def test_other_terminal_kinds(self):
        fixtures = [
            ("send", {"text": "\x03"}, {"text": "\x03", "output": ""}),
            ("guest-shutdown", {}, {"output": "F2_GUEST_SHUTDOWN\n"}),
            ("fast-transfer", {"sha256": "a"*64, "bytes": 4},
             {"sha256": "a"*64, "bytes": 4, "verified_before_execution": True,
              "integrity_method": "guest-od-exact-byte-compare-host-sha256"}),
        ]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            queue = root / "queue"
            queue.mkdir()
            for kind, req, evidence in fixtures:
                with self.subTest(kind=kind):
                    job = queue / f"{kind}.done"
                    job.write_text(json.dumps(dict(req, kind=kind)))
                    receipt = root / f"{kind}.result.json"
                    record = dict(evidence, kind=kind, id=kind, status="DONE")
                    receipt.write_text(json.dumps(record))
                    self.assertTrue(terminal_transfer(job))
                    receipt.write_text(json.dumps(dict(record, status="RUNNING")))
                    self.assertFalse(terminal_transfer(job))
                    receipt.write_text(json.dumps(record))
                    if kind == "send":
                        job.write_text(json.dumps(dict(kind=kind, text="qemu-system-x86_64")))
                        record["text"] = "qemu-system-x86_64"
                        receipt.write_text(json.dumps(record))
                        self.assertFalse(terminal_transfer(job))

    def test_retired_sdk_full_listing_is_bound(self):
        from hashlib import sha256
        from tools.bbox_stock_runner import retired_sdk_listing
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "job.sh.done"
            p.write_bytes(b"archived")
            rows = [[p.name, sha256(p.read_bytes()).hexdigest()]]
            digest = sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
            self.assertTrue(retired_sdk_listing([p], digest, True, True))
            self.assertFalse(retired_sdk_listing([p], digest, False, True))
            self.assertFalse(retired_sdk_listing([p], digest, True, False))
            other = p.with_name("new.sh.done")
            other.write_bytes(b"new")
            self.assertFalse(retired_sdk_listing([p, other], digest, True, True))
            pending = p.with_name("new.sh")
            pending.write_bytes(b"pending")
            self.assertFalse(retired_sdk_listing([p, pending], digest, True, True))

    def test_abandonment_binds_exact_record_and_queue(self):
        from hashlib import sha256
        from unittest.mock import patch
        from tools import bbox_stock_runner as runner
        with tempfile.TemporaryDirectory() as d:
            q = Path(d)
            p = q / "edu_async-transfer.done"
            p.write_bytes(b"archived")
            with patch.object(runner, "ABANDONED_EDU_SHA", sha256(p.read_bytes()).hexdigest()):
                self.assertTrue(runner.abandoned_edu_transfer(p, q))
                self.assertFalse(runner.abandoned_edu_transfer(p, q / "other"))
                p.write_bytes(b"different transfer")
                self.assertFalse(runner.abandoned_edu_transfer(p, q))
