"""Bounded byte staging on an already isolated shell transport; no launcher."""
import os
import re
import select
import time
import uuid

from .recording_transport import match_lines
from .serial_readback import LINE_BYTES, MAX_PAYLOAD_BYTES, destination_valid, parse_readback, transfer

BURST = 96
PACE = .01
QUIET = .02
REPLY_BOUND = 4 * MAX_PAYLOAD_BYTES + 8192


class StagingChannel:
    """Exclusive nonblocking fd ownership during staging; never logs wire bytes."""

    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer
        for fd in {reader, writer}:
            if os.get_blocking(fd):
                raise ValueError("staging fds must be nonblocking")
        self.echo_off = False

    def _request(self, wire, marker, seconds, cap=4096):
        if (not 0 < seconds <= 120 or not wire.endswith(b"\n")
                or wire.count(b"\n") != 1 or len(wire) > LINE_BYTES):
            raise ValueError("staging wire bounds")
        end = time.monotonic() + seconds
        data = bytearray()

        def read(wait):
            if select.select([self.reader], [], [], wait)[0]:
                try:
                    chunk = os.read(self.reader, 8192)
                except BlockingIOError:
                    return
                if not chunk:
                    raise EOFError("staging read EOF")
                data.extend(chunk)
                if len(data) > cap:
                    raise ValueError("staging reply bound")

        def remaining():
            left = end - time.monotonic()
            if left <= 0:
                raise TimeoutError("staging exchange deadline")
            return left

        sent = 0
        while sent < len(wire):
            rd, wr, _ = select.select([self.reader], [self.writer], [], remaining())
            if rd:
                read(0)
            if wr:
                remaining()
                try:
                    count = os.write(self.writer, wire[sent:sent + BURST])
                except BlockingIOError:
                    continue  # Kernel accepted zero bytes; never resend accepted bytes.
                if count <= 0:
                    raise EOFError("staging write EOF")
                sent += count
                time.sleep(min(PACE, remaining()))
        while True:
            # Exclude an unterminated last line. Avoid normalizing the growing
            # readback on every read while od is streaming.
            if marker in data and marker in match_lines(data)[:-1]:
                break
            read(remaining())
        quiet = time.monotonic() + QUIET
        while (left := quiet - time.monotonic()) > 0:
            read(min(left, remaining()))
        remaining()
        if match_lines(data)[:-1].count(marker) != 1:
            raise ValueError("duplicate staging marker")
        return bytes(data)

    def disable_echo(self, *, deadline=None):
        self.echo_off = False

        def budget():
            return 20 if deadline is None else min(20, deadline - time.monotonic())

        marker = ("ECHO_SET_" + uuid.uuid4().hex).encode()
        self._request(b"stty -echo && printf '\\n%s\\n' '" + marker + b"'\n", marker, budget())
        marker = ("ECHO_CHECK_" + uuid.uuid4().hex).encode()
        wire = b"stty -a && printf '\\n%s\\n' '" + marker + b"'\n"
        reply = self._request(wire, marker, budget())
        tokens = re.split(rb"[\s;]+", reply)
        if wire.strip() in reply or tokens.count(b"-echo") != 1 or b"echo" in tokens:
            raise ValueError("unable to verify tty echo disabled")
        self.echo_off = True

    def exchange(self, wire, marker, seconds):
        if not self.echo_off:
            raise ValueError("tty echo not verified")
        return self._request(wire, marker, seconds)

    def readback(self, path, seconds):
        if not self.echo_off:
            raise ValueError("tty echo not verified")
        if not destination_valid(path):
            raise ValueError("readback destination")
        nonce = uuid.uuid4().hex.encode()
        begin, end, status, done = [p + nonce for p in
                                    (b"CB_BEGIN_", b"CB_END_", b"CB_RC_", b"CB_DONE_")]
        wire = (b"printf '\\n%s\\n' '" + begin + b"'; od -An -v -tx1 " + path.encode("ascii")
                + b"; cb_rc=$?; printf '%s\\n' '" + end + b"'; printf '%s=%s\\n' '"
                + status + b"' \"$cb_rc\"; printf '%s\\n' '" + done + b"'\n")
        raw = self._request(wire, done, seconds, REPLY_BOUND)
        lines = match_lines(raw)
        statuses = [line for line in lines if line.startswith(status)]
        if statuses != [status + b"=0"] or lines[lines.index(end) + 1:lines.index(done)] != statuses:
            raise ValueError("od status or order")
        if not lines.index(begin) < lines.index(end) < lines.index(done):
            raise ValueError("od framing order")
        return parse_readback(raw, begin, end)

    def stage(self, data, path, log, budget):
        try:
            return transfer(data, path, self.exchange, log, readback=self.readback, budget=budget)
        except BaseException:
            self.echo_off = False
            raise
