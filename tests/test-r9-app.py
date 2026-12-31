from pathlib import Path
import runpy
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / "scripts/r9-app.py"))


class Manifest(unittest.TestCase):
    def test_app_version_matches_settings_and_candidate(self):
        source = (ROOT / "app/AndroidManifest.xml").read_bytes()
        root = ET.fromstring(source)
        version = root.attrib[M["A"] + "versionName"]
        self.assertRegex(version, r"^[0-9]+[.][0-9]+[.][0-9]+$")
        settings = (ROOT / "app/src/Lab.java").read_text()
        self.assertIn(f'"Settings  ·  {version}"', settings)
        candidate = ET.fromstring(M["manifest"](source))
        for field in ("versionName", "versionCode"):
            key = M["A"] + field
            self.assertEqual(candidate.attrib[key], root.attrib[key])

    def test_unsigned_apk_reproducible_timestamps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outputs = []
            for year in (2024, 2026):
                source, target = root / f"{year}.zip", root / f"{year}-normalized.zip"
                with zipfile.ZipFile(source, "w") as z:
                    info = zipfile.ZipInfo("classes.dex", date_time=(year, 1, 1, 0, 0, 0))
                    z.writestr(info, b"dex fixture")
                M["normalize_apk"](source, target)
                outputs.append(target.read_bytes())
                with zipfile.ZipFile(target) as z:
                    self.assertEqual(z.read("classes.dex"), b"dex fixture")
            self.assertEqual(*outputs)

    def test_candidate_manifest(self):
        source = (ROOT / "app/AndroidManifest.xml").read_bytes()
        root = ET.fromstring(M["manifest"](source))
        a = M["A"]
        permissions = {e.get(a + "name") for e in root.findall("uses-permission")}
        self.assertEqual(permissions, {"android.permission.FOREGROUND_SERVICE",
                                      "android.permission.RECEIVE_BOOT_COMPLETED", M["PERMISSION"]})
        monitor = next(s for s in root.findall("application/service") if s.get(a + "name") == ".Monitor")
        self.assertEqual(monitor.get(a + "foregroundServiceType"), "specialUse")
        self.assertEqual(monitor.get(a + "exported"), "false")
        self.assertTrue(monitor.find("property").get(a + "value"))
        self.assertNotIn(b"specialUse", source)
        self.assertEqual(M["manifest"](source), M["manifest"](source))

    def test_unknown_inputs(self):
        source = (ROOT / "app/AndroidManifest.xml").read_bytes()
        for data in (source.replace(b'package="io.github.sgorman71.rgblab"', b'package="other"'),
                     source.replace(b'android.permission.FOREGROUND_SERVICE', b'android.permission.INTERNET')):
            with self.assertRaises(ValueError):
                M["manifest"](data)


if __name__ == "__main__":
    unittest.main()
