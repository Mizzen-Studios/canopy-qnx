"""Synthetic stock-shaped shell responses, including real pipe fragmentation."""
import socket
import subprocess
import sys
import unittest

from tools.bbox_controller import Action, Rejected
from tools.bbox_serial import ReadOnlySerialPort, SerialFrames

SHELL = r"""
import sys, time
out = sys.stdout.buffer
out.write(b'# ')
out.flush()
for wire in sys.stdin.buffer:
    query = wire.rstrip(b'\n')
    nonce = query[6:38]
    body = (b'{"phase":4,"ready":true,"ring_frames":2048}' if b'/dev/canopy/status' in query else
        b'canopy-can /proc/boot/dev-can-linux ACTIVE INITIALIZED 77\npid Arguments\n77 dev-can-linux\n88 io-sock')
    reply = b'# ' + query + b'\nI' + nonce + b'\n' + body + b'\nE' + nonce + b'\n# '
    reply = reply.replace(b'\n', b'\r\r\n')
    out.write(reply[:17])
    out.flush()
    time.sleep(.02)
    out.write(reply[17:])
    out.flush()
"""


class TestSerial(unittest.TestCase):
    def test_real_pipes(self):
        rx, tx = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
        with rx, tx:
            rx.setblocking(False)
            serial = subprocess.Popen([sys.executable, "-u", "-c", SHELL], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
            port = ReadOnlySerialPort(serial, None, capture=lambda *, timestamp: rx)
            try:
                now, events = port.poll(500_000_000)
                self.assertEqual([name for name, _ in events], ["capture_ready"])
                for kind, token, reply in (
                    ("baseline_identity", 0, b"IDENT 77 77 88 /proc/boot/dev-can-linux"),
                    ("recheck_identity", 1, b"IDENT 77 77 88 /proc/boot/dev-can-linux"),
                    ("status", 4, b"STATUS 4 1"),
                ):
                    deadline = now + 500_000_000
                    port.request(Action(kind, token, deadline))
                    events = []
                    while now < deadline and not events:
                        now, events = port.poll(deadline)
                    self.assertEqual(events, [("serial", b"F1 %d %s\n" % (token, reply))])
                with self.assertRaisesRegex(Rejected, "not admitted"):
                    port.request(Action("single_trigger", 2, now + 500_000_000, 77))
                self.assertFalse(port.trigger_attempted)
                self.assertEqual(port.frames.raw.count(b"\r\r\n# "), 3)
            finally:
                self.assertTrue(port.reap("capture"))
                self.assertTrue(port.reap("serial"))

    def test_byte_fragmentation_and_faults(self):
        for fault in (None, "nonce", "trailing", "deadline", "oversize", "phase", "ring"):
            with self.subTest(fault=fault):
                frames = SerialFrames()
                wire = frames.begin(Action("status", 4, 10))
                nonce = wire[6:38]
                reply = (b"# " + wire + b"I" + nonce +
                         b'\n{"phase":4,"ready":true,"ring_frames":2048}\nE' + nonce + b"\n# ")
                if fault is None:
                    reply = reply.replace(b"\n", b"\r\r\n")
                    for value in reply[:-1]:
                        self.assertIsNone(frames.feed(bytes([value]), 9))
                    self.assertEqual(frames.feed(reply[-1:], 9), b"F1 4 STATUS 4 1\n")
                    with self.assertRaisesRegex(Rejected, "unsolicited"):
                        frames.feed(b"# ", 9)
                    continue
                reply = {
                    "nonce": reply.replace(b"I" + nonce, b"I" + b"x" * 32),
                    "trailing": reply + b"garbage", "deadline": reply,
                    "oversize": reply + bytes(8192), "phase": reply.replace(b":4,", b":9,"),
                    "ring": reply.replace(b"2048", b"2049"),
                }[fault]
                with self.assertRaises(Rejected):
                    frames.feed(reply, 10 if fault == "deadline" else 9)
