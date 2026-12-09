"""Host synthetic only: AF_UNIX datagrams shaped like CAN, never PF_CAN TX."""
import json
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_bbox_controller import END
from test_bbox_pipe_port import SERIAL
from tools.bbox_controller import Rejected
from tools.bbox_rehearsal import Adapter
from tools.bbox_socket_port import FRAME, SO_TIMESTAMPNS, SocketPort, capture_row

PACED = """
import platform
import socket, struct, time
bus = socket.socket(fileno=fd)
start = time.monotonic_ns()
for i in range(count):
    time.sleep(max(0, (start + i * 5_000_000 - time.monotonic_ns()) / 1e9))
    for cid in ((0x123, 0x124) if i < 20 or i >= 31 else (0x123,)):
        bus.send(struct.pack('=IB3x8s', cid, 4, i.to_bytes(8, 'little')))
print(completion, end='', flush=True)
"""


def pair():
    rx, tx = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    rx.setsockopt(socket.SOL_SOCKET, SO_TIMESTAMPNS, 1)
    rx.setblocking(False)
    return rx, tx


@unittest.skipUnless(sys.platform == "linux" and platform.machine() in ("x86_64", "aarch64"), "Linux 64-bit synthetic capture ABI")
class TestSocketPort(unittest.TestCase):
    def test_row_decode_and_rejection(self):
        rx, tx = pair()
        with rx, tx:
            tx.send(FRAME.pack(0x123, 4, bytes.fromhex("01000000deadbeef")))
            self.assertRegex(capture_row(rx), rb"^\(\d+\.\d{6}\) vcan1 123#01000000\n$")
            for data in (b"", bytes(17), FRAME.pack(0x80000123, 4, bytes(8)),
                         FRAME.pack(0x124, 3, bytes(8))):
                tx.send(data)
                with self.assertRaises(Rejected):
                    capture_row(rx)
            with self.assertRaises(BlockingIOError):
                capture_row(rx)

    def test_integrated_controller_nominal_200_hz(self):
        rx, tx = pair()
        with tempfile.TemporaryDirectory() as tmp, rx, tx:
            def child(code, fds=()):
                return subprocess.Popen([sys.executable, "-u", "-c", code], cwd=tmp,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, bufsize=0, pass_fds=fds)
            serial = child("mode = 'pass'\n" + SERIAL)
            sender = lambda: child(f"fd={tx.fileno()}\ncount=2000\ncompletion={END!r}\n" + PACED,
                                   (tx.fileno(),))
            port = SocketPort(serial, sender, lambda a: f"{a.kind} {a.token}\n".encode(),
                              capture=lambda *, timestamp: rx)
            receipt = Adapter(port).run()
            self.assertIsNone(receipt.error, receipt.manifest())
            self.assertEqual(receipt.result["stimulus"], 2000)
            self.assertEqual(receipt.result["echoes"], 1989)
            self.assertTrue(receipt.cleanup["capture_final_drops_zero"])
            rows = receipt.raw["capture"].splitlines()
            stimulus = [line for line in rows if b" 123#" in line]
            elapsed = float(stimulus[-1][1:].split(b")")[0]) - float(stimulus[0][1:].split(b")")[0])
            self.assertAlmostEqual(elapsed, 9.995, delta=.35)
            self.assertTrue(rx._closed)
            self.assertIsNotNone(serial.returncode)
            self.verify_exact_capture(receipt.raw["capture"], Path(tmp))

    def verify_exact_capture(self, capture, tmp):
        if not shutil.which("node"):
            return
        raw = tmp / "incident.json"
        log = tmp / "capture.log"
        def f(direction, us, seq):
            return dict(direction=direction, us=us, data=seq.to_bytes(4, "little").hex())
        incident = dict(schema="canopy.incident/3", profile="bbox/1", origin="HOST_SYNTHETIC",
                        incident=1, dead_pid=123, new_pid=124, t_kill=15, t_respawn=21,
                        t_first_frame_after=28, blackout_us=26, last_seq=19, first_seq=31,
                        missing_seq=list(range(20, 31)),
                        frames=[f("RX", 2, 19), f("TX", 3, 19), f("RX", 28, 31), f("TX", 30, 31)])
        raw.write_text(json.dumps(incident))
        verifier = Path(__file__).resolve().parents[1] / "tools/incident_pack/verify_bbox.js"
        def check(data, flags=("--synthetic",)):
            log.write_bytes(data)
            return subprocess.run(["node", verifier, raw, log, "vcan1", *flags],
                                  capture_output=True, text=True, timeout=5)
        verified = check(capture)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(json.loads(verified.stdout)["missing_seq"], list(range(20, 31)))
        self.assertEqual(check(capture, ()).returncode, 2)
        rows = capture.splitlines(keepends=True)
        for suffix, reason in (
                (b"123#14000000", "host send not captured"),
                (b"124#13000000", "host echo anchor missing")):
            mutation = b"".join(row for row in rows if not row.rstrip().endswith(suffix))
            failed = check(mutation)
            self.assertEqual(failed.returncode, 2)
            self.assertIn(reason, failed.stderr)
        changed = next(row for row in rows if row.rstrip().endswith(b"123#14000000"))
        failed = check(capture.replace(changed, changed + changed.replace(b"123#", b"124#")))
        self.assertEqual(failed.returncode, 2)
        self.assertIn("independent host loss mismatch", failed.stderr)

    def test_final_counter_sample_catches_drop_without_new_datagram(self):
        rx, tx = pair()
        with rx, tx:
            port = SocketPort(None, None, None)
            port.bus = rx
            port.now_ns = lambda: 0
            port.stop_capture()
            batch = []
            port.now_ns = lambda: 50_000_000
            with patch("tools.bbox_socket_port.socket_drops", return_value=7):
                port._drain(batch)
            self.assertEqual(batch, [("capture_drops", 7), ("capture_exit", 0)])
            self.assertTrue(rx._closed)
