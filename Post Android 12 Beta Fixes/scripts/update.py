"""Optional updates for the November 2024 FiiO R9 Android 12 beta."""
import hashlib
import io
import lzma
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = "https://r9pack.fiio.net/beta/R9-update-1.0.6.zip"
JM21_FIRMWARE = "https://jm21pack.fiio.net/1.1.3/JM21-update-1.1.5.zip"
MUSIC_URL = "https://fiio-file.fiio.net/FiiOMusicAndroidM3.3.6.apk"
BUILD = "eng.FiiO.20241105.121144"


@dataclass(frozen=True)
class Slice:
    first: int
    last: int  # inclusive byte offset in the source ZIP
    digest: str
    offset: int  # APK start within the concatenated, decompressed XZ blocks
    archive: str = FIRMWARE
    archive_size: int = 1061732679


@dataclass(frozen=True)
class App:
    name: str
    package: str
    version: str
    code: int
    size: int
    digest: str
    source: Slice = None
    url: str = ""


EQ = App("Equalizer", "com.fiio.fiioeq", "2.0", 7, 5825703,
         "1ac8518beec382ea18500e7684da3781665b4e80a178f88c7f0abae6c46f297a",
         Slice(151792176, 158489975,
               "9c0155748d3498d6cff0f60fd78cfb1c08dff54638ff716d7e0de2df937ee6d2", 1466368))
CAST = App("FiiO Cast", "com.fiio.scrcpy", "1.9.0", 9, 12453241,
           "298c6aef3f692142e9948d1be2f2200b0bc58e21c46f091135d20be5202c0c11",
           Slice(144482848, 150071055,
                 "4b7deb211229322780ad93eb9a7743e8d5eabf83a34013ff5c822c120ee62fa4", 2043904))
MUSIC = App("FiiO Music", "com.fiio.music", "3.3.6", 120, 126969016,
            "3145981e40181a32e4a5377bb4dd8465d329c474514f7286a95dc47ecbb031e3", url=MUSIC_URL)
MARKET = App("FiiO Market", "com.fiio.market", "1.11.0", 11, 4271734,
             "d0323a0c94b74232fb3289b753c1cdd4d63e168950d6b42ef539efbf275ce178",
             Slice(388526273, 393375480,
                   "e0ecd4021b832f97eb1f8e565937a23d5231a32bacc0e2fb9d7ec17e0bb4f14c",
                   987136, JM21_FIRMWARE, 1843931964))
APPS = (EQ, CAST, MUSIC, MARKET)
BETA_VERSIONS = {EQ: (3, "1.2"), CAST: (2, "1.2"), MUSIC: (94, "3.2.3"), MARKET: (3, "1.3")}


RELEASE_PAGES = (
    "https://forum.fiio.com/note/showNoteContent.do?id=202105071626425774349&tid=132",
    "https://bbs.fiio.com/phoneNote/showNoteContent.do?id=201911191751398473476&tid=5",
)
PLAYER_LINK = re.compile(
    r"https://(?:fiio-file\.fiio\.net|fiio-file\.oss-cn-shanghai\.aliyuncs\.com)"
    r"/FiiOMusicAndroidM([0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5})\.apk"
)
MUSIC_CERT = "12fb5c45c5d5ed5dd4e8c91f8ff8eb9f3da3714d80d25c9a536966b31937c85a"
MAX_APK = 256 * 1024 * 1024


def version_key(version):
    return tuple(map(int, version.split(".")))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Unexpected FiiO redirect.")


