import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.bbox_stage_rehearsal import rehearse
from tools.bbox_staging import StagingChannel
from tools.bbox_stock_preflight import ELFS, open_regular, pinned_elf, stock_pins
from tools.serial_readback import LINE_BYTES, parse_readback, transfer

DEST = "/tmp/cb-0123456789abcdef/bbox"


class StagingTests(unittest.TestCase):
    def test_host_pty_exact_bytes_and_join(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            # Every byte and more than one chunk, plus the second destination.
            rehearse(path, [("bbox", bytes(range(256))), ("bbox-ctl", b"\x00\xff")], echo=True)
            result = json.loads((path / "result.json").read_text())
            self.assertEqual(result["status"], "VERIFIED")
            self.assertTrue(result["shell_joined"] and result["temporary_files_removed"])
            self.assertEqual(result["files"]["bbox"]["acks"], 4)
            self.assertEqual(result["files"]["bbox"]["max_command_bytes"], LINE_BYTES)
            self.assertNotIn(r"\377", (path / "events.jsonl").read_text())

    def test_no_init_on_probe_failure_and_no_retry_after_duplicate(self):
        for failing in (0, 2):
            calls, log = [], []

            def exchange(wire, ack, seconds):
                calls.append(wire)
                reply = ack + b"\n"
                return reply * (2 if len(calls) == failing + 1 else 1)

            with self.assertRaisesRegex(ValueError, "ack"):
                transfer(bytes(range(256)), DEST, exchange, log.append, readback=None)
            self.assertEqual(len(calls), failing + 1)
            self.assertEqual(len(calls[0]), LINE_BYTES)
            self.assertNotIn(b">", calls[0])
            self.assertEqual(log[-1]["status"], "FAILED")

    def test_actual_mismatch_and_invalid_destination(self):
        def exchange(wire, ack, seconds):
            return ack + b"\n"

        with self.assertRaisesRegex(ValueError, "byte readback mismatch"):
            transfer(b"\0\xff", DEST, exchange, lambda _: None, readback=lambda *_: b"\0\xfe")
        for bad in (DEST + ";ls", "/tmp/bbox", DEST + "/../other"):
            with self.assertRaisesRegex(ValueError, "destination"):
                transfer(b"", bad, None, None, readback=None)

    def test_readback_rejects_echo_only_duplicate_and_nonhex(self):
        self.assertEqual(parse_readback(b"B\r\n ff 00\r\nE\r\n", b"B", b"E"), b"\xff\0")
        for raw in (b"echo B\n 00\nE\n", b"B\n00\nB\nE\n", b"B\nzz\nE\n"):
            with self.assertRaises(ValueError):
                parse_readback(raw, b"B", b"E")

    def test_deadline_no_second_write(self):
        values = iter((0, 0, 0, 900, 900))
        calls = []

        def exchange(wire, ack, seconds):
            calls.append(wire)
            return ack + b"\n"

        with self.assertRaises(TimeoutError):
            transfer(b"x", DEST, exchange, lambda _: None, readback=None, clock=lambda: next(values))
        self.assertEqual(len(calls), 1)

    def test_echo_is_a_separate_gate(self):
        channel = object.__new__(StagingChannel)
        channel.echo_off = False
        with self.assertRaisesRegex(ValueError, "echo"):
            channel.exchange(b"\n", b"ack", 1)
        for echo_output in (b"stty -a\n", b"echo; -echo\n"):
            with patch.object(channel, "_request", return_value=echo_output):
                with self.assertRaisesRegex(ValueError, "echo"):
                    channel.disable_echo()
            self.assertFalse(channel.echo_off)

    def test_pin_rejection_before_abi_and_no_symlink(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "elf"
            path.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "pin"):
                pinned_elf(path, ELFS[0])
            link = Path(root) / "link"
            link.symlink_to(path)
            with self.assertRaises(OSError):
                open_regular(link)

    def test_stock_plan_is_read_only_and_requires_fresh_socket(self):
        with tempfile.TemporaryDirectory() as root:
            ifs, disk, qtest = (Path(root) / name for name in ("ifs", "disk", "q"))
            ifs.write_bytes(b"one")
            disk.write_bytes(b"two")
            with patch("tools.bbox_stock_preflight.IFS_SHA256", hashlib.sha256(b"one").hexdigest()), \
                 patch("tools.bbox_stock_preflight.DISK_SHA256", hashlib.sha256(b"two").hexdigest()):
                self.assertTrue(stock_pins(ifs, disk, qtest)["launch_plan_only"])
                self.assertFalse(os.path.lexists(qtest))
                disk.write_bytes(b"wrong")
                with self.assertRaisesRegex(ValueError, "pin"):
                    stock_pins(ifs, disk, qtest)
                qtest.touch()
                with self.assertRaisesRegex(ValueError, "fresh"):
                    stock_pins(ifs, disk, qtest)
