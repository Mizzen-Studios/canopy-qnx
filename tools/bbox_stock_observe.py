"""Read-only stock F1 observation primitives. No boot, lease, CAN TX or trigger."""
import re
import socket
import struct
from pathlib import Path

from tools.bbox_controller import DRIVER, Identity
from tools.bbox_rehearsal import require

MAX_SERIAL = 8192
SLM = b"/proc/boot/slmctl -n /dev/slm-canopy 'active -v'"
PID = rb"[1-9][0-9]{0,9}"
SLM_ROW = re.compile(rb"canopy-can[ \t]+/proc/boot/dev-can-linux[ \t]+ACTIVE[ \t]+INITIALIZED[ \t]+(" + PID + rb")")
PROC_ROW = re.compile(rb"[ \t]*(" + PID + rb")[ \t]+([^ \t]+)(?:[ \t]+.*)?")
SO_TIMESTAMPNS = 35  # Linux x86-64 SO_TIMESTAMPNS_OLD.
SO_MEMINFO = 55  # Linux asm-generic/socket.h on the x86-64 host.
MEMINFO = struct.Struct("=9I")  # linux/sock_diag.h; last field is SK_MEMINFO_DROPS.


def identity_query(nonce):
    """One read-only query; caller must use a new 128-bit random nonce each time."""
    require(isinstance(nonce, bytes) and re.fullmatch(rb"[a-f0-9]{32}", nonce),
            "invalid serial nonce")
    return (b"echo I" + nonce + b"; " + SLM + b" && pidin ar && echo E" + nonce)


def parse_identity(raw, nonce):
    """Parse one complete echo/prompt envelope, never search arbitrary scrollback."""
    query = identity_query(nonce)
    require(isinstance(raw, bytes) and len(raw) <= MAX_SERIAL, "identity transcript size")
    raw = raw.replace(b"\r\r\n", b"\n").replace(b"\r\n", b"\n")
    require(all(c in (9, 10) or 32 <= c <= 126 for c in raw), "unexpected serial byte")
    rows = raw.split(b"\n")
    require(len(rows) >= 8 and rows[:2] == [b"# " + query, b"I" + nonce]
            and rows[-2:] == [b"E" + nonce, b"# "], "unbound serial envelope")
    match = SLM_ROW.fullmatch(rows[2].rstrip())
    require(match and rows[3].split() == [b"pid", b"Arguments"], "unexpected SLM or pidin output")
    slm = int(match[1])
    processes = {}
    for row in rows[4:-2]:
        match = PROC_ROW.fullmatch(row.rstrip())
        require(match, "malformed pidin row")
        pid = int(match[1])
        require(pid <= 2147483647 and pid not in processes, "invalid or duplicate pid")
        processes[pid] = match[2]
    drivers = [(p, n) for p, n in processes.items() if n.rsplit(b"/", 1)[-1] == b"dev-can-linux"]
    socks = [p for p, n in processes.items() if n == b"io-sock"]
    require(len(drivers) == 1 and drivers[0][0] == slm
            and drivers[0][1] in (b"dev-can-linux", DRIVER.encode())
            and len(socks) == 1, "ambiguous stock identity")
    return Identity(slm, slm, socks[0], DRIVER)


def socket_drops(bus):
    """Read cumulative per-socket drops even without a later received packet."""
    data = bus.getsockopt(socket.SOL_SOCKET, SO_MEMINFO, MEMINFO.size)
    require(len(data) == MEMINFO.size, "capture socket drop counter unavailable")
    return MEMINFO.unpack(data)[-1]


def open_capture(*, timestamp=False):
    """Receive-only usage; ready only after filter, bind and zero-drop check."""
    iface = "vcan1"
    path = Path("/sys/class/net") / iface
    require(path.resolve().parent == Path("/sys/devices/virtual/net")
            and (path / "type").read_text().strip() == "280", "isolated virtual CAN required")
    bus = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
    try:
        # Standard non-RTR, non-error frames only; match all 11 identifier bits.
        filt = struct.pack("=IIII", 0x123, 0xE00007FF, 0x124, 0xE00007FF)
        bus.setsockopt(socket.SOL_CAN_RAW, socket.CAN_RAW_FILTER, filt)
        if timestamp:
            bus.setsockopt(socket.SOL_SOCKET, SO_TIMESTAMPNS, 1)
        bus.setblocking(False)
        bus.bind((iface,))
        require(socket_drops(bus) == 0, "capture drops at bind")
        return bus
    except BaseException:
        bus.close()
        raise


def scope_empty(events):
    """Require a positive, recursive cgroup-v2 empty receipt, not missing data."""
    rows = [line.split() for line in events.splitlines()]
    return [row for row in rows if row[:1] == ["populated"]] == [["populated", "0"]]
