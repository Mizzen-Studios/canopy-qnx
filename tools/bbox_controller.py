"""F1 event-driven controller. No subprocess, socket, signal, or guest I/O.

An admitted transport must deliver events in observation order and enforce returned
action deadlines independently. This module never executes an action.
"""
from dataclasses import dataclass
import re

NS = 1_000_000_000
DRIVER = "/proc/boot/dev-can-linux"
COUNT = 2000
WARMUP_LAST = 399
TRIGGER_LAST = 799
WARMUP_NS = 2 * NS
TRIGGER_NS = 4 * NS
RECOVERY_NS = 5 * NS + NS  # five guest seconds plus one serial response second
RUN_NS = 12 * NS
ROW = re.compile(r"\((\d{1,12})\.(\d{6})\) vcan1 (123|124)#([a-fA-F0-9]{8})")


class Rejected(RuntimeError):
    pass


@dataclass(frozen=True)
class Identity:
    driver_pid: int
    slm_active_pid: int
    io_sock_pid: int
    driver_path: str


@dataclass(frozen=True)
class Action:
    kind: str
    token: int
    deadline_ns: int
    pid: int | None = None


class Controller:
    def __init__(self):
        self.phase = "await_capture"
        self.sent = 0
        self.echoes = 0
        self.last_echo = -1
        self.streak = 0
        self.last_capture_us = -1
        self.last_ns = -1
        self.started = None
        self.trigger_deadline = None
        self.recovery_deadline = None
        self.ack_deadline = None
        self.baseline = None
        self.replacement = None
        self.trigger_issued = False
        self.trigger_acknowledged = False
        self.sender_done = False
        self.failure = None

    def _require(self, value, message):
        if not value:
            self.phase = "rejected"
            self.failure = message
            raise Rejected(message)

    def _identity(self, identity):
        self._require(isinstance(identity, Identity), "missing structured identity")
        pids = (identity.driver_pid, identity.slm_active_pid, identity.io_sock_pid)
        self._require(all(type(p) is int and 0 < p <= 2147483647 for p in pids)
                      and identity.driver_pid == identity.slm_active_pid
                      and identity.driver_pid != identity.io_sock_pid
                      and identity.driver_path == DRIVER, "ambiguous driver identity")

    def _time(self, now):
        if self.phase in ("rejected", "complete"):
            raise Rejected(self.failure or "controller already complete")
        self._require(type(now) is int and now >= 0 and now >= self.last_ns, "clock moved backwards")
        self.last_ns = now
        if self.started is None:
            return
        elapsed = now - self.started
        self._require(elapsed < RUN_NS, "run deadline")
        if self.phase == "warmup":
            self._require(elapsed < WARMUP_NS, "warmup deadline")
        if self.phase in ("identity", "trigger_pending"):
            self._require(now < self.trigger_deadline and self.sent <= TRIGGER_LAST + 1,
                          "trigger window closed")
        if self.phase == "trigger_pending":
            self._require(now < self.ack_deadline, "trigger acknowledgment timeout; do not repeat")
        if self.phase in ("trigger_pending", "recovery", "replacement"):
            self._require(now < self.recovery_deadline, "recovery deadline")

    def capture_ready(self, now, identity, *, capture_pid, alive, diagnostics):
        self._time(now)
        self._require(self.phase == "await_capture" and type(capture_pid) is int and capture_pid > 0
                      and alive is True and diagnostics == "", "capture not ready")
        self._identity(identity)
        self.baseline = identity
        self.phase = "await_sender"

    def sender_started(self, now):
        self._time(now)
        self._require(self.phase == "await_sender", "sender started before capture")
        self.started = now
        self.phase = "warmup"

    def tick(self, now):
        self._time(now)

    def capture_row(self, now, row):
        self._time(now)
        self._require(self.started is not None and isinstance(row, str) and len(row) <= 96,
                      "unexpected capture row")
        match = ROW.fullmatch(row)
        self._require(match is not None, "malformed capture, wrong interface or CAN ID")
        sec, usec, cid, data = match.groups()
        capture_us = int(sec) * 1_000_000 + int(usec)
        self._require(capture_us >= self.last_capture_us, "capture timestamp order")
        self.last_capture_us = capture_us
        seq = int.from_bytes(bytes.fromhex(data), "little")
        if cid == "123":
            self._require(seq == self.sent and seq < COUNT, "missing, reordered or extra stimulus")
            self.sent += 1
            self._time(now)  # reject sequence 800 before any pending trigger can be sent
            if self.phase == "warmup":
                self._require(seq <= WARMUP_LAST, "missed warmup sequence window")
            return None
        self._require(self.last_echo < seq < self.sent, "duplicate, reordered or unsolicited echo")
        self.streak = self.streak + 1 if seq == self.last_echo + 1 else 1
        self.last_echo = seq
        self.echoes += 1
        if self.phase == "warmup" and self.streak >= 20:
            self._require(self.sent <= WARMUP_LAST + 1, "warmup sequence window closed")
            self.phase = "identity"
            self.trigger_deadline = self.started + TRIGGER_NS
            return Action("recheck_identity", 1, self.trigger_deadline)
        return None

    def rechecked(self, now, token, identity, *, sender_alive, capture_alive):
        self._time(now)
        self._require(self.phase == "identity" and token == 1 and sender_alive is True
                      and capture_alive is True, "missing fresh identity or stream unavailable")
        self._identity(identity)
        self._require(identity == self.baseline, "pre-trigger process identity changed")
        self.phase = "trigger_pending"
        self.trigger_issued = True  # Intent is irrevocable even if delivery becomes ambiguous.
        self.recovery_deadline = now + RECOVERY_NS
        self.ack_deadline = min(self.trigger_deadline, now + NS)
        return Action("single_trigger", 2, self.ack_deadline, identity.driver_pid)

    def trigger_ack(self, now, token, rc):
        self._time(now)
        self._require(self.phase == "trigger_pending" and token == 2 and type(rc) is int and rc == 0,
                      "trigger unacknowledged; do not repeat")
        self.trigger_acknowledged = True
        self.phase = "recovery"

    def status(self, now, phase, *, ready):
        self._time(now)
        self._require(self.phase == "recovery" and type(phase) is int and type(ready) is bool,
                      "unexpected or malformed recorder status")
        self._require((phase in (1, 2, 3) and not ready) or (phase == 4 and ready),
                      "recorder invalid or inconsistent")
        if ready:
            self.phase = "replacement"
            return Action("confirm_replacement", 3, self.recovery_deadline)
        return None

    def confirmed(self, now, token, identity):
        self._time(now)
        self._require(self.phase == "replacement" and token == 3, "missing replacement check")
        self._identity(identity)
        self._require(identity.driver_pid != self.baseline.driver_pid
                      and identity.io_sock_pid == self.baseline.io_sock_pid, "replacement not established")
        self.replacement = identity
        self.phase = "draining"

    def sender_exit(self, now, rc, stdout):
        self._time(now)
        self._require(self.started is not None and not self.sender_done and type(rc) is int and rc == 0
                      and stdout == "SEND_COMPLETE count=2000 nominal_hz=200 interface=vcan1\n",
                      "incomplete stimulus")
        self._require(self.trigger_acknowledged, "sender ended before acknowledged trigger")
        self.sender_done = True

    def finish_capture(self, now, *, stopped_as_expected, diagnostics, drops):
        self._time(now)
        self._require(self.phase == "draining" and self.sender_done and self.sent == COUNT
                      and stopped_as_expected is True and diagnostics == "" and type(drops) is int
                      and drops == 0, "capture incomplete, failed, or dropped frames")
        self.phase = "complete"
        return {"scope": "controller gates only", "stimulus": self.sent, "echoes": self.echoes,
                "old_pid": self.baseline.driver_pid, "new_pid": self.replacement.driver_pid}

    def capture_fault(self, now):
        self._time(now)
        self._require(False, "capture fault")
