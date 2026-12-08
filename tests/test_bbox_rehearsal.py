"""End-to-end deterministic adapter fixtures; all resources are fake."""
import heapq
import json
import sys
import unittest
from pathlib import Path

from test_bbox_controller import BASE, END, NEW, STEP, row
from tools.bbox_rehearsal import Adapter


class FakePort:
    def __init__(self, mode):
        self.mode = mode
        self.now = 0
        self.queue = []
        self.sequence = 0
        self.requests = []
        self.reaped = []
        self.stops = 0
        if mode != "setup_stall":
            self.schedule(1, ("capture_ready", 99))

    def schedule(self, at, *events):
        self.sequence += 1
        heapq.heappush(self.queue, (at, self.sequence, events))

    def poll(self, deadline):
        self.now = min(deadline, self.queue[0][0]) if self.queue else deadline
        batch = []
        while self.queue and self.queue[0][0] == self.now:
            batch.extend(heapq.heappop(self.queue)[2])
        return self.now, batch

    def request(self, action):
        self.requests.append(action.kind)
        if action.kind == "single_trigger" and self.mode == "write_ambiguous":
            raise OSError("simulated partial write")
        if action.kind == "single_trigger" and self.mode == "ack_lost":
            return
        if action.kind == "status":
            payload = "STATUS 2 0" if self.requests.count("status") == 1 else "STATUS 4 1"
        elif action.kind == "single_trigger":
            payload = "ACK 0"
        else:
            ident = NEW if action.kind == "confirm_replacement" or (
                action.kind == "recheck_identity" and self.mode == "drift") else BASE
            payload = f"IDENT {ident.driver_pid} {ident.slm_active_pid} {ident.io_sock_pid} {ident.driver_path}"
        token = action.token - (self.mode == "stale_token" and action.kind == "recheck_identity")
        reply = f"F1 {token} {payload}\r\n".encode("ascii")
        self.schedule(self.now + 1, ("serial", reply[:5]))
        rest = [("serial", reply[5:])]
        if self.mode == "capture_diagnostic" and action.kind == "recheck_identity":
            rest.extend([("capture_err", b"DROPCOUNT: 1\n"), ("capture_err", b"more\n")])
        self.schedule(self.now + 2, *rest)
        if action.kind == "recheck_identity" and self.mode == "pending_row_800":
            rows = b"".join((row(i) + "\n").encode() for i in range(20, 801))
            self.schedule(self.now + 1, ("capture", rows[:-4]))
            self.schedule(self.now + 3, ("capture", rows[-4:]))

    def start_sender(self):
        count = 20 if self.mode == "pending_row_800" else 2000
        for i in range(count):
            time = self.now + (i + 1) * STEP
            rx = (row(i) + "\n").encode()
            self.schedule(time, ("capture", rx[:7]))
            self.schedule(time + 1, ("capture", rx[7:]))
            if self.mode != "warmup_failed" and (i < 20 or i >= 31):
                self.schedule(time + 2, ("capture", (row(i, 124) + "\n").encode()))
        if self.mode == "pending_row_800":
            return
        self.schedule(self.now + count * STEP + 3, ("sender", END.encode()), ("sender_exit", 0))

    def stop_capture(self):
        self.stops += 1
        self.schedule(self.now + 1, ("capture_exit", 0))

    def reap(self, name):
        self.reaped.append(name)
        if self.mode == "cleanup_failed" and name == "capture":
            raise OSError("simulated reap failure")
        return True


CASES = {
    "pass": (1, None),
    "warmup_failed": (0, "warmup deadline"),
    "drift": (0, "identity changed"),
    "stale_token": (0, "unbound or duplicate"),
    "capture_diagnostic": (0, "capture_err diagnostic"),
    "pending_row_800": (0, "trigger window closed"),
    "write_ambiguous": (1, "delivery ambiguous; do not repeat"),
    "ack_lost": (1, "acknowledgment timeout; do not repeat"),
    "setup_stall": (0, "setup deadline"),
    "cleanup_failed": (1, "cleanup unconfirmed"),
}


class TestAdapter(unittest.TestCase):
    def test_all_paths(self):
        for mode, (trigger_count, expected_error) in CASES.items():
            with self.subTest(mode=mode):
                port = FakePort(mode)
                receipt = Adapter(port).run()
                self.assertEqual(port.requests.count("single_trigger"), trigger_count)
                self.assertEqual(port.reaped, ["sender", "capture", "serial"])
                self.assertEqual(port.stops, int(mode in ("pass", "cleanup_failed")))
                self.assertEqual(receipt.cleanup["capture"], mode != "cleanup_failed")
                if expected_error:
                    self.assertIn(expected_error, receipt.error)
                    self.assertIsNone(receipt.result)
                else:
                    self.assertIsNone(receipt.error)
                    self.assertEqual(receipt.result["stimulus"], 2000)
                    self.assertEqual(receipt.result["echoes"], 1989)
                    self.assertEqual(receipt.raw["sender"], END.encode())
                if mode == "capture_diagnostic":
                    self.assertEqual(receipt.raw["capture_err"], b"DROPCOUNT: 1\nmore\n")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--receipts":
        target = Path(sys.argv[2])
        target.mkdir(mode=0o700)
        for name in CASES:
            path = target / name
            path.mkdir()
            receipt = Adapter(FakePort(name)).run()
            for stream, raw in receipt.raw.items():
                (path / f"{stream}.raw").write_bytes(raw)
            (path / "manifest.json").write_text(json.dumps(receipt.manifest(), indent=2) + "\n")
    else:
        unittest.main()
