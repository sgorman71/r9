"""Run with python3 -B tests/test-app-updater.py. Never contact ADB or FiiO."""
import contextlib
import hashlib
import io
import lzma
import struct
import sys
import zipfile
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

    def test_market_archive_and_hashes(self):
        data = lzma.compress(b"prefix") + lzma.compress(b"APK")
        part = replace(u.MARKET.source, first=10, last=9+len(data), offset=6,
                       digest=hashlib.sha256(data).hexdigest())
        app = replace(u.MARKET, source=part, size=3, digest=hashlib.sha256(b"APK").hexdigest())
        for total, content, ok in [(1843931964, data, True), (1061732679, data, False),
                                   (1843931964, b"x" * len(data), False)]:
            response = Response(content, 206)
            response.headers["Content-Range"] = f"bytes 10-{part.last}/{total}"
            with tempfile.TemporaryDirectory() as d, patch.object(
                    u.urllib.request, "urlopen", return_value=response) as get:
                if ok:
                    self.assertEqual(u.download(app, Path(d)).read_bytes(), b"APK")
                else:
                    with self.assertRaises(ValueError):
                        u.download(app, Path(d))
                    self.assertFalse(list(Path(d).iterdir()))
                req = get.call_args.args[0]
                self.assertEqual(req.full_url, u.JM21_FIRMWARE)
                self.assertEqual(req.get_header("Range"), f"bytes=10-{part.last}")

    def test_bad_files(self):
        for app, status in [(u.EQ, 200), (u.CAST, 206), (u.MUSIC, 200)]:
            with self.subTest(app=app.name), tempfile.TemporaryDirectory() as d:
                with patch.object(u.urllib.request, "urlopen", return_value=Response(b"bad", status)), \
                        patch.object(u, "fetch", return_value=b"bad"):
                    with self.assertRaises(ValueError):
                        u.download(app, Path(d))
                self.assertFalse(list(Path(d).iterdir()))
        with self.assertRaises(ValueError):
            u.check(b"bad", 3, hashlib.sha256(b"APK").hexdigest())


class Discovery(unittest.TestCase):
    def test_numeric_player_releases_only(self):
        def page(url, *args):
            version = "3.3.9" if url == u.RELEASE_PAGES[0] else "3.3.10"
            return (f'<a href="https://fiio-file.fiio.net/FiiOMusicAndroidM{version}.apk">'
                    '<a href="https://fiio-file.fiio.net/FiiOMusicAndroid9.0.0.apk">'
                    '<a href="https://fiio-file.fiio.net/FiiOMusicAndroidA139.0.0.apk">'
                    '<a href="https://fiio-file.fiio.net.example.org/FiiOMusicAndroidM9.0.0.apk">'
                    '<a href="http://fiio-file.fiio.net/FiiOMusicAndroidM9.0.0.apk">').encode()
        with patch.object(u, "fetch", side_effect=page):
            target = u.latest_music()
        self.assertEqual(target.version, "3.3.10")
        self.assertEqual(target.url, "https://fiio-file.fiio.net/FiiOMusicAndroidM3.3.10.apk")
        self.assertEqual(target.code, 0)

    def test_stale_mirror_and_timeout(self):
        def page(url):
            if url == u.RELEASE_PAGES[0]:
                raise TimeoutError()
            return [("3.3.4", "old")]
        with patch.object(u, "releases", side_effect=page):
            self.assertEqual(u.latest_music(), u.MUSIC)

    def test_listing_timeout_retries_once(self):
        error = u.urllib.error.URLError(u.socket.timeout("handshake timed out"))
        page = f'<a href="{u.MUSIC_URL}">'.encode()
        with patch.object(u, "fetch", side_effect=[error, page]) as fetch:
            self.assertEqual(u.releases(u.RELEASE_PAGES[0]), [("3.3.6", u.MUSIC_URL)])
            self.assertEqual(fetch.call_count, 2)
        with patch.object(u, "fetch", side_effect=error) as fetch:
            with self.assertRaises(u.urllib.error.URLError):
                u.releases(u.RELEASE_PAGES[0])
            self.assertEqual(fetch.call_count, 2)

    def test_unrecognizable_pages(self):
        with patch.object(u, "fetch", return_value=b"no links"), self.assertRaises(ValueError):
            u.latest_music()

    def test_response_limits(self):
        with patch.object(u.urllib.request, "build_opener") as opener:
            opener.return_value.open.return_value = Response(b"oversize")
            with self.assertRaises(ValueError):
                u.fetch(u.MUSIC_URL, 4, 1)
        with self.assertRaises(ValueError):
            u.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.org")


