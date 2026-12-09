"""F1 byte-stream adapter; does not launch or encode target commands."""
import hashlib
import re
from dataclasses import dataclass, field

from tools.bbox_controller import Action, Controller, COUNT, Identity, NS, Rejected

SETUP_NS = NS
OVERALL_NS = 14 * NS
STATUS_POLL_NS = NS // 20
STREAMS = ("serial", "capture", "capture_err", "sender", "sender_err", "serial_err")
CAPS = dict(zip(STREAMS, (32768, 400000, 4096, 4096, 4096, 4096)))
IDENTITY = re.compile(r"IDENT ([0-9]{1,10}) ([0-9]{1,10}) ([0-9]{1,10}) ([!-~]{1,128})")
REPLY = re.compile(r"F1 ([0-9]{1,5}) (.+)")


@dataclass
class Receipt:
    raw: dict = field(default_factory=lambda: {name: bytearray() for name in STREAMS})
    actions: list = field(default_factory=list)
    cleanup: dict = field(default_factory=dict)
    result: dict | None = None
    error: str | None = None

    def manifest(self):
        return {
            "scope": "HOST_SYNTHETIC serial/capture rehearsal",
            "streams": {key: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                        for key, data in self.raw.items()},
            "actions": self.actions, "cleanup": self.cleanup,
            "result": self.result, "error": self.error,
        }


def require(condition, message):
    if not condition:
        raise Rejected(message)


def identity(payload):
    match = IDENTITY.fullmatch(payload)
    require(match is not None, "malformed serial identity")
    driver, slm, sock, path = match.groups()
    return Identity(int(driver), int(slm), int(sock), path)


