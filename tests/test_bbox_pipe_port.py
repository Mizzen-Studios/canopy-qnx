"""Real POSIX pipes and child teardown; every byte and command is synthetic."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_bbox_controller import row, END
from tools.bbox_controller import Action, NS, Rejected
from tools.bbox_pipe_port import PipePort
from tools.bbox_rehearsal import Adapter

SERIAL = """
import pathlib, sys, time
for line in sys.stdin.buffer:
    kind, token = line.decode().split()
    with open('requests', 'ab') as log:
        log.write(line)
    if mode == 'lost_ack' and kind == 'single_trigger':
        continue
    if kind == 'status':
        reply = 'STATUS 4 1'
    elif kind == 'single_trigger':
        reply = 'ACK 0'
    else:
        pid = 22 if kind == 'confirm_replacement' else 21
        reply = f'IDENT {pid} {pid} 30 /proc/boot/dev-can-linux'
    print(f'F1 {token} ', end='', flush=True)
    time.sleep(.003)
    print(reply, flush=True)
    if kind == 'confirm_replacement':
        pathlib.Path('finish').touch()
"""

CAPTURE = """
import os, pathlib, signal, sys, time
def stop(*args):
    if mode == 'stop_diagnostic':
        print('DROPCOUNT: 1', file=sys.stderr, flush=True)
    sys.exit(0)
signal.signal(signal.SIGINT, stop)
if mode == 'stubborn':
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
if mode == 'stubborn' or mode == 'no_ready':
    os.close(ready_fd)
    while True:
        time.sleep(.01)
os.write(ready_fd, b'R')
os.close(ready_fd)
while not pathlib.Path('sending').exists():
    time.sleep(.002)
with open('warmup', 'rb') as source:
    data = source.read()
    os.write(1, data[:7])
    time.sleep(.003)
    os.write(1, data[7:])
while not pathlib.Path('finish').exists():
    time.sleep(.002)
with open('remaining', 'rb') as source:
    sys.stdout.buffer.write(source.read())
    sys.stdout.buffer.flush()
pathlib.Path('captured').touch()
while True:
    time.sleep(.01)
"""

SENDER = """
import pathlib, sys, time
pathlib.Path('sending').touch()
while not pathlib.Path('captured').exists():
    time.sleep(.002)
sys.stdout.write(completion)
"""


class TestPipePort(unittest.TestCase):
    def run_fixture(self, mode):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            all_rows = [
                (row(i) + '\n' + (row(i, 124) + '\n' if i < 20 or i >= 31 else '')).encode()
                for i in range(2000)
            ]
            root.joinpath("warmup").write_bytes(b"".join(all_rows[:20]))
            root.joinpath("remaining").write_bytes(b"".join(all_rows[20:]))
            children = []
            ready_files = []

            def child(code, *, pass_fds=()):
                p = subprocess.Popen([sys.executable, "-u", "-c", f"mode = {mode!r}\n" + code],
                                     cwd=tmp, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, bufsize=0, pass_fds=pass_fds)
                children.append(p)
                return p

            def capture():
                rd, wr = os.pipe()
                ready = os.fdopen(rd, "rb", buffering=0)
                ready_files.append(ready)
                try:
                    return child(f"ready_fd = {wr}\n" + CAPTURE, pass_fds=(wr,)), ready
                finally:
                    os.close(wr)

            port = PipePort(child(SERIAL), capture, lambda: child(f"completion = {END!r}\n" + SENDER),
                            lambda a: f"{a.kind} {a.token}\n".encode())
            receipt = Adapter(port).run()
            requests = root.joinpath("requests")
            self.assertTrue(all(receipt.cleanup.values()), receipt.manifest())
            self.assertTrue(all(p.poll() is not None and p.stdout.closed and p.stderr.closed
                                and p.stdin.closed for p in children))
            self.assertTrue(all(f.closed for f in ready_files))
            if mode == "stubborn":
                self.assertEqual(children[1].returncode, -9)
            if mode in ("pass", "stop_diagnostic"):
                self.assertEqual(receipt.raw["capture"], b"".join(all_rows))
            return receipt, requests.read_bytes().splitlines() if requests.exists() else []

    def test_complete(self):
        receipt, commands = self.run_fixture("pass")
        self.assertIsNone(receipt.error, receipt.manifest())
        self.assertEqual(receipt.result["stimulus"], 2000)
        self.assertEqual(receipt.result["echoes"], 1989)
        self.assertEqual(commands.count(b"single_trigger 2"), 1)

    def test_stop_diagnostic(self):
        receipt, commands = self.run_fixture("stop_diagnostic")
        self.assertIn("capture_err diagnostic", receipt.error)
        self.assertEqual(receipt.raw["capture_err"], b"DROPCOUNT: 1\n")
        self.assertIsNone(receipt.result)
        self.assertEqual(commands.count(b"single_trigger 2"), 1)

    def test_lost_ack_never_repeated(self):
        receipt, commands = self.run_fixture("lost_ack")
        self.assertIn("acknowledgment timeout", receipt.error)
        self.assertEqual(commands.count(b"single_trigger 2"), 1)

    def test_missing_readiness_and_reap_escalation(self):
        for mode in ("no_ready", "stubborn"):
            with self.subTest(mode=mode):
                receipt, commands = self.run_fixture(mode)
                self.assertIn("missing capture readiness", receipt.error)
                self.assertEqual(commands, [])

    def test_backpressured_serial_write_does_not_wait(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, bufsize=0)
        port = PipePort(child, None, None, lambda _: b"synthetic\n")
        try:
            port._pipe(child.stdin)
            while True:
                try:
                    os.write(child.stdin.fileno(), b"x" * 512)
                except BlockingIOError:
                    break
            port.now_ns = lambda: 0
            with self.assertRaises(BlockingIOError):
                port.request(Action("baseline_identity", 0, NS))
        finally:
            self.assertTrue(port.reap("serial"))
            self.assertIsNotNone(child.returncode)

    def test_trigger_boundary_veto_saves_bytes(self):
        # Mock only drain timing; a fresh capture row is equivalent to a
        # race after Adapter.poll() and before the one permitted write.
        port = PipePort(None, None, None, lambda _: b"synthetic\n")
        port._drain = lambda batch: batch.append(("capture", b"new row\n"))
        port._lifecycle = lambda batch: None
        action = Action("single_trigger", 2, NS, 21)
        with self.assertRaisesRegex(Rejected, "activity"):
            port.request(action)
        self.assertEqual(port.take_tail(), [("capture", b"new row\n")])
        with self.assertRaisesRegex(Rejected, "already attempted"):
            port.request(action)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--receipts":
        dest = Path(sys.argv[2])
        dest.mkdir(mode=0o700)
        test = TestPipePort()
        for case in ("pass", "stop_diagnostic", "lost_ack", "no_ready", "stubborn"):
            receipt, commands = test.run_fixture(case)
            path = dest / case
            path.mkdir()
            for stream, raw in receipt.raw.items():
                (path / f"{stream}.raw").write_bytes(raw)
            command_log = b"".join(c + b"\n" for c in commands)
            (path / "commands.raw").write_bytes(command_log)
            manifest = receipt.manifest()
            manifest["scope"] = "HOST_SYNTHETIC POSIX child pipes"
            manifest["commands"] = {"bytes": len(command_log),
                                    "sha256": hashlib.sha256(command_log).hexdigest()}
            (path / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    else:
        unittest.main()
