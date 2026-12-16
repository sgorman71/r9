"""Optional updates for the November 2024 FiiO R9 Android 12 beta."""
import hashlib
import lzma
from http.client import HTTPException
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = "https://r9pack.fiio.net/beta/R9-update-1.0.6.zip"
MUSIC_URL = "https://fiio-file.fiio.net/FiiOMusicAndroidM3.3.6.apk"
BUILD = "eng.FiiO.20241105.121144"


@dataclass(frozen=True)
class Slice:
    first: int
    last: int  # inclusive byte offset in the full 1.0.6 ZIP
    digest: str
    offset: int  # APK start within the concatenated, decompressed XZ blocks


@dataclass(frozen=True)
class App:
    name: str
    package: str
    version: str
    code: int
    size: int
    digest: str
    source: Slice = None


EQ = App("Equalizer", "com.fiio.fiioeq", "2.0", 7, 5825703,
         "1ac8518beec382ea18500e7684da3781665b4e80a178f88c7f0abae6c46f297a",
         Slice(151792176, 158489975,
               "9c0155748d3498d6cff0f60fd78cfb1c08dff54638ff716d7e0de2df937ee6d2", 1466368))
CAST = App("FiiO Cast", "com.fiio.scrcpy", "1.9.0", 9, 12453241,
           "298c6aef3f692142e9948d1be2f2200b0bc58e21c46f091135d20be5202c0c11",
           Slice(144482848, 150071055,
                 "4b7deb211229322780ad93eb9a7743e8d5eabf83a34013ff5c822c120ee62fa4", 2043904))
MUSIC = App("FiiO Music", "com.fiio.music", "3.3.6", 120, 126969016,
            "3145981e40181a32e4a5377bb4dd8465d329c474514f7286a95dc47ecbb031e3")
APPS = (EQ, CAST, MUSIC)
BETA_VERSIONS = {EQ: (3, "1.2"), CAST: (2, "1.2"), MUSIC: (94, "3.2.3")}


def check(data, size, digest):
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("File size or SHA-256 mismatch. Check for a newer updater.")


def download(app, folder):
    part = app.source
    request = urllib.request.Request(FIRMWARE if part else MUSIC_URL)
    size = app.size
    if part:
        request.add_header("Range", f"bytes={part.first}-{part.last}")
        size = part.last - part.first + 1
    print(f"Downloading {app.name} {app.version} from FiiO...", flush=True)
    with urllib.request.urlopen(request, timeout=90) as response:
        if not response.geturl().startswith("https://"):
            raise ValueError("Expected an HTTPS download.")
        if part:
            expected = f"bytes {part.first}-{part.last}/1061732679"
            if response.status != 206 or response.headers.get("Content-Range") != expected:
                raise ValueError("FiiO did not return the expected firmware range.")
        elif response.status != 200:
            raise ValueError("Expected a complete Music APK.")
        data = response.read(size + 1)
    if part:
        check(data, size, part.digest)
        data = lzma.decompress(data)[part.offset:part.offset + app.size]
    check(data, app.size, app.digest)
    apk = folder / (app.package + ".apk")
    apk.write_bytes(data)
    return apk


def find_adb():
    name = "adb.exe" if sys.platform == "win32" else "adb"
    local = ROOT / "platform-tools" / name
    if local.is_file():
        return str(local)
    path = shutil.which(name)
    if not path:
        raise ValueError("Place Google's platform-tools folder beside update.sh. See README.md.")
    return path


def adb(*args):
    result = subprocess.run([find_adb(), *args], capture_output=True, text=True,
                            errors="replace", timeout=180 if "install" in args else 20)
    if result.returncode:
        reason = re.search(r"INSTALL_[A-Z_]+", result.stderr + result.stdout)
        raise ValueError(reason.group() if reason else "ADB failed. Check USB, authorization and storage.")
    return result.stdout.strip()


def shell(serial, *args):
    return adb("-s", serial, "shell", *args)


