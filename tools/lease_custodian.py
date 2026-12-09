"""Host custody protocol for bounded_runner; no installed/native entry point.

Call only in a dedicated service outside the payload subtree. Cooperating
entrants must use the same protected journal and lock inode.
"""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
import stat
import subprocess
import time

from . import bounded_runner as runner
from .bbox_reap import positively_reaped


class Refused(RuntimeError):
    """Busy, unresolved, or invalid lease state."""


def boot_id():
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def self_scope():
    return next(line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines()
                if line.startswith("0::"))


class Custodian:
    def __init__(self, lock, root):
        self.lock = Path(lock)
        self.root = Path(root)
        self.journal = self.root / "guard.json"

    @contextmanager
    def _held(self):
        root = self.root.lstat()
        if not stat.S_ISDIR(root.st_mode) or root.st_uid != os.getuid() or root.st_mode & 0o077:
            raise Refused("journal directory must be private")
        # Never create, truncate, unlink or replace the shared inode.
        fd = os.open(self.lock, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise Refused("expected a stable regular lock inode")
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise Refused("flock busy") from exc
            identity = [info.st_dev, info.st_ino]
            current = self.lock.lstat()
            if identity != [current.st_dev, current.st_ino]:
                raise Refused("lock inode changed")
            yield {"version": 1, "lock": identity, "state": "idle"}
        finally:
            os.close(fd)

    def _state(self, idle):
        value = runner.read(self.journal)  # Absent or unreadable is NOT idle.
        if value == idle:
            return value
        if (not isinstance(value, dict) or set(value) != set(idle) | {"boot", "attempt", "unit"}
                or value["version"] != idle["version"] or value["lock"] != idle["lock"]
                or value["state"] != "unresolved" or not isinstance(value["attempt"], str)
                or not re.fullmatch(r"[0-9a-f]{32}", value["attempt"])
                or not isinstance(value["unit"], str)
                or not re.fullmatch(r"qnx-run-[0-9a-f]{32}\.service", value["unit"])):
            raise Refused("invalid journal")
        return value

    def _receipt(self, attempt):
        if not re.fullmatch(r"[0-9a-f]{32}", attempt):
            raise Refused("invalid attempt name")
        return self.root.resolve() / attempt

    def _resolve(self, idle, state, census):
        if state["boot"] != boot_id():
            raise Refused("boot changed; independent operator reconciliation required")
        path = self._receipt(state["attempt"])
        request = runner.read(path / "request.json")
        if request["unit"] != state["unit"]:
            raise Refused("receipt does not match journal")
        try:
            ack = runner.read(path / "launch.json")
        except FileNotFoundError:
            return False
        if ack == {"status": "NOT_DISPATCHED"}:
            if any((path / f).exists() for f in ("started.json", "stop-scope.json", "terminal.json")):
                raise Refused("conflicting dispatch evidence")
            verdict = {"status": "not-dispatched", "claim": state}
        elif isinstance(ack, dict) and type(ack.get("returncode")) is int and ack["returncode"] == 0:
            try:
                start, stop, terminal = (runner.read(path / f) for f in
                                         ("started.json", "stop-scope.json", "terminal.json"))
            except FileNotFoundError:
                return False
            scope = self_scope()
            target = start["cgroup"]
            if target == scope or scope.startswith(target + "/"):
                raise Refused("custodian inside payload subtree")
            # A missing cgroup mount must not masquerade as removal.
            (runner.CGROUP / "cgroup.controllers").read_text()
            identities = census(path)
            if identities is None or not positively_reaped(
                    request, start, terminal, stop,
                    {"unit": state["unit"], "terminal": terminal, "subtree_empty": True},
                    identities):
                return False
            verdict = {"status": "reaped", "claim": state, "terminal": terminal,
                       "census_size": len(identities), "cgroup_removed": True}
        else:
            # A nonzero exit or timeout does not establish that the manager
            # never accepted the job. Never dispatch again on this claim.
            return False
        output = path / "custody-verdict.json"
        if output.exists():
            if runner.read(output) != verdict:
                raise Refused("durable verdict disagrees with current evidence")
        else:
            runner.put(output, verdict)
        runner.put(self.journal, idle)
        return True

    def run(self, attempt, seconds, argv, census, *, fixture_caps=False):
        """Launch exactly once; keep the flock while waiting, without polling expiry."""
        receipt = self._receipt(attempt)
        with self._held() as idle:
            if self._state(idle) != idle:
                raise Refused("unresolved attempt; recover the original, do not launch")

            def mark():
                unit = runner.read(receipt / "request.json")["unit"]
                runner.put(self.journal, {**idle, "state": "unresolved", "boot": boot_id(),
                                          "attempt": attempt, "unit": unit})

            try:
                runner.launch(receipt, seconds, argv, fixture_caps=fixture_caps, before_dispatch=mark)
            except (OSError, subprocess.SubprocessError):
                # Uncertain submission must not unlock here. A known
                # pre-exec failure can still be resolved by the same gate.
                if self._state(idle) == idle:
                    raise
            state = self._state(idle)
            while not self._resolve(idle, state, census):
                time.sleep(0.2)

    def recover(self, attempt, census):
        """One reconciliation check under flock; never launches or clears by age."""
        with self._held() as idle:
            state = self._state(idle)
            if state == idle or state["attempt"] != attempt:
                raise Refused("not the unresolved attempt")
            return self._resolve(idle, state, census)
