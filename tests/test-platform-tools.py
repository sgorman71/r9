"""Offline bootstrap tests. No real ADB, USB or HTTP requests."""
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Post Android 12 Beta Fixes" / "scripts"))
import update


class Archive(io.BytesIO):
    status = 200

    def geturl(self):
        return "https://dl.google.com/android/repository/tools.zip"


def fake_zip():
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        for name in ("adb", "fastboot"):
            z.writestr("platform-tools/" + name, "#!/bin/sh\nexit 99\n")
    return data.getvalue()


class Setup(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="test r9 ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.local = self.root / "platform-tools"
        self.data = fake_zip()
        self.digest = hashlib.sha256(self.data).hexdigest()
        update.find_adb.cache_clear()
        self.addCleanup(update.find_adb.cache_clear)
        for mock in (patch.object(update, "ROOT", self.root),
                     patch.object(update.sys, "platform", "darwin"),
                     patch.object(update.shutil, "which", return_value=None),
                     patch.object(Path, "home", return_value=self.root),
                     patch.dict(os.environ, {"ANDROID_HOME": str(self.root / "Android sdk"),
                                             "ANDROID_SDK_ROOT": "", "LOCALAPPDATA": str(self.root)}),
                     patch("builtins.input", return_value="Y"),
                     patch.object(update.urllib.request, "urlopen", return_value=Archive(self.data))):
            mock.start()
            self.addCleanup(mock.stop)

    def test_existing_sdk(self):
        adb = Path(os.environ["ANDROID_HOME"]) / "platform-tools" / "adb"
        adb.parent.mkdir(parents=True)
        adb.touch(mode=0o755)
        self.assertEqual(update.find_adb(), str(adb))
        update.urllib.request.urlopen.assert_not_called()

    def test_cancel(self):
        with patch("builtins.input", return_value=""):
            with self.assertRaisesRegex(ValueError, "cancelled"):
                update.find_adb()
        update.urllib.request.urlopen.assert_not_called()
        self.assertFalse(self.local.exists())

    def test_partial_folder(self):
        self.local.mkdir()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            update.find_adb()
        self.assertTrue(self.local.exists())
        update.urllib.request.urlopen.assert_not_called()

    def test_bad_digest(self):
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            update.find_adb()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_download_and_reuse(self):
        with patch.dict(update.TOOLS, {"darwin": ("darwin", self.digest)}):
            self.assertEqual(update.find_adb(), str(self.local / "adb"))
        update.find_adb.cache_clear()
        self.assertEqual(update.find_adb(), str(self.local / "adb"))
        self.assertTrue(os.access(self.local / "fastboot", os.X_OK))
        update.urllib.request.urlopen.assert_called_once()

    def test_usb_messages(self):
        for row, reason in [("", "No R9"), ("ABC unauthorized", "tap Allow"),
                            ("ABC offline", "offline"), ("ABC device\nDEF device", "other Android")]:
            with patch.object(update, "adb", return_value="List of devices attached\n" + row):
                with self.assertRaisesRegex(ValueError, reason):
                    update.inspect_device()

    def test_archive_pins_match(self):
        source = (ROOT / "scripts/install-tools.sh").read_text()
        for host, digest in update.TOOLS.values():
            self.assertIn(f"host={host};", source)
            self.assertIn(digest, source)

    def bootstrap(self, response, digest):
        # Exercise the real shell control flow using a tiny fixture instead of Google.
        source = (ROOT / "scripts/install-tools.sh").read_text()
        script = (ROOT / "scripts/install.sh").read_text()
        (self.root / "fixture.zip").write_bytes(self.data)
        code = """set -eu
stop() { echo "$*" >&2; exit 1; }
uname() { echo Darwin; }
curl() { cp fixture.zip "${!#}"; }
""" + script[script.index("hash() {"):script.index("rgb() {")] + source.replace(
            update.TOOLS["darwin"][1], digest) + "\ndownload_tools\n"
        return subprocess.run(["/bin/bash", "-c", code], cwd=self.root, text=True,
                              input=response, capture_output=True, timeout=10)

    @unittest.skipUnless(os.name == "posix", "Requires Bash")
    def test_shell_bootstrap(self):
        cancelled = self.bootstrap("\n", self.digest)
        self.assertNotEqual(cancelled.returncode, 0)
        self.assertIn("cancelled", cancelled.stderr)
        failed = self.bootstrap("y\n", "invalid")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Wrong checksum", failed.stderr)
        self.assertFalse(self.local.exists())
        result = self.bootstrap("Y\n", self.digest)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(os.access(self.local / "adb", os.X_OK))
        self.assertFalse(list(self.root.glob(".r9-tools-*")))


if __name__ == "__main__":
    unittest.main()
