"""Run with python3 -B tests/test-app-updater.py. Never contact ADB or FiiO."""
import contextlib
import hashlib
import io
import lzma
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Post Android 12 Beta Fixes" / "scripts"))
import update as u


class Response(io.BytesIO):
    def __init__(self, data, status=200):
        super().__init__(data)
        self.status = status
        self.headers = {"Content-Range": f"bytes 0-{len(data)-1}/1061732679"}

    def geturl(self):
        return u.FIRMWARE


class Downloads(unittest.TestCase):
    def test_two_xz_streams(self):
        data = lzma.compress(b"beforeAP") + lzma.compress(b"Kafter")
        source = u.Slice(0, len(data)-1, hashlib.sha256(data).hexdigest(), 6)
        app = replace(u.EQ, size=3, digest=hashlib.sha256(b"APK").hexdigest(), source=source)
        with tempfile.TemporaryDirectory() as d, patch.object(u.urllib.request, "urlopen", return_value=Response(data, 206)):
            self.assertEqual(u.download(app, Path(d)).read_bytes(), b"APK")

    def test_bad_files(self):
        for app, status in [(u.EQ, 200), (u.CAST, 206), (u.MUSIC, 200)]:
            with self.subTest(app=app.name), tempfile.TemporaryDirectory() as d:
                with patch.object(u.urllib.request, "urlopen", return_value=Response(b"bad", status)):
                    with self.assertRaises(ValueError):
                        u.download(app, Path(d))
                self.assertFalse(list(Path(d).iterdir()))
        with self.assertRaises(ValueError):
            u.check(b"bad", 3, hashlib.sha256(b"APK").hexdigest())


