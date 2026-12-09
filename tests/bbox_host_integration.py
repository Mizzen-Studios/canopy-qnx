"""Opt-in F1 host rehearsal; only fixed local fixtures, no target arguments."""
import argparse
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pty
import select
import shlex
import signal
import subprocess
import sys
import time
import uuid

from bbox_campaign import record, replay
from test_bbox_controller import END
from test_bbox_serial import SHELL
from test_bbox_socket_port import PACED, pair
from bbox_composed_fixture import ComposedPort, FRAME_SENDER, full_payloads, verify, check_binding, digest
from tools.bbox_rehearsal import Adapter, require
from tools.bbox_serial import ReadOnlySerialPort
from tools.bbox_staging import StagingChannel
from tools.bounded_runner import collect, launch, put, read

REPO = Path(__file__).resolve().parents[1]
LOCAL = REPO / ".local"
SCOPE = "F1_HOST_SYNTHETIC_ONLY"
PAYLOADS = {"bbox-probe": b"\x00\xff", "bbox": bytes(range(256)) * 2,
            "bbox-ctl": bytes(reversed(range(256)))}
RUNTIME = {"observe": 55, "timeout": 12, "loss": 55}
COMPOSED = {"complete", "ack", "identity", "capture", "attestation"}
RUNTIME.update({name: 1020 for name in COMPOSED})
SUCCESS = {"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"}


