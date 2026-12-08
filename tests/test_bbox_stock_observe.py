import socket
import struct
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from tools.bbox_controller import DRIVER, Identity, Rejected
from tools.bbox_stock_observe import (
    identity_query, open_capture, parse_identity, scope_empty, socket_drops,
)

NONCE = b"0123456789abcdef0123456789abcdef"


def sample():
    # Exact SLM and pidin rows, preserved from the historical target log.
    path = Path(__file__).resolve().parents[1] / "docs/acceptance/recording-20261115/serial.txt"
    rows = path.read_bytes().splitlines()
    start = rows.index(b"canopy-can  /proc/boot/dev-can-linux  ACTIVE    INITIALIZED  331794")
    stop = rows.index(b"/dev/can0/rx0", start)
    return (b"# " + identity_query(NONCE) + b"\r\r\nI" + NONCE + b"\r\n"
            + b"\r\n".join(rows[start:stop]) + b"\r\nE" + NONCE + b"\r\n# ")


class TestStockObserve(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(parse_identity(sample(), NONCE), Identity(331794, 331794, 163853, DRIVER))
        for mutation in (
            sample()[2:], sample()[:-2], sample() + b"\r\n", b"noise\n" + sample(),
            sample().replace(b"ACTIVE    INITIALIZED", b"STOPPED   INITIALIZED"),
            sample().replace(b"331794 dev-can-linux", b"331795 dev-can-linux"),
            sample().replace(b"331794 dev-can-linux", b"331794 /tmp/dev-can-linux"),
            sample().replace(b"344080 pidin ar", b"344080 io-sock"),
            sample().replace(b"344080 pidin ar", b"331794 pidin ar"),
            sample().replace(b"\r\nE" + NONCE, b"\r\nwarning\r\nE" + NONCE),
            sample().replace(b"\r\nE" + NONCE, b"\r\nE" + b"a" * 32),
        ):
            with self.assertRaises(Rejected):
                parse_identity(mutation, NONCE)
        with self.assertRaises(Rejected):
            identity_query(b"x;echo unsafe")

    def test_recursive_scope_requires_positive_receipt(self):
        self.assertTrue(scope_empty("populated 0\nfrozen 0\n"))
        for value in ("", "frozen 0\n", "populated 1\n", "populated 0\npopulated 1\n"):
            self.assertFalse(scope_empty(value))

    def test_ready_after_bind_and_counter_only(self):
        bus = Mock()
        bus.getsockopt.return_value = struct.pack("=9I", *([0] * 9))
        with (patch("tools.bbox_stock_observe.socket.socket", return_value=bus),
                patch("tools.bbox_stock_observe.Path") as path):
            path.return_value.__truediv__.return_value.resolve.return_value.parent = (
                path.return_value)
            path.return_value.__truediv__.return_value.__truediv__.return_value.read_text.return_value = "280"
            self.assertIs(open_capture(), bus)
            self.assertEqual([call[0] for call in bus.method_calls],
                             ["setsockopt", "setblocking", "bind", "getsockopt"])
            bus.getsockopt.return_value = b""
            with self.assertRaises(Rejected):
                open_capture()
            bus.close.assert_called_once()
            bus.getsockopt.return_value = struct.pack("=9I", *([0] * 8 + [3]))
            self.assertEqual(socket_drops(bus), 3)

    @unittest.skipUnless(hasattr(socket, "AF_CAN"), "Linux host only")
    def test_live_linux_drop_counter_with_loopback_udp_only(self):
        with (socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as rx,
                socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tx):
            rx.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
            rx.bind(("127.0.0.1", 0))
            self.assertEqual(socket_drops(rx), 0)
            for _ in range(128):
                tx.sendto(b"x" * 1024, rx.getsockname())
            self.assertGreater(socket_drops(rx), 0)