def fixture_apk(package="com.fiio.music", version="3.4.0", sdk=31, cert=b"fixture", utf8=False):
    """Minimal binary XML and synthetic v2 fields, never an installable APK."""
    pack = struct.pack
    names = ["manifest", "package", package, "versionName", version, "versionCode",
             "uses-sdk", "minSdkVersion"]
    offsets = b""
    strings = b""
    for name in names:
        offsets += pack("<I", len(strings))
        if utf8:
            strings += bytes([len(name)] * 2) + name.encode() + b"\0"
        else:
            strings += pack("<H", len(name)) + name.encode("utf-16le") + b"\0\0"
    base = 28 + len(offsets)
    pool = pack("<HH6I", 1, 28, base + len(strings), len(names), 0, 256 if utf8 else 0,
                base, 0) + offsets + strings

    def element(name, attrs):
        header = pack("<HHIIIII6H", 0x102, 16, 36 + 20 * len(attrs), 1, 0, 0, name,
                      20, 20, len(attrs), 0, 0, 0)
        return header + b"".join(pack("<IIIHBBI", 0, key, 0, 8, 0, kind, value)
                                 for key, kind, value in attrs)

    body = pool + element(0, [(1, 3, 2), (3, 3, 4), (5, 16, 125)]) + element(6, [(7, 16, sdk)])
    xml = pack("<HHI", 3, 8, len(body) + 8) + body
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr("AndroidManifest.xml", xml)
    data = stream.getvalue()
    directory = len(data) - 22 - 46 - len("AndroidManifest.xml")

    def field(value):
        return pack("<I", len(value)) + value

    signed = field(b"") + field(field(cert)) + field(b"")
    value = field(field(field(signed) + field(b"") + field(b"")))
    pair = pack("<QI", len(value) + 4, 0x7109871a) + value
    size = pack("<Q", len(pair) + 24)
    block = size + pair + size + b"APK Sig Block 42"
    return (data[:directory] + block + data[directory:-6]
            + pack("<I", directory + len(block)) + data[-2:])


class MusicChecks(unittest.TestCase):
    def test_apk_metadata(self):
        target = replace(u.MUSIC, version="3.4.0", code=0, size=0, digest="")
        with patch.object(u, "MUSIC_CERT", hashlib.sha256(b"fixture").hexdigest()):
            for utf8 in (True, False):
                data = fixture_apk(utf8=utf8)
                result = u.inspect_music(data, target)
                self.assertEqual(result.code, 125)
                self.assertEqual(result.digest, hashlib.sha256(data).hexdigest())
            for args in ({"package": "com.other"}, {"version": "3.4.1"},
                         {"sdk": 32}, {"cert": b"other"}):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    u.inspect_music(fixture_apk(**args), target)
            with self.assertRaises(ValueError):
                u.inspect_music(fixture_apk(), replace(target, code=126))
            with self.assertRaises(ValueError):
                u.inspect_music(b"truncated", target)


