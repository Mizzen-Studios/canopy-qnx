"""Stock-shaped I/O against inert child and AF_UNIX; never execute guest verbs."""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import unittest

from tests.bbox_composed_fixture import FRAME_SENDER
from tools.bbox_controller import Action, DRIVER, Identity
from tools.bbox_rehearsal import Rejected
from tools.bbox_stock_accept import StockFrames, fifo, launch_and_arm, recover, run_stream
from tools.bbox_stock_runner import StockStaging, consume_admission, read_prompt
from tools.bbox_stock_observe import SO_TIMESTAMPNS, socket_drops

GUEST = "/tmp/cb-0123456789abcdef"
INCIDENT = (json.dumps(dict(schema="canopy.incident/3", profile="bbox/1", origin="HOST_SYNTHETIC",
    incident=1, dead_pid=77, new_pid=79, t_kill=15, t_respawn=21,
    t_first_frame_after=28, blackout_us=26, last_seq=99, first_seq=111,
    missing_seq=list(range(100, 111)),
    frames=[dict(direction=d, us=t, data=n.to_bytes(4, "little").hex())
            for d, t, n in [("RX", 2, 99), ("TX", 3, 99), ("RX", 28, 111), ("TX", 30, 111)]]),
    indent=2) + "\n").encode()


def inert_shell(root):
    """Strict dispatcher: even the trigger is interpreted as a model marker."""
    sys.stdout.buffer.write(b"# ")
    sys.stdout.buffer.flush()
    armed = False
    recovered = root / "model-recovered"
    for line in sys.stdin.buffer:
        match = re.fullmatch(rb"echo I([a-f0-9]{32}); (.*) && printf '%s%s\\n' E \1\n", line)
        assert match, line
        nonce, command = match.groups()
        pid = 79 if recovered.exists() else 77
        if command.startswith(b"chmod 700 "):
            out = b"[1] 99\nREC_PID=99\n"
        elif command == b"sleep 1 && cat " + GUEST.encode() + b"/recorder.log":
            out = b"CANOPY_BBOX_READY\n"
        elif command == b"pidin -p 99 ar":
            out = f"pid Arguments\n99 {GUEST}/bbox {DRIVER}\n".encode()
        elif command == b"pidin -p 99 -F '%a %b %p'":
            out = b"pid tid prio\n99 1 10r\n99 2 20f\n"
        elif command == f"{GUEST}/bbox-ctl arm 77".encode():
            assert not armed
            armed = True
            out = b""
        elif command == b"cat /dev/canopy/status":
            phase = 4 if recovered.exists() else int(armed)
            out = json.dumps({"phase": phase, "ready": phase == 4, "ring_frames": 0},
                             separators=(",", ":")).encode() + b"\n"
        elif command.startswith(b"/proc/boot/slmctl ") and command.endswith(b"&& pidin ar"):
            out = (f"canopy-can {DRIVER} ACTIVE INITIALIZED {pid}\n"
                   f"pid Arguments\n{pid} {DRIVER}\n88 io-sock\n").encode()
        elif command == b"kill -KILL 77":
            assert armed
            with (root / "effect").open("x") as f:
                f.write('{"synthetic":true}')
            out = b""
        elif command == b"/proc/boot/slog2info -b canopy-bbox -f -S -t":
            rows = [(1, 77, 0)]
            if recovered.exists():
                rows.extend([(2, 77, 0), (3, 77, 79), (4, 77, 79)])
            out = b"".join(f"1900010000.001 canopy_bbox.99 phases 1 0 SLOG2_INFO phase={p} dead={d} new={n}\n".encode()
                           for p, d, n in rows)
        elif command == b"od -An -v -tx1 /dev/canopy/incidents/1":
            assert recovered.is_file()
            out = b"".join((b" " + INCIDENT[i:i+16].hex(" ").encode() + b"\n")
                           for i in range(0, len(INCIDENT), 16))
        else:
            raise AssertionError(command)
        sys.stdout.buffer.write(line[:-1] + b"\r\r\nI" + nonce + b"\r\n" +
                                out.replace(b"\n", b"\r\n") + b"E" + nonce + b"\r\n# ")
        sys.stdout.buffer.flush()


