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