class Adapter:
    """Drive a port with bounded polls and newline-framed byte input.

    The port's poll(deadline_ns) returns (now_ns, ordered batch); all bytes
    currently visible must be drained into that batch before actions dispatch.
    Poll returns measured time even on scheduler overrun. Methods must be
    bounded; a target launcher and protocol are not supplied by this module.
    """

    def __init__(self, port):
        self.port = port
        self.c = Controller()
        self.r = Receipt()
        self.buffers = {name: b"" for name in ("serial", "capture")}
        self.sender_stdout = bytearray()
        self.now = -1
        self.capture_pid = None
        self.capture_exit = False
        self.capture_drops = None
        self.capture_stopping = False
        self.pending = None
        self.reply = None
        self.outgoing = None
        self.status_token = 4
        self.next_status = 0

    def record_request(self, action):
        self.r.actions.append({"ns": self.now, "kind": action.kind, "token": action.token,
                               "deadline_ns": action.deadline_ns, "pid": action.pid})
        self.port.request(action)

    def serial_line(self, line):
        match = REPLY.fullmatch(line)
        require(match is not None and self.pending is not None and self.reply is None
                and int(match[1]) == self.pending.token, "unbound or duplicate serial reply")
        self.reply = match[2]

    def feed(self, name, data):
        require(isinstance(data, bytes) and bool(data), "invalid stream chunk")
        require(not name.endswith("_err"), f"{name} diagnostic")
        if name not in self.buffers:
            require(not self.c.sender_done, "sender bytes after exit")
            self.sender_stdout.extend(data)
            return
        require(name != "capture" or not self.capture_exit, "capture bytes after exit")
        *lines, self.buffers[name] = (self.buffers[name] + data).split(b"\n")
        require(len(self.buffers[name]) <= 192, "oversized partial line")
        for raw_line in lines:
            line = raw_line.removesuffix(b"\r").decode("ascii")
            require(len(line) <= 192, "oversized stream line")
            if name == "serial":
                self.serial_line(line)
            else:
                action = self.c.capture_row(self.now, line)
                if action:
                    self.outgoing = action

    def accept_reply(self):
        action, payload = self.pending, self.reply
        require(self.now < action.deadline_ns, f"{action.kind} deadline")
        self.pending = self.reply = None
        if action.kind == "baseline_identity":
            self.c.capture_ready(self.now, identity(payload), capture_pid=self.capture_pid,
                                 alive=True, diagnostics="")
            # Refresh just before spawn; parsing and the scheduler can
            # consume part of the setup window after poll returned.
            started = self.port.now_ns() if hasattr(self.port, "now_ns") else self.now
            require(started < action.deadline_ns, "sender setup deadline")
            self.c.sender_started(started)
            self.port.start_sender()
        elif action.kind == "recheck_identity":
            self.outgoing = self.c.rechecked(self.now, action.token, identity(payload),
                                             sender_alive=not self.c.sender_done,
                                             capture_alive=not self.capture_exit)
        elif action.kind == "single_trigger":
            require(payload == "ACK 0", "trigger unacknowledged; do not repeat")
            self.c.trigger_ack(self.now, action.token, 0)
        elif action.kind == "status":
            match = re.fullmatch(r"STATUS ([0-9]) ([01])", payload)
            require(match is not None, "malformed recorder status")
            self.outgoing = self.c.status(self.now, int(match[1]), ready=match[2] == "1")
            self.next_status = self.now + STATUS_POLL_NS
        elif action.kind == "confirm_replacement":
            self.c.confirmed(self.now, action.token, identity(payload))

    def event(self, name, payload):
        if name in STREAMS:
            self.feed(name, payload)
        elif name == "capture_ready":
            require(self.capture_pid is None and self.c.started is None, "duplicate capture readiness")
            require(type(payload) is int and payload > 0, "invalid capture PID")
            self.capture_pid = payload
        elif name == "sender_exit":
            self.c.sender_exit(self.now, payload, self.sender_stdout.decode("ascii"))
        elif name == "capture_drops":
            require(self.capture_stopping and self.capture_drops is None
                    and type(payload) is int and payload >= 0, "invalid final drop receipt")
            self.capture_drops = payload
            self.r.cleanup["capture_final_drops_zero"] = payload == 0
        elif name == "capture_exit":
            require(type(payload) is int and payload == 0 and self.capture_stopping
                    and not self.capture_exit and not self.buffers["capture"],
                    "capture exit not clean")
            self.capture_exit = True
        else:
            raise Rejected(str(payload) if name == "transport_fault" else f"unexpected event: {name}")

    def save(self, batch):
        # Save the entire delivered batch before parsing it.
        overflow = set()
        for name, data in batch:
            if name in STREAMS and isinstance(data, bytes):
                raw = self.r.raw[name]
                room = CAPS[name] - len(raw)
                raw.extend(data[:room])
                if len(data) > room:
                    overflow.add(name)
        require(not overflow, f"receipt size limit: {', '.join(sorted(overflow))}")

    def drive(self):
        self.now = 0
        baseline_sent = False
        for _ in range(20000):
            deadlines = [OVERALL_NS, self.now + STATUS_POLL_NS]
            if self.pending:
                deadlines.append(self.pending.deadline_ns)
            if not baseline_sent:
                deadlines.append(SETUP_NS)
            if self.outgoing:
                deadlines.append(self.outgoing.deadline_ns)
            deadline = min(deadlines)
            now, batch = self.port.poll(deadline)
            self.save(batch)
            require(self.now <= now < OVERALL_NS, "adapter clock/overall deadline")
            self.now = now
            self.c.tick(now)
            for name, payload in batch:
                self.event(name, payload)
            if self.pending:
                require(now < self.pending.deadline_ns, f"{self.pending.kind} deadline")
            if not baseline_sent:
                require(now < SETUP_NS, "setup deadline")
                if self.capture_pid is not None:
                    baseline_sent = True
                    self.pending = Action("baseline_identity", 0, SETUP_NS)
                    self.record_request(self.pending)
            # Defer the recheck reply while a partial row is buffered. A
            # same-batch diagnostic or sequence 800 must veto delivery.
            if (self.reply is not None and not self.buffers["serial"]
                    and (self.pending.kind != "recheck_identity" or not self.buffers["capture"])):
                self.accept_reply()
            if self.c.phase == "recovery" and not self.pending and not self.outgoing and now >= self.next_status:
                self.outgoing = Action("status", self.status_token, self.c.recovery_deadline)
                self.status_token += 1
            if self.outgoing and not self.pending:
                action = self.outgoing
                self.outgoing = None
                require(now < action.deadline_ns, f"{action.kind} dispatch deadline")
                self.pending = action
                try:
                    self.record_request(action)
                except Exception as exc:
                    if action.kind == "single_trigger":
                        raise Rejected("trigger delivery ambiguous; do not repeat") from exc
                    raise
            if (self.c.phase == "draining" and self.c.sender_done and self.c.sent == COUNT
                    and not self.capture_stopping):
                self.capture_stopping = True
                self.port.stop_capture()
            if self.capture_exit:
                require(not self.buffers["serial"], "truncated serial reply")
                drops = self.capture_drops
                if not getattr(self.port, "requires_drop_receipt", False) and drops is None:
                    drops = 0  # legacy synthetic fixture, not kernel evidence
                return self.c.finish_capture(now, stopped_as_expected=True, diagnostics="", drops=drops)
        raise Rejected("adapter poll budget exhausted")

    def run(self):
        try:
            self.r.result = self.drive()
        except Exception as exc:
            self.r.error = str(exc)
        finally:
            for name in ("sender", "capture", "serial"):
                try:
                    self.r.cleanup[name] = self.port.reap(name) is True
                except Exception:
                    self.r.cleanup[name] = False
            if hasattr(self.port, "take_tail"):
                tail = self.port.take_tail()
                try:
                    self.save(tail)
                    require(not tail or self.r.result is None, "unexpected teardown bytes or events")
                except Rejected as exc:
                    self.r.error = "; ".join(filter(None, (self.r.error, str(exc))))
                    self.r.result = None
            if not all(self.r.cleanup.values()):
                self.r.error = "; ".join(filter(None, (self.r.error, "cleanup unconfirmed")))
                self.r.result = None
        return self.r