def fetch(url, limit, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 R9Updater"})
    with urllib.request.build_opener(NoRedirect).open(request, timeout=timeout) as response:
        data = response.read(limit + 1)
        if response.status != 200 or len(data) > limit:
            raise ValueError("Invalid or oversized FiiO response.")
        return data


def releases(page):
    # FiiO occasionally times out during TLS setup. Retry only a timed-out listing.
    try:
        data = fetch(page, 4 * 1024 * 1024, 12)
    except (socket.timeout, urllib.error.URLError) as exc:
        if not isinstance(getattr(exc, "reason", exc), socket.timeout):
            raise
        print(f"FiiO page timed out. Retrying {page} once...", flush=True)
        data = fetch(page, 4 * 1024 * 1024, 12)
    html = data.decode("utf-8", errors="replace")
    links = re.findall(r"""(?i)\bhref\s*=\s*["']([^"']+)["']""", html)
    matches = [m for link in links if (m := PLAYER_LINK.fullmatch(link))]
    if not matches:
        raise ValueError("No recognized R-series APK links.")
    return [(m[1], m[0]) for m in matches]


def latest_music():
    print("Checking FiiO's English and Chinese player releases...", flush=True)
    candidates = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = {page: pool.submit(releases, page) for page in RELEASE_PAGES}
        for page, result in requests.items():
            try:
                candidates.extend(result.result())
            except (OSError, HTTPException, ValueError) as exc:
                print(f"Warning: could not check {page} ({exc}). Latest release uncertain.")
    if not candidates:
        raise ValueError("No usable Music release page. No updates installed.")
    version, url = max(candidates, key=lambda item: version_key(item[0]))
    if version_key(version) <= version_key(MUSIC.version):
        if version_key(version) < version_key(MUSIC.version):
            print(f"Listings only reach {version}. Using verified {MUSIC.version} as the minimum.")
        return MUSIC
    # The version code and file hash are known only after inspecting the APK.
    return replace(MUSIC, version=version, url=url, code=0, size=0, digest="")


def music_certificate(data, directory):
    # Android APK Signature Scheme v2. Read the single signer's certificate.
    # Android verifies the signature over the actual APK during installation.
    def field(buf):
        size = struct.unpack_from("<I", buf)[0]
        if size > len(buf) - 4:
            raise ValueError("Truncated APK signing field.")
        return buf[4:4 + size], buf[4 + size:]

    size, magic = struct.unpack_from("<Q16s", data, directory - 24)
    start = directory - size - 8
    if magic != b"APK Sig Block 42" or start < 0 or size < 24 or size > 4 * 1024 * 1024:
        raise ValueError("Invalid APK signing block.")
    if struct.unpack_from("<Q", data, start)[0] != size:
        raise ValueError("APK signing block size mismatch.")
    pairs = data[start + 8:directory - 24]
    cert = None
    while pairs:
        length, kind = struct.unpack_from("<QI", pairs)
        if not 4 <= length <= len(pairs) - 8:
            raise ValueError("Invalid APK signing entry.")
        value, pairs = pairs[12:8 + length], pairs[8 + length:]
        if kind == 0x7109871a:
            signers, trailing = field(value)
            signer, other = field(signers)
            if cert is not None or other or trailing:
                raise ValueError("Unexpected APK signers.")
            signed, _ = field(signer)
            _, rest = field(signed)  # content digests
            certificates, _ = field(rest)
            cert, _ = field(certificates)
    if not cert or hashlib.sha256(cert).hexdigest() != MUSIC_CERT:
        raise ValueError("FiiO Music signing certificate mismatch.")


def manifest_fields(xml):
    # Read typed attributes from Android binary XML without an Android SDK.
    kind, pos, total = struct.unpack_from("<HHI", xml)
    if kind != 3 or pos != 8 or total != len(xml) or total >= 1024 * 1024:
        raise ValueError("Invalid Android manifest.")
    fields = {}
    strings = []
    while pos < total:
        kind, header, size = struct.unpack_from("<HHI", xml, pos)
        if not 8 <= header <= size <= total - pos:
            raise ValueError("Invalid Android XML chunk.")
        chunk = xml[pos:pos + size]
        pos += size
        if kind == 1:
            count, _, flags, base = struct.unpack_from("<4I", chunk, 8)
            if strings or count > 65536 or header + 4 * count > base or base > size:
                raise ValueError("Invalid manifest strings.")
            # Decode only the short identifiers used below.
            for i in range(count):
                offset = base + struct.unpack_from("<I", chunk, header + i * 4)[0]
                if flags & 0x100:
                    n = chunk[offset + 1]
                    raw = chunk[offset + 2:offset + 2 + n] if chunk[offset] < 128 and n < 128 else b""
                    strings.append(raw.decode("utf-8"))
                else:
                    n = struct.unpack_from("<H", chunk, offset)[0]
                    raw = chunk[offset + 2:offset + 2 + 2 * n] if n < 128 else b""
                    strings.append(raw.decode("utf-16le"))
        elif kind == 0x102:
            name, first, stride, count = struct.unpack_from("<IHHH", chunk, header + 4)
            tag = strings[name]
            if tag not in ("manifest", "uses-sdk"):
                continue
            if stride < 20 or header + first + stride * count > size or tag in fields:
                raise ValueError("Invalid manifest attributes.")
            fields[tag] = {}
            for i in range(count):
                at = header + first + i * stride
                key, typ, value = struct.unpack_from("<I7xBI", chunk, at + 4)
                key = strings[key]
                if key in fields[tag]:
                    raise ValueError("Duplicate manifest attribute.")
                fields[tag][key] = strings[value] if typ == 3 else value
    return fields["manifest"], fields["uses-sdk"]


def inspect_music(data, app):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as apk:
            music_certificate(data, apk.start_dir)
            if apk.namelist().count("AndroidManifest.xml") != 1:
                raise ValueError("Expected one APK manifest.")
            with apk.open("AndroidManifest.xml") as manifest:
                root, sdk = manifest_fields(manifest.read(1024 * 1024))
        code = root["versionCode"]
        if (root["package"] != MUSIC.package or root["versionName"] != app.version
                or root.get("versionCodeMajor", 0) or "split" in root
                or not 0 < code < 2**31 or sdk["minSdkVersion"] > 31
                or sdk.get("maxSdkVersion", 31) < 31 or (app.code and code != app.code)):
            raise ValueError("Wrong Music package, version, or Android compatibility.")
    except (KeyError, IndexError, TypeError, struct.error, zipfile.BadZipFile, RuntimeError, zlib.error) as exc:
        raise ValueError("Cannot validate the FiiO Music APK.") from exc
    return replace(app, code=code, size=len(data), digest=hashlib.sha256(data).hexdigest())


def check(data, size, digest):
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("File size or SHA-256 mismatch. Check for a newer updater.")


def download(app, folder):
    part = app.source
    print(f"Downloading {app.name} {app.version} from FiiO...", flush=True)
    if part:
        request = urllib.request.Request(part.archive)
        request.add_header("Range", f"bytes={part.first}-{part.last}")
        size = part.last - part.first + 1
        with urllib.request.urlopen(request, timeout=90) as response:
            expected = f"bytes {part.first}-{part.last}/{part.archive_size}"
            if (not response.geturl().startswith("https://") or response.status != 206
                    or response.headers.get("Content-Range") != expected):
                raise ValueError("FiiO did not return the expected firmware range.")
            data = response.read(size + 1)
        check(data, size, part.digest)
        data = lzma.decompress(data)[part.offset:part.offset + app.size]
    else:
        data = fetch(app.url, app.size or MAX_APK, 90)
    if app.digest:
        check(data, app.size, app.digest)
    apk = folder / (app.package + ".apk")
    apk.write_bytes(data)
    return apk


TOOLS = {
    "darwin": ("darwin", "1820078db90bf21628d257ff052528af1c61bb48f754b3555648f5652fa35d78"),
    "linux": ("linux", "acfdcccb123a8718c46c46c059b2f621140194e5ec1ac9d81715be3d6ab6cd0a"),
    "win32": ("win", "2975a3eac0b19182748d64195375ad056986561d994fffbdc64332a516300bb9"),
}


def download_tools(folder, platform):
    if platform not in TOOLS:
        raise ValueError("Unsupported computer. See the Platform Tools instructions in README.md.")
    host, digest = TOOLS[platform]
    url = f"https://dl.google.com/android/repository/platform-tools_r35.0.2-{host}.zip"
    print("Google Platform Tools let the computer talk to your R9 over USB.")
    print("Review Google's SDK terms at https://developer.android.com/studio/terms")
    print(f"Download Platform Tools 35.0.2 into {folder}?")
    if input("If you accept the terms, type Y and press Enter, or Enter alone to cancel: ").strip().lower() != "y":
        raise ValueError("Download cancelled. No apps were changed.")
    print("Downloading from Google and checking SHA-256...", flush=True)
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".r9-tools-") as temp:
        archive = Path(temp) / "tools.zip"
        with urllib.request.urlopen(url, timeout=60) as response:
            if response.status != 200 or not response.geturl().startswith("https://"):
                raise ValueError("Google download failed. See README.md for manual setup.")
            data = response.read(32 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Platform Tools checksum mismatch. Nothing extracted. See README.md.")
        archive.write_bytes(data)
        with zipfile.ZipFile(archive) as package:
            package.extractall(temp)
        staged = Path(temp) / "platform-tools"
        for tool in ("adb", "fastboot"):
            binary = staged / (tool + ".exe" if host == "win" else tool)
            if not binary.is_file():
                raise ValueError("Google archive missing " + tool)
            if host != "win":
                binary.chmod(0o755)
        if folder.exists():
            raise ValueError(f"Folder already exists. Check {folder} before retrying.")
        staged.rename(folder)


@lru_cache(maxsize=1)
def find_adb():
    name = "adb.exe" if sys.platform == "win32" else "adb"
    local = ROOT / "platform-tools"
    home = Path.home()
    folders = [local]
    for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(key):
            folders.append(Path(os.environ[key]) / "platform-tools")
    folders.extend([home / "Library/Android/sdk/platform-tools", home / "Android/Sdk/platform-tools",
                    Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local")) / "Android/Sdk/platform-tools"])
    for folder in folders:
        if (folder / name).is_file() and os.access(folder / name, os.X_OK):
            return str(folder / name)
    path = shutil.which(name)
    if path:
        return path
    if local.exists():
        raise ValueError(f"Incomplete Platform Tools folder at {local}. Move it aside and reopen the updater.")
    try:
        download_tools(local, sys.platform)
    except (OSError, HTTPException, zipfile.BadZipFile) as exc:
        raise ValueError(f"Could not set up Platform Tools. Check your connection and folder permissions. "
                         f"See manual setup in README.md. {exc}") from exc
    return str(local / name)


def adb(*args):
    result = subprocess.run([find_adb(), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            errors="replace", timeout=180 if "install" in args else 20)
    if result.returncode:
        reason = re.search(r"INSTALL_[A-Z_]+", result.stderr + result.stdout)
        raise ValueError(reason.group() if reason else "ADB failed. Check USB, authorization and storage.")
    return result.stdout.strip()


def shell(serial, *args):
    return adb("-s", serial, "shell", *args)


def inspect_device(expected=None):
    rows = [line.split() for line in adb("devices").splitlines()[1:] if line.strip()]
    if not rows:
        raise ValueError("No R9 detected. Check the rear USB-C data cable and enable USB debugging. Reopen the updater.")
    if len(rows) != 1:
        raise ValueError("Disconnect other Android devices and close emulators, then reopen the updater.")
    if rows[0][1:] == ["unauthorized"]:
        raise ValueError("Unlock the R9, tap Allow on the USB debugging prompt and reopen the updater.")
    if rows[0][1:] != ["device"]:
        raise ValueError("Android device offline or USB access denied. Reconnect the cable and check USB drivers.")
    serial = rows[0][0]
    if (expected and serial != expected) or adb("-d", "get-serialno") != serial:
        raise ValueError("Expected the same USB device throughout.")
    for key, value in (("ro.product.model", "FiiO R9"), ("ro.build.version.release", "12"),
                       ("ro.build.version.incremental", BUILD), ("sys.boot_completed", "1")):
        if shell(serial, "getprop", key) != value:
            raise ValueError("Requires a fully booted FiiO R9 running the November 5 Android 12 beta.")
    slot = shell(serial, "getprop", "ro.boot.slot_suffix")
    status = shell(serial, "timeout 2 update_engine_client --follow 2>&1 | head -1")
    if slot not in ("_a", "_b") or not re.search(r"\bUPDATE_STATUS_IDLE\b", status):
        raise ValueError("Unknown slot or updater busy. Wait until the firmware update is complete.")
    return serial, slot


def installed(serial, app):
    raw = shell(serial, "pm", "list", "packages", "--show-versioncode", "--user", "0", app.package)
    match = re.fullmatch(r"package:" + re.escape(app.package) + r"\s+versionCode:(\d+)", raw)
    if not raw:
        return None
    if not match:
        raise ValueError(f"Cannot confirm the existing {app.name} installation.")
    return int(match[1])


def update(serial, slot, selected, versions):
    for single in (EQ, MARKET):
        if single in selected and len(selected) != 1:
            raise ValueError(f"{single.name} must be selected separately.")
    for app in selected:
        if versions[app] is None:
            raise ValueError(f"{app.name} is missing. Choose only installed apps.")
    pending = []
    for app in selected:
        target = latest_music() if app == MUSIC else app
        if target.code and versions[app] >= target.code:
            print(f"{app.name}: build {versions[app]} already meets or exceeds {target.version} "
                  f"(build {target.code}).")
        else:
            pending.append(target)
    if not pending:
        print("No newer build found in the checked releases.")
        return
    print("Selected:", ", ".join(f"{a.name} {a.version}" for a in pending))
    confirmation = "INSTALL"
    if EQ in pending:
        print("WARNING - INSTALL AT YOUR OWN RISK")
        print("Google Play Protect blocked Equalizer 2.0 as potentially harmful on our R9.")
        print("The APK came from FiiO firmware 1.0.6 and its signature matched the beta app.")
        print("The reason for the detection is unknown. A matching signature does not prove safety.")
        print("The author accepts no responsibility for damage, data loss or security issues.")
        print("Keep Play Protect enabled. If unsure, press Enter to cancel.")
        print("If Play Protect blocks Equalizer on the R9, tap Got it to keep your version.")
        print("If you accept the risk, choose More details > Install anyway on the R9.")
        print("If that option is missing, stop. The updater never chooses for you.")
        print("A later scan on our R9 found no harmful apps. Your result may differ.")
        confirmation = "INSTALL EQ"
    if MARKET in pending:
        print("EXPERIMENTAL - Google Play Protect flagged Applications (FiiO Market) as potentially harmful.")
        print("This JM21 1.1.5 APK matches the R9 Market signer. The reason for the warning is unknown.")
        print("It can see all installed apps and download without notifications.")
        print("Keep Play Protect enabled. Press Enter to cancel if unsure. Review any warning on the R9.")
        print("The updater never confirms device prompts or retries a blocked installation.")
        confirmation = "INSTALL MARKET"
    if any(a.package == MUSIC.package for a in pending):
        print("Music is optional. FiiO warns of incomplete player compatibility.")
    print("Back up presets and settings first. Older apps may not read upgraded data.")
    if input(f"Type {confirmation} to download and install, or Enter to cancel: ").strip() != confirmation:
        print("Cancelled.")
        return
    with tempfile.TemporaryDirectory(prefix="r9-apps-") as temp:
        files = []
        for app in pending:
            path = download(app, Path(temp))
            original = MUSIC if app.package == MUSIC.package else app
            current = versions[original]
            if original == MUSIC:
                app = inspect_music(path.read_bytes(), app)
                if app.code <= current:
                    print(f"Skipping Music build {app.code}. Already installed build {current}.")
                    continue
                print(f"Music {app.version} (build {app.code}) matches the R9 signing certificate.")
            files.append((app, path, current))
        for app, path, current in files:
            if inspect_device(serial) != (serial, slot) or installed(serial, app) != current:
                raise ValueError("Device or installed version changed. Check the R9 before continuing.")
            check(path.read_bytes(), app.size, app.digest)
            print(f"Installing {app.name}...", flush=True)
            try:
                expected = ("--pkg", app.package) if app.package in (MUSIC.package, MARKET.package) else ()
                result = adb("-s", serial, "install", "-r", *expected, str(path))
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                raise ValueError(f"{app.name} installation interrupted. Check its version on the R9. {exc}") from exc
            if "Success" not in result.splitlines() or installed(serial, app) != app.code:
                raise ValueError(f"Could not verify {app.name}. Check its version on the R9.")
            print(f"Verified {app.name} {app.version}.")
            if app in (EQ, MARKET):
                print("On the R9, open Play Store > profile icon > Play Protect > Scan and review the result.")
    print("Open each updated app on the R9 and follow the README checks.")


VOLUME_MODES = {"1": "Standard dial", "2": "Side slider", "3": "Full-screen dial (hidden)"}


def read_volume_mode(serial):
    raw = shell(serial, "settings", "--user", "0", "get", "system", "volume_display_mode")
    # Stock SystemUI defaults to zero when the preference has never been saved.
    if raw not in ("null", "0", "1", "2"):
        raise ValueError("Unknown volume display setting. No further changes made.")
    return raw


def select_volume_mode(serial, slot):
    if shell(serial, "am", "get-current-user") != "0":
        raise ValueError("Switch to the R9 owner profile to change the volume panel.")
    original = read_volume_mode(serial)
    current = "1" if original == "null" else str(int(original) + 1)
    print(f"Current volume display: Mode {current} - {VOLUME_MODES[current]}")
    for number, label in VOLUME_MODES.items():
        print(f"{number}. {label}")
    print("Only the display setting changes. Pause playback and disconnect headphones before testing.")
    choice = input("Choose 1, 2 or 3 to save, or press Enter or 0 to cancel: ").strip()
    if choice in ("", "0"):
        print("Cancelled.")
        return
    if choice not in VOLUME_MODES:
        raise ValueError("Invalid display mode.")
    if choice == current:
        print(f"Mode {current} is already selected. Nothing changed.")
        return
    if (inspect_device(serial) != (serial, slot) or shell(serial, "am", "get-current-user") != "0"
            or read_volume_mode(serial) != original):
        raise ValueError("Device, profile or display setting changed. Reopen the updater.")
    value = str(int(choice) - 1)
    shell(serial, "settings", "--user", "0", "put", "system", "volume_display_mode", value)
    if read_volume_mode(serial) != value:
        raise ValueError("Could not verify the saved display mode. Check option 6 before retrying.")
    print(f"Verified Mode {choice} - {VOLUME_MODES[choice]}. The next volume panel will use it.")
    print(f"To switch back, choose option 6 and then Mode {current}.")


def main():
    print("R9 app updates and volume display | Experimental | No firmware or slot changes", flush=True)
    serial, slot = inspect_device()
    print(f"FiiO R9 | Android 12 beta | slot {slot[1].upper()}")
    versions = {a: installed(serial, a) for a in APPS}
    choices = {"1": (EQ,), "2": (CAST,), "3": (MUSIC,), "4": (CAST, MUSIC), "5": (MARKET,)}
    for number, apps in choices.items():
        if len(apps) > 1:
            print(f"{number}. Cast and Music only (no Equalizer or Market)")
            continue
        app = apps[0]
        code = versions[app]
        if code is None:
            print(f"{number}. {app.name} - missing, unavailable")
            continue
        beta_code, beta_version = BETA_VERSIONS[app]
        current = beta_version if code == beta_code else f"build {code}"
        if code == app.code:
            current = app.version
        state = "current or newer" if code >= app.code else f"available {app.version}"
        if app == MUSIC:
            state = "check FiiO for the newest player release"
        warning = " [EXPERIMENTAL - Play Protect warning]" if app in (EQ, MARKET) else ""
        print(f"{number}. {app.name} ({current}) - {state}{warning}")
    print("6. Volume display mode (stock panels)")
    print("0. Exit")
    choice = input("Choose a number, or press Enter to exit: ").strip()
    if choice in ("", "0"):
        return
    if choice == "6":
        select_volume_mode(serial, slot)
        return
    if choice not in choices:
        raise ValueError("Invalid selection.")
    update(serial, slot, choices[choice], versions)


if __name__ == "__main__":
    try:
        if sys.version_info < (3, 9):
            raise ValueError("Use Python 3.9 or later.")
        main()
    except (OSError, zipfile.BadZipFile, HTTPException, ValueError, EOFError, KeyboardInterrupt, subprocess.SubprocessError, lzma.LZMAError) as exc:
        print(f"Stopped. {exc or 'Cancelled.'}", file=sys.stderr)
        sys.exit(1)