class Lease:
    """A persistent reservation serialized by flock; no automatic stale expiry."""

    def __init__(self, root):
        root.mkdir(mode=0o700, exist_ok=True)
        require(root.is_dir() and not root.is_symlink() and root.stat().st_uid == os.getuid()
                and root.stat().st_mode & 0o077 == 0, "test lease directory not private")
        self.owner = root / "owner.json"
        self.guard = root / "guard"

    def __enter__(self):
        self.fd = os.open(self.guard, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BaseException:
            os.close(self.fd)
            raise
        return self

    def __exit__(self, *_):
        os.close(self.fd)

    def reserve(self, receipt, scenario):
        require(not self.owner.exists(), "test lease held; reconcile original attempt")
        put(self.owner, {"receipt": str(receipt), "scenario": scenario, "scope": SCOPE})

    def release(self, receipt):
        require(read(self.owner)["receipt"] == str(receipt), "test lease owner mismatch")
        self.owner.unlink()
        fd = os.open(self.owner.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def birth(pid):
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
    except FileNotFoundError:
        return None


class FixturePTYPort(ReadOnlySerialPort):
    """Allow only this owned PTY in place of the usual two private pipes."""

    def __init__(self, shell, master, sender, rx):
        super().__init__(shell, sender, capture=lambda *, timestamp: rx)
        self.tty = os.fstat(master).st_rdev

    def _read(self, file):
        try:
            return super()._read(file)
        except OSError as exc:
            if exc.errno == errno.EIO and os.isatty(file.fileno()):
                return b""  # Linux PTY hangup.
            raise

    def _pipe(self, file):
        fd = file.fileno()
        if os.isatty(fd):
            require(os.fstat(fd).st_rdev == self.tty, "unexpected fixture tty")
            os.set_blocking(fd, False)
        else:
            super()._pipe(file)


def worker(receipt, scenario):
    claim = read(LOCAL / "bbox-f1-test-lease/owner.json")
    require(claim == {"receipt": str(receipt), "scenario": scenario, "scope": SCOPE},
            "worker must own test reservation")
    start = read(receipt / "started.json")
    require(start["pid"] == os.getpid()
            and "0::" + start["cgroup"] in Path("/proc/self/cgroup").read_text().splitlines(),
            "worker must run inside requested service")
    put(receipt / "controller.json", {"pid": os.getpid(), "birth": birth(os.getpid())})
    stage(receipt, scenario)


def stage(receipt, scenario):
    destination = Path("/tmp") / ("cb-" + uuid.uuid4().hex[:16])
    put(receipt / "scratch.json", {"path": str(destination)})
    shell = None
    sender_spawned = False
    composed = scenario in COMPOSED
    start = time.monotonic()
    deadline = start + (900 if composed else 7)
    master = slave = None
    report = {"scope": SCOPE, "phase": "staging", "status": "FAILED"}
    try:
        payloads = full_payloads(scenario, receipt) if composed else PAYLOADS
        destination.mkdir(mode=0o700)
        master, slave = pty.openpty()
        shell = subprocess.Popen(["/bin/sh", "-c", ". /dev/stdin"], stdin=slave, stdout=slave,
                                 stderr=subprocess.PIPE, bufsize=0,
                                 env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        os.close(slave)
        slave = None
        os.set_blocking(master, False)
        put(receipt / "shell.json", {"pid": shell.pid, "birth": birth(shell.pid)})
        channel = StagingChannel(master, master)
        channel.disable_echo(deadline=deadline)
        files = {}
        for name, data in payloads.items():
            result = channel.stage(data, str(destination / name), lambda _: None,
                                   deadline - time.monotonic())
            require(result["sha256"] == hashlib.sha256(data).hexdigest(),
                    "fixture staging digest mismatch")
            staged = destination / name
            require(staged.stat().st_mode & 0o177 == 0
                    and staged.read_bytes() == data, "fixture staging file/mode mismatch")
            files[name] = result
        require(time.monotonic() < deadline, "fixture staging deadline")
        report["phase"] = "handoff"
        put(receipt / "staged.json", {"scope": SCOPE, "files": files,
                                               "elapsed_s": time.monotonic() - start})
        # Same live PTY: replace only the host shell with the fixed stock-shaped
        # test responder (never the staged files); no competing reader/writer.
        # Staging has already drained the final marker and its quiet tail.
        if scenario in ("timeout", "loss"):
            force_reap_fixture(receipt)
        del channel
        # The test responder code is passed via a file to keep the wire one
        # physical line and within the same size bound as staging.
        script = receipt / "observer-fixture.py"
        with script.open("x") as f:
            f.write(SHELL if not composed else
                    f"from pathlib import Path\nmarker = Path({str(receipt / 'model-effect.json')!r})\n"
                    f"scenario = {scenario!r}\n" + SHELL.replace(
                        "    reply =", """    recovered = marker.with_name('model-recovered').is_file()
    if b'/dev/canopy/status' in query and not recovered:
        body = b'{"phase":3,"ready":false,"ring_frames":2048}'
    if b'pidin' in query and recovered:
        pid = b'77' if scenario == 'identity' else b'79'
        body = body.replace(b'77', pid)
    reply ="""))
        wire = ("exec " + shlex.join([sys.executable, "-u", str(script)]) + "\n").encode()
        require(wire.count(b"\n") == 1 and len(wire) <= 512
                and os.write(master, wire) == len(wire), "fixture handoff write")
        shell.stdin = os.fdopen(os.dup(master), "wb", buffering=0)
        shell.stdout = os.fdopen(os.dup(master), "rb", buffering=0)
        report["phase"] = "observation"
        rx, tx = pair()
        with rx, tx:
            def sender():
                nonlocal sender_spawned
                child = subprocess.Popen(
                    [sys.executable, "-u", "-c",
                     f"fd={tx.fileno()}\ncount=2000\ncompletion={END!r}\n" +
                     ((f"marker = {str(receipt / 'model-effect.json')!r}\nscenario={scenario!r}\n"
                       + FRAME_SENDER) if composed else PACED)],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
                    pass_fds=(tx.fileno(),))
                sender_spawned = True
                try:
                    put(receipt / "sender.json", {"pid": child.pid, "birth": birth(child.pid)})
                except BaseException:
                    child.kill()
                    child.wait(timeout=1)
                    raise
                return child

            port = FixturePTYPort(shell, master, sender, rx)
            if composed:
                port = ComposedPort(port, receipt, scenario)
            observed = Adapter(port).run()
            if not composed:
                (receipt / "serial-stderr-private.log").write_bytes(observed.raw["serial_err"])
                (receipt / "serial-raw-private.log").write_bytes(port.frames.raw)
            result = observed.manifest()
        put(receipt / "observer.json", result)
        if composed:
            report["phase"] = "verify"
            report["binding"] = verify(receipt, scenario, observed, port)
            report["status"] = "VERIFIED_HOST_ONLY" if scenario == "complete" else "REJECTED_HOST_ONLY"
            return
        require(result["result"] is None and result["error"] ==
                "trigger delivery ambiguous; do not repeat"
                and not port.trigger_attempted
                and all(result["cleanup"].values())
                and [item["kind"] for item in result["actions"]] ==
                ["baseline_identity", "recheck_identity", "single_trigger"],
                "read-only observer did not reach expected veto")
        # Existing simulated trigger/status/recovery only: no wire encoding.
        report["phase"] = "campaign"
        campaign_deadline = time.monotonic() + 3
        campaign = replay(record())
        require(time.monotonic() < campaign_deadline, "fixture campaign deadline")
        require(campaign["cases"]["pass"]["result"]["stimulus"] == 2000,
                "deterministic fixture did not complete")
        report["campaign_cases"] = len(campaign["cases"])
        report["status"] = "VERIFIED_HOST_ONLY"
    except Exception as exc:
        if scenario != "attestation" or str(exc) != "inert fixture pin mismatch" or shell is not None:
            raise
        report.update(status="REJECTED_HOST_ONLY", error=str(exc),
                      binding={"attestation": digest((receipt / "attestation.json").read_bytes())})
    finally:
        try:
            if shell and shell.poll() is None:
                shell.kill()
                shell.wait(timeout=1)
            if shell:
                for stream in (shell.stdin, shell.stdout, shell.stderr):
                    if stream is not None:
                        stream.close()
            for fd in (master, slave):
                if fd is not None:
                    os.close(fd)
        finally:
            if composed:
                report["no_spawn"] = [name for name, absent in
                                      (("shell", shell is None), ("sender", not sender_spawned))
                                      if absent]
            report["elapsed_s"] = time.monotonic() - start
            require(report["elapsed_s"] < RUNTIME[scenario], "whole-lane deadline")
            put(receipt / "lane.json", report)


def force_reap_fixture(receipt):
    # A separate session defeats process-group-only cleanup. The service
    # cgroup still owns both disposable descendants.
    code = """import os, signal, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
p = os.fork()
if p:
    print(p, flush=True)
time.sleep(90)
"""
    child = subprocess.Popen([sys.executable, "-u", "-c", code],
                             stdout=subprocess.PIPE, start_new_session=True)
    require(select.select([child.stdout], [], [], 1)[0], "fixture descendant startup")
    pid = int(child.stdout.readline())
    pids = [child.pid, pid]
    identities = {str(p): birth(p) for p in pids}
    require(all(identities.values()), "fixture PID identity absent")
    put(receipt / "descendants.json", identities)
    # RuntimeMaxSec or externally killed controller; no friendly finally.
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    time.sleep(90)
    raise RuntimeError("service failed to enforce deadline")


def reconcile(receipt):
    with Lease(LOCAL / "bbox-f1-test-lease") as lease:
        if not lease.owner.exists() or read(lease.owner)["receipt"] != str(receipt):
            if not (receipt / "verdict.json").is_file():
                return None
            verdict = read(receipt / "verdict.json")
            if verdict.get("binding_verified") and verdict.get("scenario") in COMPOSED:
                if not check_binding(receipt, verdict["scenario"], verdict["binding"]):
                    return {**verdict, "status": "INVALID_EVIDENCE", "binding_verified": False}
            return verdict
        claim = read(lease.owner)
        if ((receipt / "launch.json").is_file()
                and read(receipt / "launch.json") == {"status": "NOT_DISPATCHED"}):
            verdict = {"scope": SCOPE, "status": "NOT_DISPATCHED", "scenario": claim["scenario"],
                       "request": read(receipt / "request.json")}
            put(receipt / "verdict.json", verdict)
            lease.release(receipt)
            return verdict
        result = collect(receipt) if (receipt / "request.json").is_file() else None
        if result is None or result["subtree_empty"] is not True:
            return None
        start = read(receipt / "started.json")
        stop = receipt / "stop-scope.json"
        if not stop.is_file() or read(stop) != {"cgroup": start["cgroup"], "verifier_only": True}:
            return None
        # An unpopulated cgroup does not itself prove that zombie task
        # identities were reaped. Corroborate the complete fixture census.
        scenario = claim["scenario"]
        lane = read(receipt / "lane.json") if (receipt / "lane.json").is_file() else {}
        expected = (("controller",) if scenario == "attestation" else
                    ("controller", "shell") if scenario in ("timeout", "loss") else
                    ("controller", "shell", "sender"))
        if scenario in COMPOSED and lane.get("status") == "FAILED":
            expected = tuple(name for name in expected if name not in lane.get("no_spawn", []))
        identities = {}
        for name in expected:
            path = receipt / (name + ".json")
            if not path.is_file():
                return None
            item = read(path)
            identities[str(item["pid"])] = item["birth"]
        if scenario in ("timeout", "loss"):
            path = receipt / "descendants.json"
            if not path.is_file():
                return None
            descendants = read(path)
            if len(descendants) != 2 or set(identities) & set(descendants):
                return None
            identities.update(descendants)
        if (str(start["pid"]) not in identities or
                len(identities) != len(expected) + (2 if scenario in ("timeout", "loss") else 0)):
            return None
        if (Path("/sys/fs/cgroup") / start["cgroup"].lstrip("/")).exists():
            return None
        if any(type(seen) is not int or seen <= 0 or birth(pid) == seen
               for pid, seen in identities.items()):
            return None
        if (receipt / "scratch.json").is_file():
            scratch = Path(read(receipt / "scratch.json")["path"])
            require(scratch.parent == Path("/tmp") and len(scratch.name) == 19
                    and scratch.name[:3] == "cb-"
                    and all(c in "0123456789abcdef" for c in scratch.name[3:]),
                    "invalid scratch identity")
            if scratch.exists():
                require(not scratch.is_symlink() and scratch.stat().st_uid == os.getuid()
                        and scratch.stat().st_mode & 0o077 == 0, "invalid fixture scratch")
                for name in PAYLOADS:
                    (scratch / name).unlink(missing_ok=True)
                scratch.rmdir()
        binding = lane.get("binding", {})
        if scenario in COMPOSED and lane.get("status") in ("REJECTED_HOST_ONLY", "VERIFIED_HOST_ONLY"):
            binding = {**binding, "lane": digest((receipt / "lane.json").read_bytes()),
                       "request": digest((receipt / "request.json").read_bytes())}
        valid_binding = scenario not in COMPOSED or check_binding(receipt, scenario, binding)
        passed = (valid_binding and result["terminal"] == SUCCESS and lane.get("scope") == SCOPE
                  and lane.get("status") == ("REJECTED_HOST_ONLY" if scenario in COMPOSED - {"complete"}
                                             else "VERIFIED_HOST_ONLY"))
        if (receipt / "verdict.json").is_file():
            prior = read(receipt / "verdict.json")
        else:
            prior = None
        verdict = {"scope": SCOPE, "status": lane["status"] if passed else "FAILED_REAPED",
                   "supervisor": result, "positive_stop_scope": True, "tracked_pids_reaped": True,
                   "cgroup_removed": True, "binding_verified": valid_binding, "scenario": scenario,
                   "request": read(receipt / "request.json"), "binding": binding}
        if prior is not None:
            require(prior == verdict, "reconciliation differs from durable verdict")
        else:
            put(receipt / "verdict.json", verdict)
        lease.release(receipt)
        return verdict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("launch", "collect", "_worker"))
    parser.add_argument("--wait", type=int, choices=range(0, 1051), metavar="0..1050", default=75)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("scenario", nargs="?", choices=RUNTIME)
    args = parser.parse_args()
    os.umask(0o077)
    receipt = args.receipt.resolve()
    require(receipt.parent == LOCAL.resolve(), "use a fresh direct child of repository .local")
    if args.action == "_worker":
        worker(receipt, args.scenario)
    elif args.action == "launch":
        require(args.scenario in RUNTIME and not receipt.exists(), "fresh attempt and scenario required")
        with Lease(LOCAL / "bbox-f1-test-lease") as lease:
            require(not lease.owner.exists(), "test lease held; reconcile original attempt")
            unit = launch(receipt, RUNTIME[args.scenario],
                          [sys.executable, str(Path(__file__).resolve()), "_worker",
                           str(receipt), args.scenario], env={"PYTHONPATH": str(REPO)}, cwd=REPO,
                          fixture_caps=True, before_dispatch=lambda: lease.reserve(receipt, args.scenario))
        print(json.dumps({"unit": unit, "scope": SCOPE, "status": "SUBMITTED"}))
    else:
        deadline = time.monotonic() + args.wait
        while True:
            verdict = reconcile(receipt)
            if verdict is not None:
                print(json.dumps(verdict))
                return 0 if verdict["status"] == "VERIFIED_HOST_ONLY" else 1
            if time.monotonic() >= deadline:
                print("Cleanup unconfirmed; test lease not released", file=sys.stderr)
                return 2
            time.sleep(.2)


if __name__ == "__main__":
    sys.exit(main())