class StockAcceptance(unittest.TestCase):
    def test_admission_consumed_and_wrong_binding_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, receipt = root / "approval.json", root / "worker"
            receipt.mkdir(mode=0o700)
            src.write_text('{"valid":true}')
            src.chmod(0o600)
            with self.assertRaisesRegex(RuntimeError, "does not bind"):
                consume_admission(src, receipt, {"valid": False})
            consume_admission(src, receipt, {"valid": True})
            self.assertEqual((receipt / "native-admission-consumed.json").read_bytes(), b'{"valid":true}')
            with self.assertRaises(FileNotFoundError):
                consume_admission(src, receipt, {"valid": True})

    def test_fifo_refuses_wrong_policy_or_pid(self):
        for row in (b"99 2 20r", b"77 2 20f"):
            with self.assertRaises(Rejected):
                fifo(b"pid tid prio\n99 1 10r\n" + row, 99)

    def test_trigger_requires_authority_and_has_no_error_ack(self):
        baseline = Identity(77, 77, 88, DRIVER)

        def refuse(_):
            raise Rejected("authorization missing")

        action = Action("single_trigger", 2, 100, 77)
        frames = StockFrames(baseline, refuse)
        with self.assertRaisesRegex(Rejected, "authorization missing"):
            frames.begin(action)
        self.assertIsNone(frames.pending)
        frames = StockFrames(baseline, lambda _: None)
        with self.assertRaisesRegex(Rejected, "invalid trigger action"):
            frames.begin(Action("single_trigger", 2, 100, 79))
        wire = frames.begin(action)
        nonce = frames.pending[1]
        with self.assertRaisesRegex(Rejected, "do not repeat"):
            frames.feed(wire + b"I" + nonce + b"\nkill error\nE" + nonce + b"\n# ", 50)
        with self.assertRaisesRegex(Rejected, "already pending"):
            frames.begin(action)

    def test_stock_protocol_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_fixture(root)


def run_fixture(root):
    baseline = Identity(77, 77, 88, DRIVER)
    child = subprocess.Popen([sys.executable, "-m", "tests.test_bbox_stock_accept", "shell", str(root)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    rx, tx = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    rx.setsockopt(socket.SOL_SOCKET, SO_TIMESTAMPNS, 1)
    rx.setblocking(False)
    assert socket_drops(rx) == 0
    authorized = []

    def sender():
        prefix = dict(fd=tx.fileno(), count=2000, marker=str(root / "effect"), scenario="complete",
                      completion="SEND_COMPLETE count=2000 nominal_hz=200 interface=vcan1\n")
        return subprocess.Popen([sys.executable, "-c", "\n".join(f"{k} = {v!r}" for k, v in prefix.items()) +
                                 "\n" + FRAME_SENDER],
                                pass_fds=(tx.fileno(),), stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    try:
        for stream in (child.stdin, child.stdout):
            os.set_blocking(stream.fileno(), False)
        read_prompt(child.stdout.fileno(), 3, 4096)
        channel = StockStaging(child.stdout.fileno(), child.stdin.fileno(), allow_exact_echo=True)
        pid = launch_and_arm(channel, GUEST, baseline, root)
        result = run_stream(child, sender, rx, baseline, lambda a: authorized.append(a.pid), root)
        binding = recover(channel, pid, result, root, synthetic=True)
        assert authorized == [77]
        assert (root / "incident.json").read_bytes() == INCIDENT
        assert binding["sha256"] == hashlib.sha256(INCIDENT).hexdigest()
        assert json.loads((root / "verifier.stdout").read_bytes())["missing_seq"] == list(range(100, 111))
        assert result["echoes"] == 1989 and result["stimulus"] == 2000
    finally:
        child.kill()
        child.wait(3)
        for stream in (child.stdin, child.stdout, child.stderr):
            stream.close()
        rx.close()
        tx.close()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "shell":
        inert_shell(Path(sys.argv[2]))
    else:
        unittest.main()
