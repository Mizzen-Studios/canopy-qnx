"""PTY line-discipline echo is not a staging receipt (Linux host only)."""
import os
from pathlib import Path
import pty
import subprocess
import sys
import termios
import unittest
import uuid

from tools.bbox_staging import StagingChannel
from tools.serial_readback import LINE_BYTES, transfer


@unittest.skipUnless(sys.platform == "linux", "Linux PTY fixture")
class TestEchoProbe(unittest.TestCase):
    def test_echo_only_and_stale_ack_never_progress_to_init(self):
        for stale in (False, True):
            with self.subTest(stale=stale):
                master, slave = pty.openpty()
                child = None
                try:
                    self.assertTrue(termios.tcgetattr(slave)[3] & termios.ECHO)
                    os.set_blocking(master, False)
                    child = subprocess.Popen(
                        [sys.executable, "-u", "-c",
                         "import sys; line=sys.stdin.buffer.readline(); "
                         "assert len(line)==896; "
                         + ("print('RT_' + 'a'*32 + '_0_0', flush=True); " if stale else "")
                         + "sys.stdin.buffer.readline()"],
                        stdin=slave, stdout=slave, stderr=slave)
                    channel = StagingChannel(master, master)
                    events = []
                    with self.assertRaisesRegex(TimeoutError, "exchange deadline"):
                        transfer(b"\x00\xff", "/tmp/cb-" + "b"*16 + "/bbox-probe",
                                 lambda wire, marker, _: channel._request(wire, marker, .45),
                                 events.append, readback=lambda *_: self.fail("readback reached"))
                    self.assertEqual([(e["event"], e.get("phase")) for e in events],
                                     [("send", "line-probe"), ("terminal", None)])
                    self.assertEqual(events[0]["wire_bytes"], LINE_BYTES)
                    self.assertIsNone(child.poll())
                finally:
                    if child is not None:
                        child.kill()
                        child.wait(timeout=2)
                    os.close(master)
                    os.close(slave)

    def test_echo_plus_fresh_standalone_receipts_still_need_exact_od(self):
        master, slave = pty.openpty()
        dst = Path("/tmp") / ("cb-" + uuid.uuid4().hex[:16])
        dst.mkdir(mode=0o700)
        target = dst / "bbox-probe"
        child = None
        try:
            self.assertTrue(termios.tcgetattr(slave)[3] & termios.ECHO)
            os.set_blocking(master, False)
            child = subprocess.Popen(["/bin/sh", "-c", ". /dev/stdin"],
                                     stdin=slave, stdout=slave, stderr=slave)
            channel = StagingChannel(master, master)
            seen = []

            def echoing_exchange(wire, marker, budget):
                reply = channel._request(wire, marker, budget)
                seen.append(wire.rstrip(b"\n") in reply)
                return reply

            # Deliberately bypass the production echo-off prerequisite here
            # to test the inner framing/readback separately, not to add a fallback.
            channel.echo_off = True
            with self.assertRaisesRegex(ValueError, "actual guest byte readback mismatch"):
                # Read back one incorrect byte without substituting an ACK for od.
                def corrupted(path, budget):
                    target.write_bytes(b"\x00\xfe")
                    return channel.readback(path, budget)
                transfer(b"\x00\xff", str(target), echoing_exchange, lambda _: None,
                         readback=corrupted, budget=5)
            self.assertEqual(seen, [True, True, True])
            self.assertEqual(target.read_bytes(), b"\x00\xfe")
        finally:
            if child is not None:
                child.kill()
                child.wait(timeout=2)
            os.close(master)
            os.close(slave)
            target.unlink(missing_ok=True)
            dst.rmdir()
