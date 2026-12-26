"""Optional M5.1 ROM edits and private staging from pinned M4. No guest emulation overrides."""
import argparse
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
P = runpy.run_path(str(SCRIPTS / "r9-partitions.py"))
SVC = runpy.run_path(str(SCRIPTS / "r9-services.py"))
require = P["require"]
RC = "/vendor/etc/init/hw/init.fiio.common.rc"
POLICY = "/vendor/etc/selinux/vendor_sepolicy.cil"
VENDOR = "/vendor/etc/selinux/vendor_property_contexts"
PLAT = "/system/etc/selinux/plat_property_contexts"
LABELS = "/vendor/etc/selinux/vendor_file_contexts"
PROBE = "/vendor/bin/r9-factory-probe"
NUM = "/system/bin/numservice.sh"
DAEMON = "/vendor/bin/r9-cd-events"
CD = {path: name for name, path in SVC["CD_PATHS"].items()}
EDITS = {RC, POLICY, VENDOR, PLAT, LABELS, PROBE, NUM, *CD}
DAEMON_META = (0o100755, 0, 2000, {"selinux": b"u:object_r:r9_cd_events_exec:s0\0"})
APK_HASH = "2704b852a68bb081c9d9ded77a8167a6097c125ed6e35e7ece1962337a70d9f4"


def compile_events(tools, libc):
    P["verified"](libc, "711c6ebf1330f991d45eccd2c5b44b02eaa04ea5b2590bec08c7ed97c0ab3785")
    for line in (SCRIPTS / "framework-guest/compiler.sha256").read_text().splitlines():
        digest, name = line.split()
        P["verified"]((tools / name).resolve(), digest)
    env = dict(os.environ, PATH=str(tools / "usr/bin") + ":" + os.environ["PATH"],
               LD_LIBRARY_PATH=str(tools / "usr/lib/x86_64-linux-gnu"))
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "events"
        subprocess.run([tools / "usr/bin/clang-19", "--target=aarch64-linux-android31",
                        "-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-nostdlib",
                        "-fuse-ld=lld-19", "-fPIE", "-pie", "-Wl,-z,defs,-z,now",
                        "-Wl,--dynamic-linker=/system/bin/linker64", HERE / "events.c",
                        libc, "-o", out], env=env, check=True)
        return out.read_bytes()


def init_rc(text):
    # Retain the original services. Omit property actions without a reviewed
    # producer, especially shutdown charger, reset and the mixed perf selector.
    pattern = r"^on property:((?:fiio[.]|persist[.](?:gesture|fiio)[.])[\w.]+)=[^\n]*\n(?:[ \t]+[^\n]*\n)*"
    names = re.findall(pattern, text, re.M)
    require(len(names) == 21 and len(set(names)) == 15, "unexpected FiiO trigger set")
    text = re.sub(pattern, lambda m: m[0] if m[1] == "fiio.output.logs" else "", text, flags=re.M)
    # The same raw partition chmod also appears unconditionally in on boot.
    raw = "    chmod 0666 /dev/block/mmcblk0p1\n"
    require(text.count(raw) == 1, "unexpected block-device rule")
    text = text.replace(raw, "")
    service = "service numservice /system/bin/numservice.sh\n"
    require(text.count(service) == 1, "missing inventory consumer")
    return text.replace(service, service + "    disabled\n") + """
on property:vendor.fiio.check.ready=1
    start numservice

service r9_cd_events /vendor/bin/r9-cd-events
    class main
    user system
    group system
    seclabel u:r:r9_cd_events:s0
    disabled

on property:sys.boot_completed=1
    start r9_cd_events

on property:vendor.fiio.cd.mask=* && property:sys.boot_completed=1
    start usbout_ctrl
    start usbin_ctrl
"""


def disc(name):
    # Only report sg slots that the trusted source identified as USB CD-ROMs.
    script = SVC["scripts"]()[name]
    guard = """eligible() {
    mask=$(/system/bin/getprop vendor.fiio.cd.mask)
    case "$mask" in [0-7]) ;; *) exit 1 ;; esac
    [ "$((mask & (1 << ${id#sg})))" -ne 0 ] && [ -c "$node" ]
}
"""
    return (script.replace("notify() {", guard + "notify() {")
            .replace('[ "$state" = idle ] && [ -c "$node" ]', '[ "$state" = idle ] && eligible')
            .replace('[ ! -c "$node" ]', '! eligible'))


