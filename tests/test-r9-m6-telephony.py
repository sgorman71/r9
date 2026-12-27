"""Run against the offline trial framework and pinned macOS aapt2."""
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

M = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-m6-telephony.py"))
TOOL, FRAMEWORK = (Path(arg).resolve() for arg in sys.argv[1:])


class CellularOverlay(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.apk = Path(tmp.name) / "overlay.apk"

    def test_repeatable(self):
        self.assertEqual(set(M["TARGETS"]), {"config_sms_capable", "config_voice_capable",
                                            "config_mobile_data_capable"})
        other = self.apk.with_name("second.apk")
        for path in (self.apk, other):
            M["build"](TOOL, FRAMEWORK, path)
        self.assertEqual(self.apk.read_bytes(), other.read_bytes())

    def test_bad_inputs(self):
        self.apk.write_bytes(b"wrong input")
        for tool, framework in [(self.apk, FRAMEWORK), (TOOL, self.apk)]:
            with self.assertRaises(ValueError):
                M["build"](tool, framework, self.apk)
        self.assertEqual(self.apk.read_bytes(), b"wrong input")

    def test_reject_changed_artifacts(self):
        M["build"](TOOL, FRAMEWORK, self.apk)
        for before, after in [('targetPackage(0x01010021)="android"', 'targetPackage(0x01010021)="other"'),
                              ("value=false", "value=true"),
                              ("config_voice_capable", "config_sms_capable"),
                              ("config_sms_capable", "config_wifiDisplaySupportsProtectedBuffers")]:
            def altered(*args):
                return M["run"](*args).replace(before, after, 1)

            with self.subTest(before=before), patch.dict(M["verify"].__globals__, run=altered):
                with self.assertRaises(ValueError):
                    M["verify"](TOOL, self.apk)


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
