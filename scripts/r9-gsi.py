"""Build a local Android 14 GSI reference and separate R9 staging tree. No mounts."""
import argparse
import hashlib
import json
import mmap
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
M1 = runpy.run_path(str(HERE / "r9-inventory.py"))
require = M1["require"]
file_hash = M1["file_hash"]
CONFIG = json.loads((HERE / "r9-gsi.json").read_text())
LOCK = CONFIG["inputs"]
AUDIO = "/system/lib64/android.hardware.audio@6.0.so"


def verified(path, expected):
    require(path.is_file() and not path.is_symlink() and file_hash(path) == expected,
            f"missing or changed input: {path}")
    return path


def write_json(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")


def read_group(archive):
    with zipfile.ZipFile(archive).open("payload.bin") as stream:
        manifest, _ = M1["payload"](stream)
    groups = M1["fields"](manifest[15][0])[1]
    require(len(groups) == 1, "review changed partition groups")
    group = M1["fields"](groups[0])
    return dict(name=group[1][0].decode(), bytes=group[2][0],
                partitions=[name.decode() for name in group[3]])


def headroom(group, sizes):
    require(set(sizes) == set(group["partitions"]), "incomplete group")
    remaining = group["bytes"] - sum(sizes.values())
    require(remaining >= 0, "dynamic partition group overflow")
    return remaining


def inspect_image(path, pin):
    size = path.stat().st_size
    require(size == pin["bytes"], f"unexpected expanded image size: {path}")
    verified(path, pin["sha256"])
    with path.open("rb") as stream:
        stream.seek(1024)
        sb = stream.read(1024)
        require(sb[56:58] == b"\x53\xef" and M1["u32"](sb, 24) == 2, "expected 4 KiB ext4")
        stream.seek(-64, 2)
        magic, major, minor, original, offset, length = struct.unpack(">4sIIQQQ", stream.read(36))
        require(magic == b"AVBf" and major == 1 and original == M1["u32"](sb, 4) * 4096
                and original <= offset and length >= 256 and offset + length <= size - 64,
                "invalid AVB layout")
        stream.seek(offset)
        header = stream.read(256)
        require(header[:4] == b"AVB0", "missing vbmeta")
    return dict(**pin, filesystem_bytes=original, free_bytes=M1["u32"](sb, 12) * 4096,
                free_inodes=M1["u32"](sb, 16), vbmeta_offset=offset, vbmeta_bytes=length,
                footer_version=[major, minor], algorithm=struct.unpack_from(">I", header, 28)[0],
                flags=struct.unpack_from(">I", header, 120)[0])


def reference(archive, output, pin):
    # Decompress independently of M1. Only publish the output after both hashes match.
    with zipfile.ZipFile(archive).open(pin["member"]) as source, output.open("xb") as target:
        shutil.copyfileobj(source, target, 1024 * 1024)
    return inspect_image(output, pin["partitions"]["system"])


def selected(image, prefix, paths):
    with image.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        for path, data, _, link in M1["Ext4"](mm).walk(prefix):
            if path in paths:
                require(not link, f"unexpected link: {path}")
                yield path, data


def check_properties(data, expected):
    props = dict(line.split("=", 1) for line in data.decode().splitlines() if "=" in line)
    for key, value in expected.items():
        require(props.get(key) == str(value), f"unexpected {key}")


def audio_probe(data, scratch):
    builder = verified(HERE / "audio-guest/bindings.py", LOCK["audio-guest/bindings.py"])
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        original, variant = Path(tmp) / "original", Path(tmp) / "variant"
        original.write_bytes(data)
        subprocess.run([sys.executable, "-B", builder, original, variant], check=True)
        verified(variant, LOCK["test_binding"])
    return dict(original=hashlib.sha256(data).hexdigest(), test_only=LOCK["test_binding"],
                installed=False)


def stage_candidate(stage, device):
    report = json.loads(verified(stage / "report.json", LOCK["report.json"]).read_text())
    require(report["integrated_guest_ready"] is False, "review M2 readiness")
    for name, digest in report["sha256"].items():
        source = verified(stage / name, digest)
        if name.startswith("overlay/"):
            relative = name
        elif name.startswith("candidate/"):
            relative = "policy/" + name.removeprefix("candidate/")
        elif name in ("file_contexts.fragment", "hwservice_contexts.fragment", "candidate.policy"):
            relative = "policy/" + name
        else:
            continue
        dest = device / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    write_json(device / "services.json", report["services"])
    return [row["service"] for row in report["services"] if row["blocked_commands"]]


def vendor_metadata(rows, vendor):
    # Preserve vendor as a whole image. Do not install a second copy of each vendor file.
    records = [r for r in rows if r["source"] == "stock" and r["partition"] == "vendor"]
    files = [r for r in records if r["kind"] != "link"]
    (vendor / "proprietary-files.txt").write_text("".join(
        f"{r['path'].lstrip('/')}|{r['sha256']}\n" for r in files))
    write_json(vendor / "symlinks.json", {r["path"]: r["target"] for r in records if r["kind"] == "link"})
    (vendor / "r9-vendor.mk").write_text(
        "# Host reference only. Retain the verified stock vendor image.\n"
        "R9_VENDOR_IMAGE := $(IMAGES)/stock/vendor.img\n"
        "R9_VENDOR_LIST := vendor/fiio/r9/proprietary-files.txt\n"
        f"R9_VENDOR_FILES := {len(files)}\n")
    return len(files)


def layout(rows):
    stock = {r["path"]: r for r in rows if r["source"] == "stock"}
    gsi = {r["path"]: r for r in rows if r["source"] == "gsi"}
    result = {}
    for part in ("/product", "/system_ext"):
        require(gsi[part]["target"] == "/system" + part and stock["/system" + part]["target"] == part,
                "unexpected mount layout")
        embedded = {p.removeprefix("/system"): r for p, r in gsi.items()
                    if p.startswith("/system" + part + "/")}
        changed = [p for p, r in embedded.items() if p in stock and stock[p]["sha256"] != r["sha256"]]
        result[part] = dict(embedded_entries=len(embedded), conflicting_paths=sorted(changed),
                            gsi_only=sorted(set(embedded) - stock.keys()))
    return result


def build(archives, images, stage, out, keep):
    pins = json.loads(verified(HERE / "r9-inputs.json", LOCK["r9-inputs.json"]).read_text())
    for source, pin in pins.items():
        verified(archives / pin["archive"], pin["sha256"])
    group = read_group(archives / pins["stock"]["archive"])
    require(group == CONFIG["group"], "unexpected OTA group")
    inventory = verified(images / "components.jsonl", LOCK["components.jsonl"])
    with inventory.open() as stream:
        rows = list(map(json.loads, stream))
    device = out / "device/fiio/r9"
    vendor = out / "vendor/fiio/r9"
    vendor.mkdir(parents=True)
    device.mkdir(parents=True)
    blocked = stage_candidate(stage, device)
    count = vendor_metadata(rows, vendor)
    write_json(device / "layout.json", layout(rows))
    board = CONFIG["board"]
    write_json(device / "board.json", board)
    gsi = pins["gsi"]
    size = gsi["partitions"]["system"]["bytes"]
    require(shutil.disk_usage(out).free >= size + 64 * 1024**2, "need one GSI image plus 64 MiB scratch")
    verified(images / "gsi/system.img", gsi["partitions"]["system"]["sha256"])
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        system = Path(tmp) / "system.img"
        partitions = {"system": reference(archives / gsi["archive"], system, gsi)}
        source = dict(selected(system, "", {"/system/build.prop", AUDIO}))
        check_properties(source["/system/build.prop"], {"ro.build.id": gsi["build"],
                                                        "ro.build.version.sdk": board["system_api"]})
        audio = audio_probe(source[AUDIO], out)
        if keep:
            system.rename(out / "system.img")
    for part in ("vendor", "system_ext", "product"):
        partitions[part] = inspect_image(images / "stock" / (part + ".img"), pins["stock"]["partitions"][part])
    paths = {"/vendor/build.prop", "/vendor/etc/init/hw/init.fiio.common.rc",
             "/vendor/etc/init/hw/init.fiio.usb.rc", "/vendor/bin/init.fiio.usb.sh"}
    stock = dict(selected(images / "stock/vendor.img", "/vendor", paths))
    require(stock.keys() == paths, "incomplete vendor init files")
    check_properties(stock.pop("/vendor/build.prop"), {"ro.vendor.build.version.sdk": board["vendor_api"],
                                                       "ro.board.platform": board["platform"],
                                                       "ro.product.first_api_level": board["first_api"],
                                                       "ro.vndk.version": board["vndk"]})
    for path, data in stock.items():
        dest = device / "init" / path[1:]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    remaining = headroom(group, {name: spec["bytes"] for name, spec in partitions.items()})
    manifest = dict(product=CONFIG["product"], inputs=LOCK, archives=pins,
                    group=group, reference_partitions=partitions, group_remaining_bytes=remaining,
                    vendor_files=count, audio_probe=audio, restricted_services=blocked,
                    overlay_applied=False, integrated_guest_ready=False, flashable=False)
    write_json(out / "reference.json", manifest)
    (device / "product.mk").write_text(
        f"R9_PRODUCT := {CONFIG['product']}\nR9_PLATFORM := {board['platform']}\n"
        "include vendor/fiio/r9/r9-vendor.mk\n")
    (out / "Makefile").write_text(
        "include device/fiio/r9/product.mk\n"
        ".PHONY: verify\nverify:\n"
        "\t@sha256sum --quiet -c SHA256SUMS\n"
        "\t@test \"$$(wc -l < $(R9_VENDOR_LIST))\" -eq \"$(R9_VENDOR_FILES)\"\n"
        "\t@echo \"Verified $(R9_PRODUCT) staging files for $(R9_PLATFORM)\"\n")
    with (out / "SHA256SUMS").open("x") as stream:
        for path in sorted(out.rglob("*")):
            if path.is_file() and path != out / "SHA256SUMS":
                print(file_hash(path), " *", path.relative_to(out), sep="", file=stream)
    print(f"{count} vendor files. Group headroom before customization: {remaining} bytes.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--compiler", type=Path, help="rebuild M1 and M2 with this pinned secilc")
    mode.add_argument("--cache", nargs=2, type=Path, metavar=("IMAGES", "STAGE"),
                      help="reuse verified M1 and M2 outputs")
    parser.add_argument("--keep-image", action="store_true", help="keep the unchanged duplicate system.img")
    args = parser.parse_args()
    require(not args.output.exists(), "use a fresh output directory")
    parent = args.output.parent
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        work = Path(tmp)
        if args.compiler:
            pins = json.loads(verified(HERE / "r9-inputs.json", LOCK["r9-inputs.json"]).read_text())
            estimate = sum(p["bytes"] for pin in pins.values() for p in pin["partitions"].values())
            estimate += pins["gsi"]["partitions"]["system"]["bytes"] + 256 * 1024**2
            require(shutil.disk_usage(work).free >= estimate, f"clean run needs {estimate} free bytes")
            verified(args.compiler, runpy.run_path(str(HERE / "r9-policy.py"))["COMPILER"])
            verified(Path(shutil.which("readelf") or "/missing").resolve(),
                     "4a387d80a70e6e97ef940a666fab59d5c38e7cf19ff907192fa983cb8505a7de")
            images, stage = work / "images", work / "stage"
            subprocess.run([sys.executable, "-B", HERE / "r9-inventory.py", args.archives, images], check=True)
            subprocess.run([sys.executable, "-B", HERE / "r9-candidate.py", images, args.compiler, stage],
                           check=True)
        else:
            images, stage = args.cache
        output = work / "result"
        output.mkdir()
        build(args.archives, images, stage, output, args.keep_image)
        output.rename(args.output)


if __name__ == "__main__":
    main()
