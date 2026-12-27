"""Exercise the real signed offline artifacts without private keys or USB."""
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

M = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-m6-avb.py"))
L = M["L"]
log, candidate, restore, chain = (Path(arg).resolve() for arg in sys.argv[1:])
sys.argv[1:] = []
tool = restore / "avbtool.py"
M["verify"](tool, M["AVB"])
api = runpy.run_path(str(tool))


class Chain(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        for name, parts in M["PARTS"].items():
            shutil.copyfile(chain / (name + ".img"), self.work / (name + ".img"))
            for part in parts:
                base = restore / "stock" if part in ("dtbo", "recovery") else candidate
                path = self.work / (part + ".img")
                path.symlink_to(base / path.name)
        shutil.copyfile(chain / "system.avbpubkey", self.work / "system.avbpubkey")

    def rejection(self, expected, location=2):
        result = subprocess.run([sys.executable, "-B", tool, "verify_image", "--image",
                                 self.work / "vbmeta.img", "--expected_chain_partition",
                                 f"vbmeta_system:{location}:{self.work / 'system.avbpubkey'}"],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(expected, result.stderr + result.stdout)

    def test_signature_tamper(self):
        path = self.work / "vbmeta.img"
        data = bytearray(path.read_bytes())
        data[256] ^= 1
        path.write_bytes(data)
        self.rejection("Signature check failed")

    def test_wrong_child_key_and_location(self):
        self.rejection("Error verifying descriptor", 1)
        shutil.copyfile(chain / "root.avbpubkey", self.work / "system.avbpubkey")
        self.rejection("Error verifying descriptor")

    def test_wrong_payload(self):
        boot = self.work / "boot.img"
        boot.unlink()
        boot.symlink_to(restore / "stock/boot.img")
        with self.assertRaisesRegex(ValueError, "descriptor mismatch"):
            M["validate"](api, self.work, "vbmeta")
        self.rejection("Error verifying descriptor")

    def test_changed_index_or_flags(self):
        path = self.work / "vbmeta_system.img"
        original = path.read_bytes()
        for offset in (119, 123):
            data = bytearray(original)
            data[offset] ^= 1
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "algorithm, flags or rollback"):
                M["validate"](api, self.work, "vbmeta_system")

    def test_protected_extents(self):
        layout = json.loads((chain / "review.json").read_text())["layout"]
        text = log.read_text()
        result = L["transition"](text, layout, self.work)
        self.assertEqual(result["retain_b"]["system_ext_b"], [17651368, 18131672])
        self.assertFalse(result["vbmeta_system_a_capacity_verified"])
        with self.assertRaisesRegex(ValueError, "geometry"):
            L["transition"](text.replace("131072", "131071", 1), layout, self.work)
        layout["proposed"]["vendor_b"] = layout["proposed"].pop("vendor_a")
        with self.assertRaisesRegex(ValueError, "A-only"):
            L["transition"](text, layout, self.work)

    def test_return_kit(self):
        directory = chain / "android12-return"
        for name, digest in (("a12-rgb.img", M["RGB"]), ("boot.img", M["STOCK"]["boot"]["sha256"]),
                             ("rgb-lab-release.apk", M["APK"])):
            M["verify"](directory / name, digest)
        self.assertNotEqual(M["sha"](directory / "rgb-lab-release.apk"), M["sha"](candidate / "rgb-lab.apk"))


if __name__ == "__main__":
    unittest.main()
