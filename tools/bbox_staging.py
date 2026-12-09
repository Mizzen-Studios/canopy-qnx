"""Bounded byte staging on an already isolated shell transport; no launcher."""
import os
import re
import select
import time
import uuid

from .serial_readback import LINE_BYTES, MAX_PAYLOAD_BYTES, destination_valid, parse_readback, transfer

BURST = 96
PACE = .01
QUIET = .02
REPLY_BOUND = 4 * MAX_PAYLOAD_BYTES + 8192


def strict_lines(raw):
    if not raw.endswith(b"\n"):
        raise ValueError("unterminated staging reply")
    lines = [line.removesuffix(b"\r") for line in raw.split(b"\n")[:-1]]
    if lines and lines[0].endswith(b"\r"):
        lines[0] = lines[0][:-1]  # Stock ksh echo can carry CR CR LF.
    if any(re.search(rb"[^\x09\x20-\x7e]", line) for line in lines):
        raise ValueError("unexpected terminal control bytes")
    return [line for line in lines if line]


class StagingChannel:
    """Exclusive nonblocking fd ownership during staging; never logs wire bytes."""

    def __init__(self, reader, writer, *, allow_exact_echo=False):
        self.reader, self.writer = reader, writer
        for fd in {reader, writer}:
            if os.get_blocking(fd):
                raise ValueError("staging fds must be nonblocking")
        self.echo_off = False
        self.allow_exact_echo = allow_exact_echo
        self.failed = False

    def _reply_lines(self, reply, wire):
        # Do not use the display normalizer for admission: ANSI or embedded
        # CR must not turn arbitrary terminal text into an authentic frame.
        lines = strict_lines(reply)
        if lines and lines[0] == wire[:-1] and getattr(self, "allow_exact_echo", False):
            lines.pop(0)
        return lines

    def _request(self, wire, marker, seconds, cap=4096):
        if (not 0 < seconds <= 120 or not wire.endswith(b"\n")
                or marker in wire or wire.count(b"\n") != 1 or len(wire) > LINE_BYTES):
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
            if marker in data and any(
                    line in (marker, marker + b"\r") for line in data.split(b"\n")[:-1]):
                break
            read(remaining())
        quiet = time.monotonic() + QUIET
        while (left := quiet - time.monotonic()) > 0:
            read(min(left, remaining()))
        remaining()
        data = self._finish_reply(bytes(data), end, cap)
        if strict_lines(data).count(marker) != 1:
            raise ValueError("duplicate staging marker")
        return bytes(data)

    def _finish_reply(self, raw, end, cap):
        return raw

    def disable_echo(self, *, deadline=None):
        self.echo_off = False

        def budget():
            return 20 if deadline is None else min(20, deadline - time.monotonic())

        def command(prefix, tag):
            nonce = uuid.uuid4().hex.encode()
            marker = tag + nonce
            wire = prefix + b" && printf '\\n%s%s\\n' '" + tag + b"' '" + nonce + b"'\n"
            return wire, marker

        wire, marker = command(b"stty -echo", b"ECHO_SET_")
        self._request(wire, marker, budget())
        wire, marker = command(b"stty -a", b"ECHO_CHECK_")
        reply = self._request(wire, marker, budget())
        tokens = re.split(rb"[\s;]+", reply)
        if wire.strip() in reply or tokens.count(b"-echo") != 1 or b"echo" in tokens:
            raise ValueError("unable to verify tty echo disabled")
        self.echo_off = True

    def _require_channel(self):
        if getattr(self, "failed", False):
            raise ValueError("staging session poisoned")
        if not (self.echo_off or getattr(self, "allow_exact_echo", False)):
            raise ValueError("tty echo policy not selected")

    def exchange(self, wire, marker, seconds):
        self._require_channel()
        reply = self._request(wire, marker, seconds)
        if self._reply_lines(reply, wire) != [marker]:
            raise ValueError("unexpected staging ACK framing (echo, duplicate or stale ACK)")
        return marker + b"\n"

    def readback(self, path, seconds):
        self._require_channel()
        if not destination_valid(path):
            raise ValueError("readback destination")
        nonce = uuid.uuid4().hex.encode()
        begin, end, status, done = [p + nonce for p in
                                    (b"CB_BEGIN_", b"CB_END_", b"CB_RC_", b"CB_DONE_")]
        wire = (b"printf '\\nCB_BEGIN_%s\\n' '" + nonce + b"'; od -An -v -tx1 " + path.encode("ascii")
                + b"; cb_rc=$?; printf 'CB_END_%s\\nCB_RC_%s=%s\\nCB_DONE_%s\\n' '"
                + nonce + b"' '" + nonce + b"' \"$cb_rc\" '" + nonce + b"'\n")
        raw = self._request(wire, done, seconds, REPLY_BOUND)
        lines = self._reply_lines(raw, wire)
        if len(lines) < 4 or lines[0] != begin or lines[-3:] != [end, status + b"=0", done]:
            raise ValueError("od framing or status")
        return parse_readback(b"\n".join(lines) + b"\n", begin, end)

    def stage(self, data, path, log, budget):
        try:
            return transfer(data, path, self.exchange, log, readback=self.readback, budget=budget)
        except BaseException:
            self.failed = True
            self.echo_off = False
            raise
