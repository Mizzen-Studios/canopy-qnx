from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.bbox_reap import positively_reaped


class ReapTests(unittest.TestCase):
    def test_missing_live_and_wrong_identity_do_not_release(self):
        unit = "qnx-run-" + "a"*32 + ".service"
        rel = "/fixture/" + unit
        terminal = {"SERVICE_RESULT": "timeout", "EXIT_CODE": "killed", "EXIT_STATUS": "9"}
        req = {"unit": unit}
        started = {"cgroup": rel, "populated": True, "pid": 101}
        stop = {"cgroup": rel, "verifier_only": True}
        result = {"unit": unit, "terminal": terminal, "subtree_empty": True}
        identities = {"101": 520, "102": 521}
        with TemporaryDirectory() as root:
            cgroup_root = Path(root)

            def prove(**changes):
                return positively_reaped(**({"request": req, "started": started,
                    "terminal": terminal, "stop": stop, "result": result,
                    "identities": identities, "cgroup_root": cgroup_root,
                    "birth": lambda _: None} | changes))

            scope = cgroup_root / rel.lstrip("/")
            scope.mkdir(parents=True)
            self.assertFalse(prove())  # Even populated=0 is not removal.
            scope.rmdir()
            self.assertTrue(prove())
            self.assertTrue(prove(birth=lambda _: 999))  # PID reused.
            self.assertFalse(prove(birth=lambda p: identities[str(p)]))
            self.assertFalse(prove(stop={}))
            self.assertFalse(prove(result={**result, "terminal": {}}))
            self.assertFalse(prove(identities={"102": 521}))
            self.assertFalse(prove(identities={"101": True}))
            self.assertFalse(prove(identities={"101": 520, "../self": 521}))
            self.assertFalse(prove(started={**started, "cgroup": "/../" + unit}))
