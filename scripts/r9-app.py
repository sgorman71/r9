"""Generate only the candidate APK manifest; preserve the production manifest."""
import argparse
import copy
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

ANDROID = "http://schemas.android.com/apk/res/android"
A = "{" + ANDROID + "}"
PACKAGE = "io.github.sgorman71.rgblab"
PERMISSION = "android.permission.FOREGROUND_SERVICE_SPECIAL_USE"


def manifest(source):
    ET.register_namespace("android", ANDROID)
    root = ET.fromstring(source)
    if root.get("package") != PACKAGE:
        raise ValueError("unexpected RGB Lab package")
    permissions = [e.get(A + "name") for e in root.findall("uses-permission")]
    if sorted(permissions) != ["android.permission.FOREGROUND_SERVICE",
                               "android.permission.RECEIVE_BOOT_COMPLETED"]:
        raise ValueError("production permissions changed; review before building candidate")
    monitor = root.find("application/service[@" + A + "name='.Monitor']")
    if monitor is None or monitor.get(A + "exported") != "false":
        raise ValueError("missing private monitoring service")
    monitor.set(A + "foregroundServiceType", "specialUse")
    ET.SubElement(monitor, "property", {A + "name": "android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE",
                  A + "value": "User-enabled album-art lighting on the FiiO R9; no audio playback or recording"})
    ET.SubElement(root, "uses-permission", {A + "name": PERMISSION})
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def normalize_apk(source, output):
    """Normalize unsigned ZIP timestamps before alignment and signing, never after."""
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(output, "x") as dst:
        if len(src.namelist()) != len(set(src.namelist())):
            raise ValueError("duplicate APK ZIP entries")
        for item in src.infolist():
            entry = copy.copy(item)
            entry.date_time = (2023, 12, 5, 0, 0, 0)
            # APK ZIP extras from these build tools are alignment padding. zipalign
            # regenerates it afterward. Do not carry variable timestamp extras.
            entry.extra = b""
            dst.writestr(entry, src.read(item))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--normalize-apk", action="store_true")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.normalize_apk:
        normalize_apk(args.source, args.output)
    else:
        with args.output.open("xb") as stream:
            stream.write(manifest(args.source.read_bytes()))