def inspect_device(expected=None):
    rows = [line.split() for line in adb("devices").splitlines()[1:] if line.strip()]
    if len(rows) != 1 or rows[0][1:] != ["device"]:
        raise ValueError("Connect one R9, unlock it and allow USB debugging. Disconnect other Android devices.")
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
    if EQ in selected and len(selected) != 1:
        raise ValueError("Equalizer must be selected separately.")
    for app in selected:
        if versions[app] is None:
            raise ValueError(f"{app.name} is missing. Choose only installed apps.")
    pending = [app for app in selected if versions[app] < app.code]
    if not pending:
        print("All selected apps are already current or newer.")
        return
    print("Selected:", ", ".join(f"{a.name} {a.version}" for a in pending))
    confirmation = "INSTALL"
    if EQ in pending:
        print("WARNING - INSTALL AT YOUR OWN RISK")
        print("Google Play Protect blocked Equalizer 2.0 as potentially harmful on our R9.")
        print("The APK came from FiiO firmware 1.0.6 and its signature matched the beta app.")
        print("The reason for the detection is unknown. A matching signature does not prove safety.")
        print("The author accepts no responsibility for damage, data loss or security issues.")
        print("We recommend keeping your current Equalizer. If Play Protect blocks the update, stop.")
        confirmation = "INSTALL EQ"
    if MUSIC in pending:
        print("Music is optional. FiiO warns of incomplete player compatibility.")
    print("Back up presets and settings first. Older apps may not read upgraded data.")
    if input(f"Type {confirmation} to download and install, or Enter to cancel: ").strip() != confirmation:
        print("Cancelled.")
        return
    with tempfile.TemporaryDirectory(prefix="r9-apps-") as temp:
        files = {a: download(a, Path(temp)) for a in pending}
        for app, path in files.items():
            if inspect_device(serial) != (serial, slot) or installed(serial, app) != versions[app]:
                raise ValueError("Device or installed version changed. Check the R9 before continuing.")
            check(path.read_bytes(), app.size, app.digest)
            print(f"Installing {app.name}...", flush=True)
            result = adb("-s", serial, "install", "-r", str(path))
            if "Success" not in result.splitlines() or installed(serial, app) != app.code:
                raise ValueError(f"Could not verify {app.name}. Check its version on the R9.")
            print(f"Verified {app.name} {app.version}.")
    print("Open each updated app on the R9 and follow the README checks.")


def main():
    print("R9 app updates | Experimental | No firmware or slot changes")
    serial, slot = inspect_device()
    print(f"FiiO R9 | Android 12 beta | slot {slot[1].upper()}")
    versions = {a: installed(serial, a) for a in APPS}
    for number, app in enumerate(APPS, 1):
        code = versions[app]
        if code is None:
            print(f"{number}. {app.name} - missing, unavailable")
            continue
        beta_code, beta_version = BETA_VERSIONS[app]
        current = beta_version if code == beta_code else f"build {code}"
        if code == app.code:
            current = app.version
        state = "current or newer" if code >= app.code else f"available {app.version}"
        warning = " [EXPERIMENTAL - Play Protect warning]" if app == EQ else ""
        print(f"{number}. {app.name} ({current}) - {state}{warning}")
    print("4. Cast and Music only (no Equalizer)\n0. Exit")
    choice = input("Choose a number, or press Enter to exit: ").strip()
    if choice in ("", "0"):
        return
    choices = {"1": (EQ,), "2": (CAST,), "3": (MUSIC,), "4": (CAST, MUSIC)}
    if choice not in choices:
        raise ValueError("Invalid selection.")
    update(serial, slot, choices[choice], versions)


if __name__ == "__main__":
    try:
        if sys.version_info < (3, 9):
            raise ValueError("Use Python 3.9 or later.")
        main()
    except (OSError, HTTPException, ValueError, EOFError, KeyboardInterrupt, subprocess.SubprocessError, lzma.LZMAError) as exc:
        print(f"Stopped. {exc} Check installed versions. Earlier successful updates remain in place.", file=sys.stderr)
        sys.exit(1)