class Workflow(unittest.TestCase):
    def setUp(self):
        self.real_adb = u.adb
        self.ids = "ABC\tdevice"
        self.props = {"ro.product.model": "FiiO R9", "ro.build.version.release": "12",
                      "ro.build.version.incremental": u.BUILD, "sys.boot_completed": "1",
                      "ro.boot.slot_suffix": "_b"}
        self.status = "onStatusUpdate(UPDATE_STATUS_IDLE (0), 0)"
        self.versions = {a.package: 1 for a in u.APPS}
        self.mode = "1"
        self.owner = "0"
        self.mode_writes = []
        self.music_target = u.MUSIC
        self.writes = []
        self.success = True
        for mock in (patch.object(u, "adb", side_effect=self.adb),
                     patch.object(u, "latest_music", return_value=u.MUSIC),
                     patch.object(u, "inspect_music", side_effect=lambda data, app: app),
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
            app = next(a for a in u.APPS if Path(args[-1]).stem == a.package)
            if app == u.MARKET:
                self.assertEqual(args[4:6], ("--pkg", u.MARKET.package))
            if app == u.MUSIC:
                self.assertEqual(args[4:6], ("--pkg", u.MUSIC.package))
                app = self.music_target
            self.writes.append(app)
            if self.success:
                self.versions[app.package] = app.code
            return "Success"
        self.assertEqual(args[2], "shell")
        if args[3:] == ("am", "get-current-user"):
            return self.owner
        if args[3:6] == ("settings", "--user", "0"):
            self.assertEqual(args[7:9], ("system", "volume_display_mode"))
            if args[6] == "get":
                return self.mode
            self.assertEqual(args[6], "put")
            self.mode_writes.append(args[9])
            if self.success:
                self.mode = args[9]
            return ""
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

    def test_mode_selection_and_restore(self):
        for choice in ("3", "1", "2"):
            self.run_menu("6", choice)
            self.assertIn("Verified Mode " + choice, sys.stdout.getvalue())
        self.assertEqual(self.mode_writes, ["2", "0", "1"])
        self.assertFalse(self.writes)
        u.download.assert_not_called()
        u.latest_music.assert_not_called()

    def test_mode_default_cancel_invalid_and_unchanged(self):
        self.mode = "null"
        for choice in ("", "0", "1"):
            self.run_menu("6", choice)
        self.assertIn("Current volume display: Mode 1", sys.stdout.getvalue())
        with self.assertRaisesRegex(ValueError, "Invalid display"):
            self.run_menu("6", "4")
        self.mode = "unexpected"
        with self.assertRaisesRegex(ValueError, "Unknown"):
            self.run_menu("6", "2")
        self.owner = "10"
        with self.assertRaisesRegex(ValueError, "owner profile"):
            self.run_menu("6", "3")
        self.assertFalse(self.mode_writes)

    def test_mode_rechecks_before_writing(self):
        for change in ("slot", "mode", "owner"):
            self.props["ro.boot.slot_suffix"], self.mode, self.owner = "_b", "1", "0"

            def respond(prompt):
                if "Choose a number" in prompt:
                    return "6"
                if change == "slot":
                    self.props["ro.boot.slot_suffix"] = "_a"
                elif change == "mode":
                    self.mode = "0"
                else:
                    self.owner = "10"
                return "3"

            with patch("builtins.input", side_effect=respond), self.assertRaisesRegex(ValueError, "changed"):
                u.main()
        self.assertFalse(self.mode_writes)

    def test_mode_readback_failure(self):
        self.success = False
        with self.assertRaisesRegex(ValueError, "Could not verify"):
            self.run_menu("6", "3")
        self.assertEqual(self.mode_writes, ["2"])
        self.assertNotIn("Verified Mode", sys.stdout.getvalue())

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
        self.assertIn("Play Protect > Scan", sys.stdout.getvalue())

    def test_warning_before_prompt(self):
        def respond(prompt):
            if "Choose a number" in prompt:
                return "1"
            self.assertIn("INSTALL EQ", prompt)
            self.assertIn("Play Protect blocked Equalizer 2.0", sys.stdout.getvalue())
            self.assertIn("does not prove safety", sys.stdout.getvalue())
            for phrase in ("Keep Play Protect enabled", "Got it", "More details > Install anyway",
                           "If that option is missing, stop", "Your result may differ"):
                self.assertIn(phrase, sys.stdout.getvalue())
            u.download.assert_not_called()
            return ""
        with patch("builtins.input", side_effect=respond):
            u.main()
        self.assertFalse(self.writes)
        self.assertNotIn("Play Protect > Scan", sys.stdout.getvalue())

    def test_equalizer_block_stops_without_retry(self):
        original = u.adb.side_effect

        def blocked(*args):
            if args[2:3] == ("install",):
                raise ValueError("INSTALL_FAILED_VERIFICATION_FAILURE")
            return original(*args)

        u.adb.side_effect = blocked
        with self.assertRaisesRegex(ValueError, "INSTALL_FAILED_VERIFICATION_FAILURE"):
            self.run_menu("1", "INSTALL EQ")
        self.assertEqual(sum(c.args[2:3] == ("install",) for c in u.adb.call_args_list), 1)
        self.assertNotIn("Play Protect > Scan", sys.stdout.getvalue())
        self.assertFalse(self.writes)

    def test_future_music(self):
        self.music_target = replace(u.MUSIC, version="3.4.0", code=125)
        u.latest_music.return_value = replace(self.music_target, code=0)
        u.inspect_music.side_effect = lambda data, app: self.music_target
        self.versions[u.MUSIC.package] = 120
        self.run_menu("3")
        self.assertEqual(self.writes, [self.music_target])
        self.run_menu("3")
        self.versions[u.MUSIC.package] = 126
        self.run_menu("3")
        self.assertEqual(self.writes, [self.music_target])

    def test_music_validation_stops_combined_install(self):
        u.inspect_music.side_effect = ValueError("unexpected package")
        with self.assertRaisesRegex(ValueError, "unexpected package"):
            self.run_menu("4")
        self.assertFalse(self.writes)

    def test_no_discovery_for_other_apps(self):
        self.run_menu("2")
        self.run_menu("1", "")
        self.run_menu("0")
        u.latest_music.assert_not_called()

    def test_market_is_separate(self):
        for reply in ("", "INSTALL", "INSTALL EQ"):
            self.run_menu("5", reply)
        for phrase in ("5. FiiO Market", "Play Protect flagged Applications", "all installed apps",
                       "download without notifications"):
            self.assertIn(phrase, sys.stdout.getvalue())
        with self.assertRaisesRegex(ValueError, "separately"):
            u.update("ABC", "_b", (u.CAST, u.MARKET), {})
        u.download.assert_not_called()
        self.run_menu("5", "INSTALL MARKET")
        self.assertEqual(self.writes, [u.MARKET])
        self.assertIn("Verified FiiO Market 1.11.0", sys.stdout.getvalue())
        u.latest_music.assert_not_called()

    def test_market_skip_and_missing(self):
        for code in (11, 12):
            self.versions[u.MARKET.package] = code
            self.run_menu("5", "INSTALL MARKET")
        del self.versions[u.MARKET.package]
        with self.assertRaisesRegex(ValueError, "missing"):
            self.run_menu("5", "INSTALL MARKET")
        u.download.assert_not_called()
        self.assertFalse(self.writes)

    def test_no_equalizer_in_batches(self):
        with self.assertRaises(ValueError):
            self.run_menu("7")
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
            if app == u.MARKET:
                self.assertEqual(args[4:6], ("--pkg", u.MARKET.package))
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
