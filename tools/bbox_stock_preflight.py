"""Read-only stock pin checks; no launch, device access or lease."""
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess

from .bbox_stock_plan import DISK_SHA256, IFS_SHA256, launch_argv

ELFS = (
    ("canopy-bbox", 24384, "114d6679b1927e54e474bd12cb547c406f8d96a1866a208f3cd64b60e3840a68"),
    ("canopy-bbox-ctl", 9544, "3cf1f9abb27fa313996c04eeb247528f285cc3a788e5e2ce9131ad39c11d4fe4"),
)


def open_regular(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("not a regular pinned input")
        return os.dup(stream.fileno())


def pinned_elf(path, spec):
    name, size, digest = spec
    with os.fdopen(open_regular(path), "rb") as stream:
        data = stream.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("ELF pin mismatch")
    # Inspect the exact verified bytes, not a second path lookup or a load.
    with os.fdopen(os.memfd_create("canopy-abi"), "w+b") as mem:
        mem.write(data)
        mem.flush()
        fd = mem.fileno()
        output = subprocess.run(
            ["/usr/bin/readelf", "-W", "-h", "-l", "-d", f"/proc/self/fd/{fd}"],
            pass_fds=(fd,), capture_output=True, text=True, timeout=5, check=True,
            env={"LC_ALL": "C"}).stdout
    needed = {"libc.so.6", "libgcc_s.so.1"}
    if name == "canopy-bbox":
        needed.add("libslog2.so.1")
    if (not re.search(r"^\s*Class:\s+ELF64$", output, re.M)
            or not re.search(r"^\s*Type:\s+DYN \(Position-Independent Executable file\)$", output, re.M)
            or not re.search(r"^\s*Machine:\s+Advanced Micro Devices X86-64$", output, re.M)
            or re.findall(r"Requesting program interpreter: ([^\]]+)\]", output)
            != ["/usr/lib/ldqnx-64.so.2"]
            or sorted(re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", output)) != sorted(needed)):
        raise ValueError("ELF ABI mismatch")
    return data


def stock_pins(ifs, disk, qtest):
    qtest = Path(qtest)
    launch_argv(str(ifs), str(disk), str(qtest))  # Validate but do not invoke.
    owner = qtest.parent.stat()
    if not stat.S_ISDIR(owner.st_mode) or owner.st_uid != os.getuid() or owner.st_mode & 0o077:
        raise ValueError("qtest parent not private")
    if os.path.lexists(qtest):
        raise ValueError("qtest path is not fresh")
    for path, pin in ((ifs, IFS_SHA256), (disk, DISK_SHA256)):
        with os.fdopen(open_regular(path), "rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != pin:
                raise ValueError("stock image pin mismatch")
    return {"ifs_sha256": IFS_SHA256, "disk_sha256": DISK_SHA256, "launch_plan_only": True}
