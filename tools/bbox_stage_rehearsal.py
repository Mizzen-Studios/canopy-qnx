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

from .bbox_staging import StagingChannel
from .bbox_stock_preflight import ELFS, pinned_elf, stock_pins
from .bounded_runner import put


def rehearse(receipt, payloads, stage_dir=None):
    report = {"scope": "HOST_PTY_NOT_QNX", "status": "FAILED", "files": {}}
    start = time.monotonic()
    child = None
    master = slave = None
    destination = stage_dir or Path("/tmp") / ("cb-" + uuid.uuid4().hex[:16])
    destination.mkdir(mode=0o700)
    try:
        master, slave = pty.openpty()
        child = subprocess.Popen(["/bin/sh"], stdin=slave, stdout=slave,
                                 stderr=subprocess.DEVNULL, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        os.close(slave)
        slave = None
        os.set_blocking(master, False)
        channel = StagingChannel(master, master)
        deadline = time.monotonic() + 900
        channel.disable_echo()
        with (receipt / "events.jsonl").open("x") as stream:
            for name, data in payloads:
                path = destination / name

                def log(item):
                    stream.write(json.dumps({"artifact": name, **item}) + "\n")
                    stream.flush()
                    os.fsync(stream.fileno())

                before = time.monotonic()
                result = channel.stage(data, str(path), log, deadline - before)
                if (hashlib.sha256(path.read_bytes()).hexdigest() != result["sha256"]
                        or path.stat().st_mode & 0o177):
                    raise RuntimeError("host file integrity or mode mismatch")
                report["files"][name] = {**result, "seconds": round(time.monotonic() - before, 3)}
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
    args = parser.parse_args()
    os.umask(0o077)
    args.receipt.mkdir(mode=0o700, parents=True)
    put(args.receipt / "preflight.json", stock_pins(args.ifs, args.disk, args.receipt / "qtest"))
    payloads = [(spec[0].removeprefix("canopy-"), pinned_elf(args.elf_dir / spec[0], spec))
                for spec in ELFS]
    rehearse(args.receipt, [("bbox-probe", b"\x00\xff"), *payloads])


if __name__ == "__main__":
    main()
