"""Offline only. Stage private R9 files for debugfs and verify the resulting ext4 trees."""
import argparse
import hashlib
import json
import mmap
import re
import runpy
import subprocess
import tarfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = runpy.run_path(str(HERE / "r9-partitions.py"))
Ext4 = P["M"]["Ext4"]
PARTS = {"system": (1184, "/system"), "system_ext": (1344, "")}
APPS = {
    "GmsCore": ("system", "com.google.android.gms", 98,
                "dfca71b10a2d5c99a36fb7b15436f2e6b529a439caf500aa7ff855bfa1aaa0a8"),
    "GoogleServicesFramework": ("system_ext", "com.google.android.gsf", 18,
                                "e12c09b9af8e97397b68a464ea5613033c0404471d5c8259906f24c4aaed8783"),
    "Phonesky": ("system_ext", "com.android.vending", 35,
                 "a11f673c924a5900672793ec631408d0a8b0f50191cc22208da6bd5202e8bdf1"),
}
# GSF and Play services share a UID. Review their effective permissions together.
ALLOW = {
    "GmsCore": "MANAGE_USERS READ_PRIVILEGED_PHONE_STATE LOCATION_HARDWARE "
               "OBSERVE_GRANT_REVOKE_PERMISSIONS CHANGE_DEVICE_IDLE_TEMP_WHITELIST INTERACT_ACROSS_USERS "
               "START_ACTIVITIES_FROM_BACKGROUND UPDATE_DEVICE_STATS WRITE_GSERVICES",
    "GoogleServicesFramework": "MANAGE_USERS INTERACT_ACROSS_USERS UPDATE_DEVICE_STATS WRITE_GSERVICES",
    "Phonesky": "MANAGE_USERS INSTALL_PACKAGES com.android.permission.USE_INSTALLER_V2 GET_ACCOUNTS_PRIVILEGED "
                "CHANGE_DEVICE_IDLE_TEMP_WHITELIST START_ACTIVITIES_FROM_BACKGROUND "
                "INTERACT_ACROSS_USERS UPDATE_DEVICE_STATS ALLOCATE_AGGRESSIVE",
}
LABEL = b"u:object_r:system_file:s0\0"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path, digest):
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == digest, path.name)


def policy(name, requests, listed):
    _, package, count, _ = APPS[name]
    grants = {item if "." in item else "android.permission." + item for item in ALLOW[name].split()}
    require(len(requests) == count and grants <= requests <= listed, package)
    node = ET.Element("privapp-permissions", package=package)
    for permission in sorted(requests):
        ET.SubElement(node, "permission" if permission in grants else "deny-permission", name=permission)
    return node


def changes(base, permissions, tool):
    pin(tool, "729a6a8deba828992c50cb448d4ef3947003ec5a0d1deead7534897c8fc3486f")
    pin(permissions, "d7ba31572145e7b1a2761b9c7207479212e010d3c6e0c44411eeef1dce395c50")
    priv = set(json.loads(permissions.read_text()))
    play = base / "play"
    pin(play / "release.zip", "6e1c3616862ce5b33e2b96074f86ae846eb1351a26a980e1ed140f8a7e7a4fd6")
    with zipfile.ZipFile(play / "release.zip") as z:
        sources = [ET.fromstring(z.read(n)) for n in z.namelist()
                   if "privapp-" in n and n.endswith(".xml")]
    result = {part: {} for part in PARTS}
    roots = {part: ET.Element("permissions") for part in PARTS}
    for name, (part, package, _, digest) in APPS.items():
        apk = play / (name + ".apk")
        pin(apk, digest)
        text = subprocess.check_output([tool, "dump", "permissions", apk],
                                       text=True, stderr=subprocess.DEVNULL)
        requests = set(re.findall(r"uses-permission[^:]*: name='([^']+)'", text)) & priv
        listed = {p.get("name") for xml in sources for p in
                  xml.findall(f"privapp-permissions[@package='{package}']/permission")}
        roots[part].append(policy(name, requests, listed))
        dest = PARTS[part][1] + "/priv-app/" + name
        result[part][dest] = None
        result[part][dest + "/" + apk.name] = apk.read_bytes()
    for part, (_, prefix) in PARTS.items():
        ET.indent(roots[part])
        result[part][prefix + "/etc/permissions/privapp-permissions-r9-google.xml"] = ET.tostring(roots[part])
    return result


def tree(image):
    with image.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        fs = Ext4(data)
        return {name: (meta, None if meta[0] >> 12 == 4 else hashlib.sha256(fs.content(i)).digest())
                for name, meta, i in P["entries"](fs)}


def expected(original, additions):
    result = original.copy()
    for path, data in additions.items():
        require(path not in result and path.rsplit("/", 1)[0] in result, path)
        meta = (0o40755 if data is None else 0o100644, 0, 0, {"selinux": LABEL})
        result[path] = (meta, None if data is None else hashlib.sha256(data).digest())
    return result


def stage(work, part, additions):
    lines = ["set_current_time 1701734400"]
    for i, (path, data) in enumerate(additions.items()):
        if data is None:
            lines.append("mkdir " + path)
        else:
            src = part + str(i)
            (work / src).write_bytes(data)
            lines.append(f"write {src} {path}")
        mode = "040755" if data is None else "0100644"
        for key, value in (("mode", mode), ("uid", 0), ("gid", 0)):
            lines.append(f"set_inode_field {path} {key} {value}")
        lines.append(f"ea_set -f label {path} security.selinux")
    (work / (part + ".cmd")).write_text("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("stage", "verify"))
    for arg in ("base", "permissions", "aapt2", "out"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    manifest = args.base / "verified-inputs.json"
    pin(manifest, "45653d6047daae631413eef655ee174068f0534589ba011557aa40e602d487bb")
    pins = json.loads(manifest.read_text())
    files = changes(args.base, args.permissions, args.aapt2.resolve())
    work = args.out / "payload"
    if args.action == "stage":
        args.out.mkdir(mode=0o700)
        work.mkdir(mode=0o700)
        (work / "label").write_bytes(LABEL)
    for part, (mib, _) in PARTS.items():
        original = args.base / (part + ".img")
        pin(original, pins[part]["sha256"])
        wanted = expected(tree(original), files[part])
        raw = args.out / (part + ".raw")
        if args.action == "stage":
            with original.open("rb") as src, raw.open("xb") as dst:
                for _ in range(mib):
                    require(dst.write(src.read(1 << 20)) == 1 << 20, "short read")
            stage(work, part, files[part])
        else:
            require(raw.stat().st_size == mib << 20 and tree(raw) == wanted, part)
        print(args.action, part, len(wanted), "entries including", len(files[part]), "additions")
    if args.action == "stage":
        with tarfile.open(args.out / "payload.tar", "x") as archive:
            for path in sorted(work.iterdir()):
                archive.add(path, arcname=path.name)


if __name__ == "__main__":
    main()
