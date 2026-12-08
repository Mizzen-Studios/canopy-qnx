"""Opt-in deterministic host fixture campaign. No live target transport."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path

from test_bbox_rehearsal import CASES, FakePort
from tools.bbox_rehearsal import Adapter

SCOPE = "HOST_SYNTHETIC fixture campaign; NOT native evidence"
MAX_BYTES = 32 * 1024 * 1024


def wire(value):
    if isinstance(value, bytes):
        return {"hex": value.hex()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


class TapePort:
    """Record inputs and effects or replay locally without executing an effect."""

    def __init__(self, log, backend=None):
        self.log = log
        self.backend = backend
        self.cursor = 0
        self.mismatch = None

    def call(self, name, *args):
        if self.backend is not None:
            entry = {"call": [name, *args]}
            self.log.append(entry)
            try:
                result = getattr(self.backend, name)(*args)
                entry["result"] = wire(result)
                return result
            except OSError as exc:
                entry["error"] = str(exc)
                raise
        try:
            entry = self.log[self.cursor]
            self.cursor += 1
            if entry["call"] != [name, *args]:
                raise ValueError("replay diverged at " + name)
            if "error" in entry:
                raise OSError(entry["error"])
            result = entry["result"]
            if name == "poll":
                return result[0], [(n, bytes.fromhex(v["hex"]) if isinstance(v, dict) else v)
                                   for n, v in result[1]]
            return result
        except OSError:
            raise
        except (ValueError, TypeError, IndexError, KeyError) as exc:
            self.mismatch = str(exc)
            raise ValueError("invalid or divergent replay") from exc

    def poll(self, deadline):
        return self.call("poll", deadline)

    def request(self, action):
        return self.call("request", asdict(action))

    def start_sender(self):
        return self.call("start_sender")

    def stop_capture(self):
        return self.call("stop_capture")

    def reap(self, name):
        return self.call("reap", name)


class RecordingPort(TapePort):
    def request(self, action):
        # Preserve the exact controller arguments, while the fixture consumes
        # a typed action rather than an encoded command.
        entry = {"call": ["request", asdict(action)]}
        self.log.append(entry)
        try:
            entry["result"] = self.backend.request(action)
        except OSError as exc:
            entry["error"] = str(exc)
            raise


def check_case(name, receipt):
    expected_count, expected_error = CASES[name]
    count = sum(action["kind"] == "single_trigger" for action in receipt["actions"])
    if count != expected_count or (expected_error is None and (
            receipt["error"] is not None or receipt["result"]["stimulus"] != 2000
            or receipt["result"]["echoes"] != 1989)) or (expected_error is not None and (
            expected_error not in (receipt["error"] or "") or receipt["result"] is not None)):
        raise ValueError(f"unexpected controller result: {name}")


def record():
    cases = {}
    for name in CASES:
        log = []
        receipt = Adapter(RecordingPort(log, FakePort(name))).run().manifest()
        check_case(name, receipt)
        cases[name] = {"log": log, "receipt": receipt}
    return {"scope": SCOPE, "cases": cases}


def replay(tape):
    if tape["scope"] != SCOPE or set(tape["cases"]) != set(CASES):
        raise ValueError("unexpected scope or fixture matrix")
    report = {}
    for name, entry in tape["cases"].items():
        port = TapePort(entry["log"])
        receipt = Adapter(port).run().manifest()
        if port.mismatch is not None or port.cursor != len(port.log) or receipt != entry["receipt"]:
            raise ValueError(f"replay diverged: {name}")
        check_case(name, receipt)
        report[name] = {"result": receipt["result"], "error": receipt["error"],
                        "cleanup": receipt["cleanup"]}
    return {"scope": SCOPE, "cases": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("record", "replay"))
    parser.add_argument("tape", type=Path)
    args = parser.parse_args()
    if args.mode == "record":
        tape = record()
        report = replay(tape)
        with args.tape.open("x") as out:
            json.dump(tape, out, separators=(",", ":"), sort_keys=True)
            out.write("\n")
    else:
        with args.tape.open("rb") as file:
            raw = file.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            parser.error("tape too large")
        report = replay(json.loads(raw))
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