class Workflow(unittest.TestCase):
    def setUp(self):
        self.real_adb = u.adb
        self.ids = "ABC\tdevice"
        self.props = {"ro.product.model": "FiiO R9", "ro.build.version.release": "12",
                      "ro.build.version.incremental": u.BUILD, "sys.boot_completed": "1",
                      "ro.boot.slot_suffix": "_b"}
        self.status = "onStatusUpdate(UPDATE_STATUS_IDLE (0), 0)"
        self.versions = {a.package: 1 for a in u.APPS}
        self.writes = []
        self.success = True
        for mock in (patch.object(u, "adb", side_effect=self.adb),
                     patch.object(u, "download", side_effect=self.download),
                     patch.object(u, "check"), patch("sys.stdout", new=io.StringIO())):
            mock.start()
            self.addCleanup(mock.stop)

    def adb(self, *args):
        if args == ("devices",):
            return "List of devices attached\n" + self.ids
        if args == ("-d", "get-serialno"):
            return "ABC"
        self.assertEqual(args[:2], ("-s", "ABC"))
        if args[2] == "install":
            self.assertEqual(args[3], "-r")
            app = next(a for a in u.APPS if Path(args[4]).stem == a.package)
            self.writes.append(app)
            if self.success:
                self.versions[app.package] = app.code
            return "Success"
        self.assertEqual(args[2], "shell")
        if args[3] == "getprop":
            return self.props[args[4]]
        if args[3].startswith("timeout "):
            return self.status
        self.assertEqual(args[3:8], ("pm", "list", "packages", "--show-versioncode", "--user"))
        if args[-1] not in self.versions:
            return ""
        return f"package:{args[-1]} versionCode:{self.versions[args[-1]]}"

    @staticmethod
    def download(app, folder):
        path = folder / (app.package + ".apk")
        path.write_bytes(b"fixture")
        return path

    def run_menu(self, choice="4", confirmation="INSTALL"):
        with patch("builtins.input", side_effect=[choice, confirmation]):
            u.main()

    def test_options(self):
        for choice, expected in [("2", [u.CAST]), ("3", [u.MUSIC]), ("4", [u.CAST, u.MUSIC])]:
            self.versions = {a.package: 1 for a in u.APPS}
            self.writes.clear()
            self.run_menu(choice)
            self.assertEqual(self.writes, expected)

    def test_equalizer_requires_explicit_confirmation(self):
        for answer in ("", "INSTALL"):
            self.run_menu("1", answer)
        self.assertFalse(self.writes)
        u.download.assert_not_called()
        self.run_menu("1", "INSTALL EQ")
        self.assertEqual(self.writes, [u.EQ])

    def test_warning_before_prompt(self):
        def respond(prompt):
            if "Choose a number" in prompt:
                return "1"
            self.assertIn("INSTALL EQ", prompt)
            self.assertIn("Play Protect blocked Equalizer 2.0", sys.stdout.getvalue())
            self.assertIn("does not prove safety", sys.stdout.getvalue())
            u.download.assert_not_called()
            return ""
        with patch("builtins.input", side_effect=respond):
            u.main()

    def test_no_equalizer_in_batches(self):
        with self.assertRaises(ValueError):
            self.run_menu("5")
        for group in ((u.EQ, u.CAST), (u.MUSIC, u.EQ), u.APPS):
            with self.assertRaisesRegex(ValueError, "separately"):
                u.update("ABC", "_b", group, {})
        u.download.assert_not_called()
        self.assertFalse(self.writes)

    def test_skip_newer(self):
        self.versions[u.EQ.package] = 99
        self.run_menu("1", "INSTALL EQ")
        self.versions[u.MUSIC.package] = u.MUSIC.code
        self.run_menu("4")
        self.assertEqual(self.writes, [u.CAST])
        self.run_menu("4")
        self.assertEqual(self.writes, [u.CAST])

    def test_optional_music_absent(self):
        del self.versions[u.MUSIC.package]
        self.run_menu("2")
        self.assertEqual(self.writes, [u.CAST])
        with self.assertRaises(ValueError):
            self.run_menu("3")
        self.assertEqual(self.writes, [u.CAST])

    def test_adb_refusal(self):
        with patch.object(u, "find_adb", return_value="mock-adb"), patch.object(u.subprocess, "run") as run:
            run.return_value = u.subprocess.CompletedProcess([], 1, "", "Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]")
            with self.assertRaisesRegex(ValueError, "INSTALL_FAILED_UPDATE_INCOMPATIBLE"):
                self.real_adb("-s", "ABC", "install", "-r", "test.apk")

    def test_cancel(self):
        self.run_menu("0")
        self.run_menu("4", "")
        u.download.assert_not_called()
        self.assertFalse(self.writes)

    def test_device_gate(self):
        for self.ids in ("", "ABC unauthorized", "ABC offline", "ABC device\nDEF device"):
            with self.assertRaises(ValueError):
                self.run_menu()
        self.ids = "ABC device"
        for key in self.props:
            with patch.dict(self.props, {key: "unexpected"}), self.assertRaises(ValueError):
                self.run_menu()
        self.status = "UPDATE_STATUS_DOWNLOADING"
        with self.assertRaises(ValueError):
            self.run_menu()
        self.assertFalse(self.writes)

    def test_recheck_before_install(self):
        def switched(app, folder):
            self.props["ro.boot.slot_suffix"] = "_a"
            return self.download(app, folder)
        u.download.side_effect = switched
        with self.assertRaises(ValueError):
            self.run_menu()
        self.assertFalse(self.writes)

    def test_bad_download_blocks_batch(self):
        def broken(app, folder):
            if app == u.MUSIC:
                raise ValueError("bad digest")
            return self.download(app, folder)
        u.download.side_effect = broken
        with self.assertRaises(ValueError):
            self.run_menu()
        self.assertFalse(self.writes)

    def test_unconfirmed_install_stops_batch(self):
        self.success = False
        with self.assertRaises(ValueError):
            self.run_menu()
        self.assertEqual(self.writes, [u.CAST])


if __name__ == "__main__":
    unittest.main()
