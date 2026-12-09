"""Privately rehearse stock pins and exact-byte staging over a host-only PTY."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pty
import subprocess
import time
import uuid

from .bbox_staging import StagingChannel, strict_lines
from .bbox_stock_preflight import ELFS, pinned_elf, stock_pins
from .bounded_runner import put


class EchoWitness(StagingChannel):
    """Linux PTY fixture asserts actual echo on every production exchange."""

    def _request(self, wire, marker, seconds, cap=4096):
        reply = super()._request(wire, marker, seconds, cap)
        if strict_lines(reply)[0] != wire[:-1]:
            raise ValueError("Linux PTY did not echo the exact command")
        self.echo_lengths.append(len(wire))
        return reply


def rehearse(receipt, payloads, stage_dir=None, *, echo=False):
    report = {"scope": "HOST_PTY_NOT_QNX", "status": "FAILED", "files": {}}
    start = time.monotonic()
    child = None
    master = slave = None
    destination = stage_dir or Path("/tmp") / ("cb-" + uuid.uuid4().hex[:16])
    destination.mkdir(mode=0o700)
    try:
        master, slave = pty.openpty()
        child = subprocess.Popen(["/bin/sh", "-c", ". /dev/stdin"], stdin=slave, stdout=slave,
                                 stderr=subprocess.DEVNULL, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        os.close(slave)
        slave = None
        os.set_blocking(master, False)
        channel = (EchoWitness(master, master, allow_exact_echo=True) if echo
                   else StagingChannel(master, master))
        if echo:
            channel.echo_lengths = []
        report["exact_echo_fixture"] = echo
        deadline = time.monotonic() + 900
        if not echo:
            channel.disable_echo(deadline=deadline)
        with (receipt / "events.jsonl").open("x") as stream:
            for name, data in payloads:
                path = destination / name

                def log(item):
                    stream.write(json.dumps({"artifact": name, **item}) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())

                before = time.monotonic()
                if echo:
                    channel.echo_lengths.clear()
                result = channel.stage(data, str(path), log, deadline - before)
                if (hashlib.sha256(path.read_bytes()).hexdigest() != result["sha256"]
                        or path.stat().st_mode & 0o177):
                    raise RuntimeError("host file integrity or mode mismatch")
                report["files"][name] = {**result, "seconds": round(time.monotonic() - before, 3)}
                if echo:
                    lengths = channel.echo_lengths
                    if len(lengths) != result["acks"] + 1:
                        raise RuntimeError("missing echo census")
                    report["files"][name]["echoed_wire_lengths"] = {
                        "probe": lengths[0], "init": lengths[1],
                        "body": sorted(set(lengths[2:-1])), "od": lengths[-1]
                    }
        # Normal finish only on an exit-zero and directly joined host shell.
        os.write(master, b"exit 0\n")
        if child.wait(3):
            raise RuntimeError("host shell status")
        report["status"] = "VERIFIED"
    finally:
        try:
            if child and child.poll() is None:
                child.kill()
                child.wait(3)
            if master is not None:
                os.close(master)
            if slave is not None:
                os.close(slave)
            for name, _ in payloads:
                (destination / name).unlink(missing_ok=True)
            destination.rmdir()
            report["shell_joined"] = child is not None
            report["temporary_files_removed"] = True
        finally:
            report["seconds"] = round(time.monotonic() - start, 3)
            put(receipt / "result.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("receipt", "ifs", "disk", "elf_dir"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--echo", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    args.receipt.mkdir(mode=0o700, parents=True)
    put(args.receipt / "preflight.json", stock_pins(args.ifs, args.disk, args.receipt / "qtest"))
    payloads = [(spec[0].removeprefix("canopy-"), pinned_elf(args.elf_dir / spec[0], spec))
                for spec in ELFS]
    rehearse(args.receipt, [("bbox-probe", b"\x00\xff"), *payloads], echo=args.echo)


if __name__ == "__main__":
    main()