def edit(path, data):
    if path == RC:
        return init_rc(data.decode()).encode()
    if path == POLICY:
        return data + b"\n" + (HERE / "properties.cil").read_bytes()
    if path == LABELS:
        return data + b"\n/vendor/bin/r9-cd-events u:object_r:r9_cd_events_exec:s0\n"
    if path in (VENDOR, PLAT):
        if path == VENDOR:
            entries = {f"vendor.fiio.check.{key}": ("r9_inventory_prop", "bool")
                       for key in ("sn", "wifi", "bt", "nb", "ready")}
            entries["vendor.fiio.cd.mask"] = ("r9_cd_mask_prop", "enum 0 1 2 3 4 5 6 7")
        else:
            entries = {f"pensir.check.file.{key}": ("r9_check_prop", "bool")
                       for key in ("sn", "wifi", "bt", "nb")}
            entries["fiio.output.logs"] = ("r9_log_switch_prop", "enum 0 1")
        existing = {line.split()[0] for line in data.decode().splitlines() if line.strip()}
        require(not existing.intersection(entries), "duplicate property")
        return data + b"\n" + "".join(f"{key} u:object_r:{label}:s0 exact {kind}\n"
                                      for key, (label, kind) in entries.items()).encode()
    if path == PROBE:
        require(data == SVC["PROBE"].encode(), "unexpected factory probe")
        return (data + b"\n" + (SCRIPTS / "framework-guest/inventory.sh").read_bytes()
                + b"\n/vendor/bin/setprop vendor.fiio.check.ready 1\n")
    if path == NUM:
        return (HERE / "inventory.sh").read_bytes()
    name = CD[path]
    require(data == SVC["scripts"]()[name].encode(), "unexpected CD control")
    return disc(name).encode()


def apply(part, add, populate, binary):
    pending = {path for path in EDITS if path.startswith("/" + part + "/")}

    def transform(name, meta, data=None):
        path = name if part == "system" else "/vendor" + name
        if path in pending:
            data = edit(path, data)
            pending.remove(path)
        add(name, meta, data)

    populate(transform)
    require(not pending, f"missing ROM inputs {pending}")
    if part == "vendor":
        add(DAEMON.removeprefix("/vendor"), DAEMON_META, binary)


def stage(inventory, m4, tools, libc, out):
    music = runpy.run_path(str(SCRIPTS / "r9-music.py"))
    pins = P["verified"](m4 / "SHA256SUMS", music["INDEX"])
    binary = compile_events(tools, libc)
    out.mkdir(mode=0o700)
    files = {}

    def digest(data):
        return hashlib.sha256(data).hexdigest()

    for line in pins.read_text().splitlines():
        sha, filename = line.split()
        image = P["verified"](m4 / filename, sha)
        part = image.stem
        if part not in ("system", "vendor"):
            continue

        def collect(name, meta, data):
            path = name if part == "system" else "/vendor" + name
            target = out / "rom" / path[1:]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            files[path] = dict(sha256=digest(data), mode=oct(meta[0]), uid=meta[1], gid=meta[2],
                               label=meta[3]["selinux"].rstrip(b"\0").decode())

        with image.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            fs = P["M"]["Ext4"](mm)

            def selected(add):
                for name, meta, inode in P["entries"](fs):
                    if (name if part == "system" else "/vendor" + name) in EDITS:
                        add(name, meta, fs.content(inode))

            apply(part, collect, selected, binary)
    apk = music["package"](inventory)
    require(digest(apk) == APK_HASH, "unexpected Music APK")
    (out / "FiiOMusic.apk").write_bytes(apk)
    manifest = dict(base=music["INDEX"], vndk=31, files=files, apk=APK_HASH, flashable=False)
    (out / "stage.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("inventory", "m4", "tools", "libc", "out"):
        parser.add_argument(key, type=lambda p: Path(p).resolve())
    os.umask(0o077)
    stage(**vars(parser.parse_args()))
