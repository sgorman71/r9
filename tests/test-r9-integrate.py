"""Exercise real APK/certificate rejection and bundle tamper detection with private inputs."""
from pathlib import Path
import json
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
P = runpy.run_path(str(ROOT / "scripts/r9-integrate.py"))
inputs = [Path(p).resolve() for p in sys.argv[1:]]
sys.argv[1:] = []


@unittest.skipUnless(len(inputs) == 4, "supply boot directory, candidate APK, public certificate and build tools")
class Bundle(unittest.TestCase):
    def test_signer_and_bundle(self):
        boot, apk, certificate, tools = inputs
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "bundle"
            P["prepare"](boot, apk, certificate, tools, output)
            I = P["I"]
            I["Bundle"](output)
            config = output / "candidate.json"
            info = json.loads(config.read_text())
            self.assertTrue(info["rgb_apk_signature_verified"])
            # A supplied public certificate must actually match the APK signer.
            wrong = root / "wrong.der"
            wrong.write_bytes(b"wrong signer")
            with self.assertRaises(ValueError):
                P["prepare"](boot, apk, wrong, tools, root / "wrong-bundle")
            self.assertFalse((root / "wrong-bundle").exists())
            with self.assertRaises(ValueError):
                P["prepare"](boot, apk, certificate, tools, output)
            (output / "rgb-lab.apk").write_bytes(b"corrupted APK")
            with self.assertRaises(ValueError):
                I["Bundle"](output)
            info["flashable"] = True
            config.write_text(json.dumps(info))
            with self.assertRaises(ValueError):
                I["Bundle"](output)


if __name__ == "__main__":
    unittest.main()
