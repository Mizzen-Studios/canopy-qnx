"""Inert fixture transport and receipt checks for the detached F1 rehearsal."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from tools.bbox_rehearsal import STREAMS, require
from tools.bounded_runner import put, read

PINS = {
    "bbox-probe": (2, hashlib.sha256(b"\x00\xff").hexdigest()),
    "bbox": (24384, "862b1e66c375f32663b3d228fea8dbd94515049776d64ab5ab4b4181ecca66c3"),
    "bbox-ctl": (9544, "23e325ef92e6a15aab126c0545bcc1dc0e7b42ba191be2bcac64838f06ac0038"),
}


def digest(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def full_payloads(scenario, receipt=None):
    data = {"bbox-probe": b"\x00\xff", **{
        name: bytes((i * k + 23) % 256 for i in range(PINS[name][0]))
        for name, k in (("bbox", 17), ("bbox-ctl", 31))
    }}
    if scenario == "attestation":
        data["bbox"] = b"!" + data["bbox"][1:]
    observed = {name: digest(payload) for name, payload in data.items()}
    expected = {name: {"bytes": size, "sha256": sha} for name, (size, sha) in PINS.items()}
    if receipt is not None:
        put(receipt / "attestation.json", {"phase": "pre-spawn", "expected": expected,
                                           "observed": observed, "matched": observed == expected})
    require(observed == expected, "inert fixture pin mismatch")
    return data


def blob(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return digest(data)


class ComposedPort:
    """Only the fixture effect uses a side channel; no trigger bytes reach the PTY."""

    def __init__(self, port, receipt, scenario):
        self.port = port
        self.marker = receipt / "model-effect.json"
        self.scenario = scenario
        self.ack = None

    def __getattr__(self, name):
        return getattr(self.port, name)

    def request(self, action):
        if action.kind != "single_trigger":
            return self.port.request(action)
        self.port._trigger_boundary()
        now = self.now_ns()
        require(now < action.deadline_ns and not self.marker.exists(), "model effect window")
        put(self.marker, {"token": action.token, "pid": action.pid, "ns": now})
        require(self.now_ns() < action.deadline_ns, "model effect receipt deadline")
        if self.scenario != "ack":
            self.ack = f"F1 {action.token} ACK 0\n".encode()

    def poll(self, deadline):
        now, batch = self.port.poll(self.now_ns() if self.ack else deadline)
        if self.ack:
            batch.append(("serial", self.ack))
            self.ack = None
        return now, batch


# Unconnected to any CAN interface. Pause at the safety boundary to make
# ready-stream veto deterministic, then apply the fixture effect at seq 100.
FRAME_SENDER = '''
from pathlib import Path
import os, json
import socket, struct, time
bus = socket.socket(fileno=fd)
start = time.monotonic_ns()
effect = False
for i in range(count):
    if i == 20:
        start += 350_000_000
    time.sleep(max(0, (start + i * 5_000_000 - time.monotonic_ns()) / 1e9))
    if i == 100:
        effect = Path(marker).is_file()
        assert effect, "fixture effect absent"
        applied = Path(marker).with_name("model-applied.json")
        data = json.loads(Path(marker).read_bytes())
        tmp = applied.with_suffix(".tmp")
        with tmp.open("x") as stream:
            json.dump({**data, "first_suppressed": i}, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, applied)
    if effect and i == 111:
        with Path(marker).with_name("model-recovered").open("xb") as recovered:
            recovered.write(b"111\\n")
            recovered.flush()
            os.fsync(recovered.fileno())
    if scenario == "capture" and i == 160:
        continue
    for cid in ((0x123,) if effect and 100 <= i < 111 else (0x123, 0x124)):
        bus.send(struct.pack('=IB3x8s', cid, 4, i.to_bytes(8, 'little')))
print(completion, end='', flush=True)
'''


def verify(receipt, scenario, observed, port):
    manifest = observed.manifest()
    binding = {name: blob(receipt / (name + "-private.bin"), data)
               for name, data in observed.raw.items()}
    require(binding == manifest["streams"], "adapter receipt digest mismatch")
    binding["shell"] = blob(receipt / "shell-private.bin", port.frames.raw)
    for name in ("attestation", "staged", "observer", "model-effect", "model-applied"):
        binding[name] = digest((receipt / (name + ".json")).read_bytes())
    effect = read(receipt / "model-effect.json")
    require(read(receipt / "model-applied.json") == {**effect, "first_suppressed": 100},
            "fixture did not apply the bound effect")
    actions = [a for a in observed.actions if a["kind"] == "single_trigger"]
    require(len(actions) == 1 and port.trigger_attempted
            and actions[0]["token"] == effect["token"] and actions[0]["pid"] == effect["pid"]
            and actions[0]["ns"] <= effect["ns"] < actions[0]["deadline_ns"],
            "once-only model effect receipt mismatch")
    require(all(observed.cleanup.values()), "fixture cleanup unconfirmed")
    if scenario != "complete":
        errors = {"ack": "trigger acknowledgment timeout", "identity": "replacement not established",
                  "capture": "missing, reordered or extra stimulus"}
        require(observed.result is None and errors[scenario] in (observed.error or ""),
                f"incorrect rejection: {observed.error}")
        return binding
    require(observed.error is None and observed.result == {
        "scope": "controller gates only", "stimulus": 2000, "echoes": 1989,
        "old_pid": 77, "new_pid": 79}, f"controller did not complete: {observed.error}")
    require(observed.cleanup["capture_final_drops_zero"], "no final socket drop receipt")

    # Construct a declared synthetic reference for independent loss checking.
    # These are fixed model times, not extracted native incident measurements.
    def frame(direction, us, seq):
        return dict(direction=direction, us=us, data=seq.to_bytes(4, "little").hex())

    incident = dict(schema="canopy.incident/3", profile="bbox/1", origin="HOST_SYNTHETIC",
                    incident=1, dead_pid=77, new_pid=79, t_kill=15, t_respawn=21,
                    t_first_frame_after=28, blackout_us=26, last_seq=99, first_seq=111,
                    missing_seq=list(range(100, 111)),
                    frames=[frame("RX", 2, 99), frame("TX", 3, 99),
                            frame("RX", 28, 111), frame("TX", 30, 111)])
    path = receipt / "incident-model.json"
    put(path, incident)
    verifier = Path(__file__).resolve().parents[1] / "tools/incident_pack/verify_bbox.js"
    check = subprocess.run(["node", verifier, path, receipt / "capture-private.bin", "vcan1",
                            "--synthetic"], capture_output=True, timeout=5)
    require(check.returncode == 0 and json.loads(check.stdout)["missing_seq"] == incident["missing_seq"],
            f"independent synthetic capture check failed: {check.stderr!r}")
    recovery = (receipt / "model-recovered").read_bytes()
    require(recovery == b"111\n", "model recovery marker mismatch")
    binding["model-recovered"] = digest(recovery)
    binding["incident-model"] = digest(path.read_bytes())
    binding["verifier"] = blob(receipt / "verifier-private.json", check.stdout)
    return binding


def check_binding(receipt, scenario, expected):
    names = {name: name + "-private.bin" for name in (*STREAMS, "shell")}
    names.update({name: name + ".json" for name in
                  ("attestation", "staged", "observer", "model-effect", "model-applied", "lane", "request")})
    if scenario == "attestation":
        names = {name: name + ".json" for name in ("attestation", "lane", "request")}
    if scenario == "complete":
        names.update({"model-recovered": "model-recovered", "incident-model": "incident-model.json", "verifier": "verifier-private.json"})
    if not isinstance(expected, dict) or expected.keys() != names.keys():
        return False
    for name, filename in names.items():
        path = receipt / filename
        if not path.is_file() or path.stat().st_size > 1 << 20:
            return False
        if digest(path.read_bytes()) != expected[name]:
            return False
    return True
