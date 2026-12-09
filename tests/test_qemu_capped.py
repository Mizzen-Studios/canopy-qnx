from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import bounded_runner

ROOT = Path(__file__).resolve().parents[1]


class RetiredLauncherTests(unittest.TestCase):
    def test_both_wrappers_refuse_without_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "unexpected"
            for name in ("qemu-capped.sh", "qemu-native-capped.sh"):
                result = subprocess.run([str(ROOT / "scripts" / name), "/usr/bin/touch", str(marker)],
                                        capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 75)
                self.assertFalse(marker.exists())

    def test_bounded_raw_dispatch_and_forged_fixture_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "receipt"
            with self.assertRaisesRegex(RuntimeError, "retired"):
                bounded_runner.launch(receipt, 10, [sys.executable, "-c", "pass"], fixture_caps=True)
            result = subprocess.run([sys.executable, "-m", "tools.bounded_runner", "launch",
                                     str(receipt), "--", "/usr/bin/true"], cwd=ROOT,
                                    capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 75)
            self.assertFalse(receipt.exists())
