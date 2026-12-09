"""F1 POSIX pipe transport. No CLI, guest verbs, CAN binding or target launcher.

Factories must return owned, direct children with dedicated unbuffered pipes.
Capture additionally supplies a one-shot readiness pipe from its launcher;
process existence is not evidence that the capture socket is bound.
"""
import os
import select
import signal
import stat
import subprocess
import time

from tools.bbox_rehearsal import CAPS, require

READ = 4096
REAP_SECONDS = 0.25


class PipePort:
    """Transfer ownership of child processes and their pipe file objects.

    capture() returns (Popen, readiness_file); sender() returns Popen.
    serial is an already started Popen with stdin/stdout/stderr pipes.
    encode(Action) produces one newline-terminated request on the pipe.
    All children must be direct and must not leave pipe-inheriting descendants.
    """

    def __init__(self, serial, capture, sender, encode):
        self.children = {"serial": serial}
        self.launch_capture = capture
        self.launch_sender = sender
        self.encode = encode
        self.epoch = None
        self.readers = {}
        self.ready = False
        self.exits = set()
        self.stopping = False
        self.trigger_attempted = False
        self.leftover = []

    def now_ns(self):
        return time.monotonic_ns() - self.epoch

    @staticmethod
    def _pipe(file):
        require(stat.S_ISFIFO(os.fstat(file.fileno()).st_mode), "expected dedicated pipe")
        os.set_blocking(file.fileno(), False)

    def _watch(self, name, file):
        self._pipe(file)
        self.readers[name] = file

    def _watch_child(self, name, child):
        self.children[name] = child
        self._watch(name, child.stdout)
        self._watch(name + "_err", child.stderr)

    def _start_serial(self):
        self.epoch = time.monotonic_ns()
        serial = self.children["serial"]
        self._pipe(serial.stdin)
        self._watch_child("serial", serial)

    def _start(self):
        self._start_serial()
        capture, ready = self.launch_capture()
        # Track ownership even if pipe registration fails.
        self.children["capture"] = capture
        self.ready_file = ready
        self._watch_child("capture", capture)
        self._watch("ready", ready)

    @staticmethod
    def _read(file):
        return os.read(file.fileno(), READ)

    def _drain(self, batch):
        # A finite read per ready FD per round avoids starving stderr. The
        # adapter rejects on overflow; do not indefinitely drain a noisy child.
        seen = {}
        while self.readers:
            files, _, _ = select.select(list(self.readers.values()), [], [], 0)
            if not files:
                return
            for name, file in list(self.readers.items()):
                if file not in files:
                    continue
                try:
                    data = self._read(file)
                except BlockingIOError:
                    continue
                if not data:
                    del self.readers[name]
                    if name == "ready" and not self.ready:
                        batch.append(("transport_fault", "missing capture readiness"))
                    continue
                if name == "ready":
                    if self.ready or data != b"R":
                        batch.append(("transport_fault", "invalid capture readiness"))
                    else:
                        self.ready = True
                        batch.append(("capture_ready", self.children["capture"].pid))
                    continue
                batch.append((name, data))
                seen[name] = seen.get(name, 0) + len(data)
                if seen[name] > CAPS[name]:
                    return

    def _lifecycle(self, batch):
        for name, child in self.children.items():
            if name in self.exits:
                continue
            rc = child.poll()
            pipes_open = name in self.readers or name + "_err" in self.readers
            if name == "serial":
                if rc is not None or name not in self.readers:
                    batch.append(("transport_fault", "serial closed"))
            elif name == "capture" and not self.stopping and (
                    rc is not None or name not in self.readers or name + "_err" not in self.readers):
                batch.append(("transport_fault", "capture closed before stop"))
            elif rc is not None and not pipes_open:
                self.exits.add(name)
                batch.append((name + "_exit", rc))

    def _wait(self, deadline_ns):
        select.select(list(self.readers.values()), [], [],
                      max(0, (deadline_ns - self.now_ns()) / 1e9))

    def poll(self, deadline_ns):
        if self.epoch is None:
            self._start()
        batch = []
        try:
            # Poll lifecycle before waiting so EOF followed by an exit does
            # not need another I/O event to become visible.
            self._drain(batch)
            self._lifecycle(batch)
            if not batch:
                self._wait(deadline_ns)
                self._drain(batch)
                self._lifecycle(batch)
        except Exception as exc:
            batch.append(("transport_fault", f"pipe poll failed: {exc}"))
        return self.now_ns(), batch

    def start_sender(self):
        self._watch_child("sender", self.launch_sender())

    def _trigger_healthy(self):
        names = ("serial", "capture", "sender")
        return self.ready and not self.stopping and all(
            n in self.readers and n + "_err" in self.readers
            and self.children[n].poll() is None for n in names)

    def _trigger_boundary(self):
        require(not self.trigger_attempted, "trigger already attempted")
        self.trigger_attempted = True
        # Conservative veto: if anything appeared since the adapter's
        # drain, preserve it and reject rather than parsing/retrying.
        self._drain(self.leftover)
        self._lifecycle(self.leftover)
        require(not self.leftover and self._trigger_healthy(),
                "activity or dead process at trigger boundary")

    def request(self, action):
        wire = self.encode(action)
        require(isinstance(wire, bytes) and 1 < len(wire) <= 512
                and wire.endswith(b"\n") and wire.count(b"\n") == 1,
                "invalid request frame")
        if action.kind == "single_trigger":
            self._trigger_boundary()
        require(self.now_ns() < action.deadline_ns, "pipe write deadline")
        # Nonblocking pipe and <= POSIX minimum PIPE_BUF. No retries (even
        # for EAGAIN); receipt records intent, not confirmed guest delivery.
        require(os.write(self.children["serial"].stdin.fileno(), wire) == len(wire),
                "short pipe write")

    def stop_capture(self):
        child = self.children["capture"]
        require(not self.stopping and child.poll() is None, "capture not alive at stop")
        self.stopping = True
        child.send_signal(signal.SIGINT)

    def reap(self, name):
        child = self.children.get(name)
        if child is None:
            return True
        try:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=REAP_SECONDS)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=REAP_SECONDS)
            # Preserve bounded tail bytes including diagnostics emitted on
            # signal. Never promote failure cleanup to clean capture stop.
            self._drain(self.leftover)
            watched = [n for n in self.readers if n in (name, name + "_err")
                       or (name == "capture" and n == "ready")]
            return child.poll() is not None and not watched
        finally:
            files = [child.stdin, child.stdout, child.stderr]
            if name == "capture":
                files.append(self.ready_file)
                self.readers.pop("ready", None)
            self.readers.pop(name, None)
            self.readers.pop(name + "_err", None)
            for file in files:
                if file is not None:
                    file.close()

    def take_tail(self):
        batch, self.leftover = self.leftover, []
        return batch
