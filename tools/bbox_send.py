#!/usr/bin/env python3
"""Finite 200 Hz stimulus for a Linux vcan bench; never opens a physical bus."""
import argparse
from pathlib import Path
import re
import socket
import struct
import time

PERIOD = 5_000_000


def frame(seq):
    return struct.pack("=IB3x", 0x123, 4) + struct.pack("<I4x", seq)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("interface")
    parser.add_argument("--count", type=int, default=2000)
    args = parser.parse_args()
    iface = args.interface
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,15}", iface) or not 1 <= args.count <= 4000:
        parser.error("invalid interface or count (1–4000)")
    if Path(f"/sys/class/net/{iface}").resolve().parent != Path("/sys/devices/virtual/net"):
        parser.error("interface must be virtual")
    # RTM_GETLINK naming is unnecessary for the sender: vcan has neither a
    # physical parent nor CAN bit timing. Require the operator's vcan naming too.
    if not iface.startswith("vcan") or Path(f"/sys/class/net/{iface}/type").read_text().strip() != "280":
        parser.error("dedicated vcan interface required")
    with socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as bus:
        bus.bind((iface,))
        bus.setblocking(False)
        start = time.monotonic_ns()
        for seq in range(args.count):
            deadline = start + seq * PERIOD
            remaining = deadline - time.monotonic_ns()
            if remaining > 0:
                time.sleep(remaining / 1e9)
            if time.monotonic_ns() - deadline >= PERIOD:
                raise SystemExit(f"stimulus missed a complete period at sequence {seq}; capture invalid")
            if bus.send(frame(seq)) != 16:
                raise SystemExit(f"short stimulus send at sequence {seq}; capture invalid")
    print(f"SEND_COMPLETE count={args.count} nominal_hz=200 interface={iface}")


if __name__ == "__main__":
    main()
