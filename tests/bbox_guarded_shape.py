"""Opt-in real capped-scope/guard rehearsal; never invokes stock adapters."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid

from tests.bbox_composed_fixture import full_payloads
from tools import bbox_stock_runner as runner

REPO = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


class InertCapture:
    def getsockopt(self, level, option, size):
        return bytes(size)


def shell():
    """Dedicated fake serial: exact echo, POSIX staging and stock-shaped identity."""
    print("HOST INERT SERIAL\n# ", end="", flush=True)
    for line in sys.stdin.buffer:
        sys.stdout.buffer.write(line)
        nonce = re.match(rb"echo I([a-f0-9]{32});", line)
        if nonce:
            n = nonce[1]
            sys.stdout.buffer.write(b"I" + n + b"\ncanopy-can /proc/boot/dev-can-linux ACTIVE INITIALIZED 77\n"
                                    b"pid Arguments\n77 /proc/boot/dev-can-linux\n88 io-sock\nE" + n + b"\n")
        else:
            reply = subprocess.run(["/bin/sh", "-c", line], check=True, capture_output=True)
            sys.stdout.buffer.write(reply.stdout)
        sys.stdout.buffer.write(b"# ")
        sys.stdout.buffer.flush()


def guard(root):
    return [PYTHON, str(REPO / "tools/qnx_host_guard.py"),
            "--fixture-lock", str(root / "fixture.lock"),
            "--fixture-state", str(root / "journal")]


def worker(root, unit, guest_dir, scenario):
    receipt = root / "attempt/worker"

    def prepare():
        return [PYTHON, "-m", __spec__.name, "shell"], list(full_payloads("complete").items())

    def inspect(child, payloads):
        read = child.stdout.fileno()
        runner.read_prompt(read, 4, 4096)
        channel = runner.StockStaging(read, child.stdin.fileno(), allow_exact_echo=True)
        first = runner.observe(channel)
        if scenario == "deadline":
            import time
            time.sleep(20)
        staged = runner.stage(channel, payloads, str(guest_dir), receipt)
        assert runner.observe(channel) == first
        for name, data in payloads:
            path = guest_dir / name
            assert path.read_bytes() == data and path.stat().st_mode & 0o177 == 0
            assert staged[name]["bytes"] == len(data)

    runner.transaction(guard(root), unit, receipt, prepare=prepare, idle=lambda: None,
                       capture=lambda: nullcontext(InertCapture()), inspect=inspect)


def rehearse(root, guest, scenario):
    state = root / "journal"
    state.mkdir(mode=0o700)
    (root / "fixture.lock").touch(mode=0o600, exist_ok=False)
    subprocess.run([*guard(root), "bootstrap-fixture"], check=True)
    rc = runner.outer(guard(root), state, root / "attempt",
                      lambda unit: [PYTHON, "-m", __spec__.name, "worker", str(root), unit, str(guest),
                                    scenario],
                      seconds=90 if scenario == "complete" else 3)
    assert rc == (0 if scenario == "complete" else 124), (rc, (root / "attempt/guard.log").read_text())
    terminal = json.loads((root / "attempt/terminal.json").read_bytes())
    assert terminal["verified_scope_removed"] and terminal["guard"]["verdict"] == "reaped"
    subprocess.run([*guard(root), "check-idle"], check=True)
    print(json.dumps({"scenario": scenario, "guard_status": rc, "scope_removed": True,
                      "exact_readback_bytes": [2, 24384, 9544] if rc == 0 else [],
                      "mode": "HOST_INERT_ONLY"}))


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["shell"]:
        shell()
    elif len(sys.argv) == 6 and sys.argv[1] == "worker":
        worker(Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]), sys.argv[5])
    elif sys.argv[1:] in ([], ["deadline"]):
        guest = Path("/tmp/cb-" + uuid.uuid4().hex[:16])
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="canopy-guarded-") as tmp:
            try:
                rehearse(Path(tmp), guest, sys.argv[1] if len(sys.argv) > 1 else "complete")
            finally:
                if guest.is_dir():
                    for p in guest.iterdir():
                        p.unlink()
                    guest.rmdir()
    else:
        sys.exit(2)
