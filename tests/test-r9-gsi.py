"""Host checks for the M3 reference tree, with optional real output directory."""
import hashlib
import json
from pathlib import Path
import runpy
import struct
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
tool = runpy.run_path(str(ROOT / "scripts/r9-gsi.py"))
fixture = Path(sys.argv.pop(1)) if len(sys.argv) == 2 and not sys.argv[1].startswith("-") else None


class ReferenceTests(unittest.TestCase):
    def test_group_fit(self):
        group = {"partitions": ["system", "vendor"], "bytes": 32}
        self.assertEqual(tool["headroom"](group, {"system": 24, "vendor": 8}), 0)
        for sizes in ({"system": 12}, {"system": 25, "vendor": 8}, {"system": 1, "vendor": 1, "extra": 1}):
            with self.assertRaises(ValueError):
                tool["headroom"](group, sizes)

    def test_input_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "changed input"):
                tool["stage_candidate"](Path(tmp), Path(tmp) / "out")
            self.assertFalse((Path(tmp) / "out").exists())

    def test_unexpected_platform(self):
        with self.assertRaisesRegex(ValueError, "ro.build.id"):
            tool["check_properties"](b"ro.build.id=other\n", {"ro.build.id": "UQ1A.231205.015"})

    def test_independent_extraction_and_avb_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "archive.zip"
            output = Path(tmp) / "system.img"
            data = bytearray(8192)
            struct.pack_into("<I", data, 1024 + 4, 1)
            struct.pack_into("<I", data, 1024 + 24, 2)
            data[1080:1082] = b"\x53\xef"
            data[4096:4100] = b"AVB0"
            struct.pack_into(">4sIIQQQ", data, len(data) - 64, b"AVBf", 1, 0, 4096, 4096, 256)
            spec = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr("system.img", data)
            pin = dict(member="system.img", partitions={"system": spec})
            self.assertEqual(tool["reference"](source, output, pin)["vbmeta_offset"], 4096)
            data[-64 + 20:-64 + 28] = struct.pack(">Q", 8100)
            output.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "changed input"):
                tool["inspect_image"](output, spec)
            spec["sha256"] = hashlib.sha256(data).hexdigest()
            with self.assertRaisesRegex(ValueError, "AVB layout"):
                tool["inspect_image"](output, spec)

    def test_reject_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            output.mkdir()
            marker = output / "existing"
            marker.write_text("unchanged")
            import subprocess
            result = subprocess.run([sys.executable, "-B", ROOT / "scripts/r9-gsi.py", tmp, output,
                                     "--cache", tmp, tmp], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("fresh output", result.stderr)
            self.assertEqual(marker.read_text(), "unchanged")


@unittest.skipUnless(fixture, "supply M3 output directory")
class PinnedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.device = fixture / "device/fiio/r9"
        cls.manifest = json.loads((fixture / "reference.json").read_text())

    def test_complete_checksums(self):
        listed = set()
        for line in (fixture / "SHA256SUMS").read_text().splitlines():
            digest, path = line.split(" *", 1)
            self.assertNotIn(path, listed)
            self.assertEqual(tool["file_hash"](fixture / path), digest)
            listed.add(path)
        self.assertEqual(listed, {str(path.relative_to(fixture)) for path in fixture.rglob("*")
                                  if path.is_file() and path != fixture / "SHA256SUMS"})

    def test_reference_and_gates(self):
        m = self.manifest
        self.assertEqual(m["group_remaining_bytes"], 2259902464)
        self.assertEqual(m["reference_partitions"]["system"]["bytes"], 2059816960)
        self.assertEqual(m["reference_partitions"]["system_ext"]["free_inodes"], 2)
        self.assertEqual(m["group"], tool["CONFIG"]["group"])
        for key in ("integrated_guest_ready", "overlay_applied", "flashable"):
            self.assertIs(m[key], False)
        self.assertEqual(len(m["restricted_services"]), 6)
        self.assertFalse(m["audio_probe"]["installed"])
        self.assertFalse(list(fixture.rglob("android.hardware.audio@6.0.so")))
        self.assertEqual(m["audio_probe"]["test_only"], tool["LOCK"]["test_binding"])
        if (fixture / "system.img").exists():
            self.assertEqual(tool["file_hash"](fixture / "system.img"),
                             m["reference_partitions"]["system"]["sha256"])

    def test_vendor_and_device(self):
        vendor = fixture / "vendor/fiio/r9"
        lines = (vendor / "proprietary-files.txt").read_text().splitlines()
        self.assertEqual(len(lines), 3725)
        self.assertEqual(len(json.loads((vendor / "symlinks.json").read_text())), 262)
        self.assertEqual(len(json.loads((self.device / "services.json").read_text())), 13)
        for name in ("init.fiio.common.rc", "init.fiio.usb.rc"):
            path = "vendor/etc/init/hw/" + name
            self.assertIn(path + "|" + tool["file_hash"](self.device / "init" / path), lines)
        self.assertEqual(tool["file_hash"](self.device / "policy/candidate.policy"),
                         "502d418fd462dc66cb680d22e39d3ac4a1c767d2df4137abdf1f2838c767aad6")

    def test_layout(self):
        layout = json.loads((self.device / "layout.json").read_text())
        self.assertEqual(len(layout["/product"]["conflicting_paths"]), 49)
        self.assertEqual(len(layout["/system_ext"]["conflicting_paths"]), 27)
        self.assertEqual(sum(p.startswith("/system_ext/apex/com.android.vndk.v31/")
                             for p in layout["/system_ext"]["gsi_only"]), 275)


if __name__ == "__main__":
    unittest.main()
