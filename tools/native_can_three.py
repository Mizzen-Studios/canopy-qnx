#!/usr/bin/env python3
"""Offline checks for historical libcan acceptance receipts."""
import re

QUALIFIER = "observed in this QEMU run · app budget, not a QNX benchmark"

def parse_qnx(text):
    rows = []
    pattern = re.compile(r"^\s*/dev/can0/rx0 TS: \d+ms \[SFF\] ([0-9a-fA-F]+) \[8\] ((?:[0-9a-fA-F]{2} ){7}[0-9a-fA-F]{2})\s*$")
    for line in text.splitlines():
        if '/dev/can0/rx0' not in line:
            continue
        match = pattern.fullmatch(line)
        if not match:
            raise ValueError('malformed QNX frame: ' + line)
        rows.append((int(match[1], 16), match[2].replace(' ', '').lower()))
    return rows

def require_exact(expected, actual):
    if len(expected) != 100 or len(actual) != 100 or expected != actual:
        raise ValueError(f'count/order/bytes mismatch: expected={len(expected)} actual={len(actual)}')
    if any(not 0 <= cid <= 0x7ff or len(data) != 16 for cid, data in actual):
        raise ValueError('expected standard IDs and exactly eight bytes')
    if len({x[0] for x in actual}) != 100 or len({x[1] for x in actual}) != 100:
        raise ValueError('IDs and payloads must each vary across all 100 frames')

if __name__ == '__main__':
    raise SystemExit("Retired CANopy native launch route; no dispatch")
