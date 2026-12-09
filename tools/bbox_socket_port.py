"""Receive-only, nonblocking F1 capture port. No target launcher or CAN TX."""
import os
import select
import socket
import struct

from tools.bbox_pipe_port import PipePort
from tools.bbox_rehearsal import require
from tools.bbox_stock_observe import SO_TIMESTAMPNS, open_capture, socket_drops

# Linux x86-64 ABI (matches the can_frame layout and SO_TIMESTAMPNS_OLD).
FRAME = struct.Struct("=IB3x8s")
STAMP = struct.Struct("=qq")
QUIET_NS = 50_000_000
STOP_NS = 500_000_000
MAX_DRAIN = 4096


def capture_row(bus):
    data, ancillary, flags, _ = bus.recvmsg(FRAME.size, socket.CMSG_SPACE(STAMP.size))
    require(flags == 0 and len(data) == FRAME.size, "truncated CAN capture datagram")
    cid, length, payload = FRAME.unpack(data)
    require(cid in (0x123, 0x124) and length == 4, "unexpected CAN frame")
    require(len(ancillary) == 1, "missing or extra CAN timestamp")
    level, kind, stamp = ancillary[0]
    require((level, kind, len(stamp)) == (socket.SOL_SOCKET, SO_TIMESTAMPNS, STAMP.size),
            "invalid CAN timestamp metadata")
    sec, ns = STAMP.unpack(stamp)
    require(0 <= sec < 10**12 and 0 <= ns < 10**9, "invalid CAN timestamp")
    return f"({sec}.{ns // 1000:06d}) vcan1 {cid:x}#{payload[:4].hex()}\n".encode()


class SocketPort(PipePort):
    """Pipe-backed serial/sender, with capture owned directly by this process.

    The caller must supply an audited serial bridge and owned sender. The port
    does not pick or open a serial endpoint or choose the sender command.
    """
    requires_drop_receipt = True

    def __init__(self, serial, sender, encode, *, capture=open_capture):
        super().__init__(serial, capture, sender, encode)
        self.bus = None
        self.announce = False
        self.stop_ns = None
        self.last_activity_ns = None

    def _start(self):
        self._start_serial()
        self.bus = self.launch_capture(timestamp=True)
        require(socket_drops(self.bus) == 0, "capture drops before readiness")
        self.announce = self.ready = True

    def _drain(self, batch):
        super()._drain(batch)
        if self.bus is None:
            return
        if self.announce:
            self.announce = False
            batch.append(("capture_ready", os.getpid()))
        for _ in range(MAX_DRAIN):
            try:
                row = capture_row(self.bus)
            except BlockingIOError:
                break
            batch.append(("capture", row))
            if self.stopping:
                self.last_activity_ns = self.now_ns()
        else:
            require(False, "capture drain budget exceeded")
        drops = socket_drops(self.bus)
        if self.stopping:
            now = self.now_ns()
            require(now < self.stop_ns + STOP_NS, "capture did not quiesce")
            if now >= self.last_activity_ns + QUIET_NS:
                # Recheck readability after the counter sample. Any pending
                # datagram resets quiescence when drained on the next poll.
                if not select.select([self.bus], [], [], 0)[0]:
                    self.bus.close()
                    self.bus = None
                    batch.extend((("capture_drops", drops), ("capture_exit", 0)))
                    return
        require(drops == 0, f"capture socket drops: {drops}")

    def _wait(self, deadline_ns):
        files = list(self.readers.values())
        if self.bus is not None:
            files.append(self.bus)
            if self.stopping:
                deadline_ns = min(deadline_ns, self.last_activity_ns + QUIET_NS,
                                  self.stop_ns + STOP_NS)
        select.select(files, [], [], max(0, (deadline_ns - self.now_ns()) / 1e9))

    def _trigger_healthy(self):
        return self.ready and not self.stopping and self.bus is not None and all(
            n in self.readers and n + "_err" in self.readers
            and self.children[n].poll() is None for n in ("serial", "sender"))

    def stop_capture(self):
        require(not self.stopping and self.bus is not None, "capture not alive at stop")
        self.stopping = True
        self.stop_ns = self.last_activity_ns = self.now_ns()

    def reap(self, name):
        if name == "capture":
            if self.bus is not None:
                self.bus.close()
                self.bus = None
            return True
        return super().reap(name)
