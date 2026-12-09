"""Bounded shell observation bridge; target mutation is intentionally unavailable."""
import os
import re
import secrets

from tools.bbox_rehearsal import require
from tools.bbox_socket_port import SocketPort
from tools.bbox_stock_observe import MAX_SERIAL, identity_query, parse_identity

STATUS = re.compile(rb'\{"phase":([0-5]),"ready":(true|false),"ring_frames":(0|[1-9][0-9]{0,3})\}')
IDENTITIES = {"baseline_identity", "recheck_identity", "confirm_replacement"}


class SerialFrames:
    """One outstanding query, exact echo/nonce/prompt, no scrollback scanning."""

    def __init__(self):
        self.pending = None
        self.raw = bytearray()
        self.frame = bytearray()

    def begin(self, action):
        require(self.pending is None, "serial transaction already pending")
        nonce = secrets.token_hex(16).encode("ascii")
        if action.kind in IDENTITIES:
            query = identity_query(nonce)
        elif action.kind == "status":
            query = (b"echo I" + nonce + b"; cat /dev/canopy/status && echo E" + nonce)
        else:
            require(False, "target mutation not admitted")
        self.pending = action, nonce, query
        return query + b"\n"

    def feed(self, data, now):
        room = 65536 - len(self.raw)
        self.raw.extend(data[:room])
        require(len(data) <= room, "serial transcript budget")
        require(self.pending is not None, "unsolicited serial data")
        action, nonce, query = self.pending
        require(now < action.deadline_ns, "serial reply deadline")
        self.frame.extend(data)
        require(len(self.frame) <= MAX_SERIAL, "serial response budget")
        # The marker prevents a prompt-looking line in the command output from
        # being treated as the end of a valid response.
        raw = bytes(self.frame)
        normalized = raw.replace(b"\r\r\n", b"\n").replace(b"\r\n", b"\n")
        prefix = b"# " + query + b"\nI" + nonce + b"\n"
        require(prefix.startswith(normalized) or normalized.startswith(prefix)
                or (normalized.endswith((b"\r", b"\r\r"))
                    and prefix.startswith(normalized.rstrip(b"\r"))), "serial echo mismatch")
        end = b"\nE" + nonce + b"\n# "
        if not normalized.endswith(end):
            require(end not in normalized, "trailing serial bytes")
            return None
        if action.kind in IDENTITIES:
            ident = parse_identity(raw, nonce)
            payload = f"IDENT {ident.driver_pid} {ident.slm_active_pid} {ident.io_sock_pid} {ident.driver_path}"
        else:
            match = STATUS.fullmatch(normalized[len(prefix):-len(end)])
            require(match is not None and int(match[3]) <= 2048, "invalid recorder status envelope")
            payload = f"STATUS {int(match[1])} {int(match[2] == b'true')}"
        self.pending = None
        self.frame.clear()
        return f"F1 {action.token} {payload}\n".encode("ascii")


class ReadOnlySerialPort(SocketPort):
    """Real nonblocking pipe I/O with a strict stock-shaped observer.

    Takes an owned serial child whose next byte is the initial '# ' prompt.
    This port cannot deliver single_trigger and must not be used for a target run.
    Raw guest stdout is separate from synthesized Adapter lines.
    """

    def __init__(self, serial, sender, *, capture):
        super().__init__(serial, sender, self.frames_encode, capture=capture)
        self.frames = SerialFrames()
        self.prompt = bytearray()

    def frames_encode(self, action):
        require(self.prompt == b"# ", "initial serial prompt absent")
        return self.frames.begin(action)

    def _drain(self, batch):
        raw_batch = []
        super()._drain(raw_batch)
        for name, data in raw_batch:
            if name == "capture_ready":
                # Do not give the adapter readiness until both sides are ready.
                self.announce = False
            elif name == "serial" and self.prompt != b"# ":
                self.prompt.extend(data)
                require(b"# ".startswith(self.prompt), "unexpected initial serial prompt")
            elif name == "serial":
                reply = self.frames.feed(data, self.now_ns())
                if reply:
                    batch.append(("serial", reply))
            else:
                batch.append((name, data))
        if self.ready and self.prompt == b"# " and not getattr(self, "reported_ready", False):
            self.reported_ready = True
            batch.append(("capture_ready", os.getpid()))
