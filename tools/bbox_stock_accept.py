"""Stock F1 recorder protocol; only the guarded runner supplies native authority."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import uuid

from .bbox_controller import DRIVER
from .bbox_serial import IDENTITIES, STATUS, ReadOnlySerialPort
from .bbox_rehearsal import Adapter, require
from .bbox_stock_observe import MAX_SERIAL, identity_query, parse_identity
from .bounded_runner import put
from .serial_readback import MAX_PAYLOAD_BYTES, parse_readback

ROOT = Path(__file__).resolve().parents[1]
STATUS_READ = b"cat /dev/canopy/status"
SLOG = b"/proc/boot/slog2info -b canopy-bbox -f -S -t"
PHASE = re.compile(rb"[0-9]+\.[0-9]+ +canopy[-_]bbox\.([1-9][0-9]*) +phases\*? +[0-9]+ +0 +SLOG2_INFO +phase=([1-5]) dead=([0-9]+) new=([0-9]+)")
THREAD = re.compile(rb"([1-9][0-9]*) +([1-9][0-9]*) +([0-9]+[fros])")


def evidence(receipt, name, data):
    with (receipt / name).open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(receipt, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def envelope(body, nonce):
    return (b"echo I" + nonce + b"; " + body
            + b" && printf '%s%s\\n' E " + nonce)


def unpack(raw, wire, nonce):
    raw = raw.replace(b"\r\r\n", b"\n").replace(b"\r\n", b"\n")
    start = wire + b"\nI" + nonce + b"\n"
    end = b"E" + nonce + b"\n"
    require(raw.startswith(start) and raw.endswith(end), "stock serial envelope mismatch")
    data = raw[len(start):-len(end)]
    require(not data or data.endswith(b"\n"), "stock output missing newline")
    return data


def query(channel, body, receipt, name, cap=MAX_SERIAL):
    nonce = uuid.uuid4().hex.encode()
    wire = envelope(body, nonce)
    raw = channel._request(wire + b"\n", b"E" + nonce, 12, cap)
    evidence(receipt, name, raw)
    return unpack(raw, wire, nonce)


def status(data):
    m = STATUS.fullmatch(data.removesuffix(b"\n"))
    require(m is not None and int(m[3]) <= 2048, "bad stock recorder status")
    return int(m[1]), m[2] == b"true", int(m[3])


def fifo(data, pid):
    rows = data.splitlines()
    require(rows and [word.lower() for word in rows[0].split()] == [b"pid", b"tid", b"prio"],
            "unexpected pidin FIFO header")
    threads = {}
    for row in rows[1:]:
        m = THREAD.fullmatch(row.strip())
        require(m and int(m[1]) == pid and int(m[2]) not in threads, "ambiguous recorder thread identity")
        threads[int(m[2])] = m[3]
    require(set(threads) == {1, 2} and threads[2] == b"20f", "recorder worker not FIFO 20")


def phases(data):
    out = []
    for row in data.splitlines():
        m = PHASE.fullmatch(row.strip())
        require(m, "unexpected slog2 phase row")
        out.append(tuple(map(int, m.groups())))
    return out


def launch_and_arm(channel, guest_dir, baseline, receipt):
    guest = guest_dir.encode()
    require(re.fullmatch(rb"/tmp/cb-[a-f0-9]{16}", guest), "bad recorder directory")
    exe = guest + b"/bbox"
    logfile = guest + b"/recorder.log"
    raw = query(channel, b"chmod 700 " + exe + b" " + exe + b"-ctl && { " +
                exe + b" " + DRIVER.encode() + b" >" + logfile +
                b" 2>&1 & cb_pid=$!; printf 'REC_PID=%s\\n' \"$cb_pid\"; }",
                receipt, "recorder-start.serial")
    # Stock ksh can print a job notice immediately before or after $!.
    rows = raw.splitlines()
    candidates = [re.fullmatch(rb"REC_PID=([1-9][0-9]{0,9})", row) for row in rows]
    pids = [m[1] for m in candidates if m]
    require(len(pids) == 1 and int(pids[0]) <= 2147483647 and all(
        m or re.fullmatch(rb"\[[1-9][0-9]*\] +" + pids[0], row)
        for m, row in zip(candidates, rows)), "ambiguous recorder launch PID")
    pid = int(pids[0])
    require(pid not in (baseline.driver_pid, baseline.io_sock_pid), "recorder PID conflicts")
    ready = query(channel, b"sleep 1 && cat " + logfile, receipt, "recorder-ready.serial")
    require(ready == b"CANOPY_BBOX_READY\n", "recorder did not report clean READY")
    proc = query(channel, b"pidin -p " + pids[0] + b" ar", receipt, "recorder-process.serial")
    require(len(proc.splitlines()) == 2 and proc.splitlines()[0].split() == [b"pid", b"Arguments"]
            and proc.splitlines()[1].split() == [pids[0], exe, DRIVER.encode()], "recorder argv mismatch")
    fifo(query(channel, b"pidin -p " + pids[0] + b" -F '%a %b %p'", receipt, "recorder-fifo.serial"), pid)
    require(status(query(channel, STATUS_READ, receipt, "recorder-idle.serial")) == (0, False, 0),
            "recorder not initially idle")
    arm = exe + b"-ctl arm " + str(baseline.driver_pid).encode()
    require(query(channel, arm, receipt, "recorder-arm.serial") == b"", "arm diagnostics")
    require(status(query(channel, STATUS_READ, receipt, "recorder-armed.serial")) == (1, False, 0),
            "recorder did not arm empty")
    require(phases(query(channel, SLOG, receipt, "recorder-arm-slog.serial")) == [(pid, 1, baseline.driver_pid, 0)],
            "missing PID-bound arm slog2")
    return pid


class StockFrames:
    def __init__(self, baseline, authorize):
        self.baseline = baseline
        self.authorize = authorize
        self.pending = None
        self.raw = bytearray()
        self.frame = bytearray()

    def begin(self, action):
        require(self.pending is None, "serial already pending")
        nonce = uuid.uuid4().hex.encode()
        if action.kind in IDENTITIES:
            wire = identity_query(nonce).rsplit(b" && echo E", 1)[0]
            wire += b" && printf '%s%s\\n' E " + nonce
        else:
            if action.kind == "status":
                body = STATUS_READ
            else:
                require(action.kind == "single_trigger" and action.token == 2
                        and action.pid == self.baseline.driver_pid, "invalid trigger action")
                self.authorize(action)
                body = b"kill -KILL " + str(action.pid).encode()
            wire = envelope(body, nonce)
        self.pending = action, nonce, wire
        return wire + b"\n"

    def feed(self, data, now):
        room = 65536 - len(self.raw)
        self.raw.extend(data[:room])
        require(len(data) <= room and self.pending is not None, "unsolicited or oversized serial")
        action, nonce, wire = self.pending
        require(now < action.deadline_ns, "serial reply deadline")
        self.frame.extend(data)
        require(len(self.frame) <= MAX_SERIAL, "serial reply bound")
        normalized = bytes(self.frame).replace(b"\r\r\n", b"\n").replace(b"\r\n", b"\n")
        end = b"E" + nonce + b"\n# "
        if not normalized.endswith(end):
            require(end not in normalized, "trailing serial bytes")
            return None
        require(normalized.count(end) == 1, "duplicate serial reply envelope")
        data = unpack(normalized[:-2], wire, nonce)
        if action.kind in IDENTITIES:
            ident = parse_identity(b"# " + identity_query(nonce) + b"\nI" + nonce + b"\n" + data + end, nonce)
            if action.kind != "confirm_replacement":
                require(ident == self.baseline, "armed driver identity changed")
            payload = f"IDENT {ident.driver_pid} {ident.slm_active_pid} {ident.io_sock_pid} {ident.driver_path}"
        elif action.kind == "single_trigger":
            require(data == b"", "trigger diagnostic; do not repeat")
            payload = "ACK 0"
        else:
            phase, ready, _ = status(data)
            payload = f"STATUS {phase} {int(ready)}"
        self.pending = None
        self.frame.clear()
        return f"F1 {action.token} {payload}\n".encode()


class StockPort(ReadOnlySerialPort):
    """Borrow a staged serial child; the guarded caller joins it after readback."""
    def __init__(self, child, sender, bus, frames, intent):
        super().__init__(child, sender, capture=lambda **_: bus)
        self.prompt = b"# "  # consumed by setup channel
        self.frames = frames
        self.intent = intent

    def _trigger_boundary(self):
        self.intent()
        super()._trigger_boundary()

    def reap(self, name):
        if name == "serial":
            # Quiescent return, not a child-join claim.
            return (self.children["serial"].poll() is None
                    and self.frames.pending is None and "serial" in self.readers
                    and "serial_err" in self.readers)
        return super().reap(name)


def run_stream(child, sender, bus, baseline, authorize, receipt):
    def intent():
        a = frames.pending[0]
        put(receipt / "trigger-intent.json", {"pid": a.pid, "token": a.token, "deadline_ns": a.deadline_ns,
                                             "port_ns": port.now_ns(), "delivery": "not established"})
    frames = StockFrames(baseline, authorize)
    port = StockPort(child, sender, bus, frames, intent)
    observed = Adapter(port).run()
    for name, data in observed.raw.items():
        evidence(receipt, name + ".bin", data)
    evidence(receipt, "stock-stream.serial", frames.raw)
    manifest = observed.manifest()
    manifest["scope"] = "bounded stock protocol (not native acceptance)"
    manifest["cleanup"]["serial_quiescent"] = manifest["cleanup"].pop("serial")
    put(receipt / "controller.json", manifest)
    require(observed.error is None and observed.result, observed.error or "controller incomplete")
    return observed.result


def recover(channel, pid, result, receipt, *, synthetic=False):
    old, new = result["old_pid"], result["new_pid"]
    require(phases(query(channel, SLOG, receipt, "recorder-recovery-slog.serial")) ==
            [(pid, 1, old, 0), (pid, 2, old, 0), (pid, 3, old, new), (pid, 4, old, new)],
            "missing ordered arm/death/replacement/recovery slog2")
    data = query(channel, b"od -An -v -tx1 /dev/canopy/incidents/1", receipt,
                 "incident-readback.serial", 4 * MAX_PAYLOAD_BYTES + 8192)
    raw = parse_readback(b"BEGIN\n" + data + b"END\n", b"BEGIN", b"END")
    require(0 < len(raw) <= MAX_PAYLOAD_BYTES, "incident byte count")
    path = receipt / "incident.json"
    binding = evidence(receipt, path.name, raw)
    capture = receipt / "capture.bin"
    node = shutil.which("node") if synthetic else "/usr/bin/node"
    require(node, "Node unavailable for independent verifier")
    argv = [node, str(ROOT / "tools/incident_pack/verify_bbox.js"), str(path), str(capture), "vcan1"]
    check = subprocess.run(argv + (["--synthetic"] if synthetic else []),
                           capture_output=True, timeout=8, env={"LC_ALL": "C"})
    evidence(receipt, "verifier.stdout", check.stdout)
    evidence(receipt, "verifier.stderr", check.stderr)
    require(check.returncode == 0 and json.loads(check.stdout)["status"] == "PASS",
            "independent capture verifier rejected incident")
    model = json.loads(raw)
    require((model["dead_pid"], model["new_pid"]) == (old, new), "incident/controller PID mismatch")
    put(receipt / "acceptance-inputs.json", {"incident": binding,
        "capture": {"bytes": capture.stat().st_size, "sha256": hashlib.sha256(capture.read_bytes()).hexdigest()},
        "desk_import": "pending — use exact incident.json, verify SHA-256"})
    return binding
