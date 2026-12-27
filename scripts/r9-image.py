"""Assemble and replay an unsigned, isolated four-partition R9 Android 14 lab build."""
import argparse
import hashlib
import json
import mmap
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
P = runpy.run_path(str(HERE / "r9-partitions.py"))
G = P["R"]["GSI"]
verify, require, digest = P["verified"], P["require"], P["M"]["file_hash"]
AVB = "1f1fddd2764eba76dc659415406062251edcf2eb6b4e83b0f01d0224cd631281"
TOOLS = {
    "etc/mke2fs.conf": "c998d64f9b58c2235186f8ee75ba602d1fdb2991d94695fd687ab0e8096b6727",
    "usr/sbin/mke2fs": "14d64b707e37214aff4568470bb4d908232370684c7eff05465d78116c2c9c67",
    "usr/sbin/debugfs": "deb37b9515718738f369dfe0546a50a74fdd7d5837046adac272ef6a3381ccee",
    "usr/sbin/e2fsck": "be1f2c99e0dc73640cffb549da5f3f4b15da0f89e7334c6730feb69eff784571",
}
SIZES = {"system": 1184, "system_ext": 1344, "vendor": 672, "product": 320}
MIB = 1 << 20
AUDIO = G["AUDIO"]
PRIVATE = AUDIO.replace("/lib64/", "/lib64/r9/")
RC = "/system/etc/init/audioserver.rc"
PRELOAD = b"    setenv LD_PRELOAD " + PRIVATE.encode() + b"\n"
MOUNTS = ("/product", "/system_ext")


def contexts(stage):
    labels, edits = {}, {}
    for kind in ("file", "property", "hwservice"):
        for line in (stage / (kind + "_contexts.fragment")).read_text().splitlines():
            name, label, *_ = line.split()
            if kind == "file":
                labels[name.replace("\\", "")] = label
            vendor = name.startswith(("/vendor/", "vendor.")) or kind == "hwservice"
            prefix = "/vendor/etc/selinux/vendor" if vendor else "/system/etc/selinux/plat"
            edits.setdefault(prefix + "_" + kind + "_contexts", []).append(line)
    return labels, edits


def audio(data, work):
    builder = verify(HERE / "audio-guest/bindings.py", G["LOCK"]["audio-guest/bindings.py"])
    (work / "original").write_bytes(data)
    subprocess.run([sys.executable, "-B", builder, work / "original", work / "binding"], check=True)
    return verify(work / "binding", G["LOCK"]["test_binding"]).read_bytes()


def populate(fs, part, stage, work, add):
    system = part == "system"
    labels, edits = contexts(stage)
    overlay = stage / "overlay" / part
    files = {"/" + str(p.relative_to(stage / "overlay")): p for p in overlay.rglob("*") if p.is_file()}
    pending = {p for p in edits if p.startswith("/" + part + "/")}

    def install(path, meta, data):
        if path in labels:
            meta = (*meta[:3], {"selinux": labels[path].encode() + b"\0"})
        add(path if system else path.removeprefix("/vendor"), meta, data)

    for name, meta, inode in P["entries"](fs):
        path = name if system else "/vendor" + name
        if path.startswith("/vendor/etc/selinux/precompiled_sepolicy"):
            continue  # Never ship the obsolete stock binary or its matching hashes.
        if any(path.startswith("/system" + mount + "/") for mount in MOUNTS):
            continue
        if path in MOUNTS:
            add(path, (0o40755, 0, 0, meta[3]))
            continue
        if path in ("/system/product", "/system/system_ext"):
            add(path, (0o120777, 0, 0, meta[3]), path.removeprefix("/system").encode())
            continue
        data = None if meta[0] >> 12 == 4 else fs.content(inode)
        if path in files:
            require(meta[0] >> 12 == 8, path)
            data = files.pop(path).read_bytes()
        if path in pending:
            lines = data.decode().splitlines()
            keys = {line.split()[0] for line in lines if line.strip() and not line.lstrip().startswith("#")}
            for new in edits[path]:
                require(new.split()[0] not in keys, "duplicate context " + new)
                lines.append(new)
            data = ("\n".join(lines) + "\n").encode()
            pending.remove(path)
        if path == RC:
            declaration = b"service audioserver /system/bin/audioserver\n"
            require(data.count(declaration) == 1 and b"LD_PRELOAD" not in data, RC)
            data = data.replace(declaration, declaration + PRELOAD)
        if path == AUDIO:
            add("/system/lib64/r9", (0o40755, 0, 0, meta[3]))
            add(PRIVATE, meta, audio(data, work))
        install(path, meta, data)
    require(not pending, str(pending))
    for path, file in sorted(files.items()):
        binary = "/bin/" in path
        require(binary or path == "/system/etc/init/r9-logs.rc", path)
        install(path, (0o100755 if binary else 0o100644, 0, 2000 if binary else 0,
                       {"selinux": b"u:object_r:system_file:s0\0"}), file.read_bytes())


def build(part, src, args, out):
    identity = str(uuid.uuid5(uuid.NAMESPACE_URL, "fiio-r9/m4/" + part))
    img = out / (part + ".img")
    with tempfile.TemporaryDirectory(dir=out) as tmp, src.open("rb") as f, \
            mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        fs = P["M"]["Ext4"](mm)
        work = Path(tmp)
        if part in P["SIZES"]:
            free = P["build"](fs, P["locate"](fs, ["system", part]), args.stage,
                              part, out, work, args.tools, identity)
        else:
            def fill(add, expected):
                if args.integration:
                    args.integration.apply(part, add, lambda emit: args.fiio["apply"](
                        part, emit, lambda inner: populate(fs, part, args.stage, work, inner), args.events))
                elif args.fiio_libc:
                    args.fiio["apply"](part, add, lambda emit: populate(fs, part, args.stage, work, emit),
                                       args.events)
                else:
                    populate(fs, part, args.stage, work, add)
                require((PRIVATE if part == "system" else "/bin/r9-factory-probe") in expected, part)
            free = P["write_ext4"](part, out, work, args.tools, SIZES[part], fill, identity)
    raw = digest(img)
    size = img.stat().st_size
    avb = [sys.executable, "-B", args.avb]
    subprocess.run([*avb, "add_hashtree_footer", "--image", img, "--partition_name", part,
                    "--hash_algorithm", "sha256", "--salt", raw, "--do_not_generate_fec",
                    "--algorithm", "NONE"], check=True)
    subprocess.run([*avb, "verify_image", "--image", img], check=True)
    info = subprocess.check_output([*avb, "info_image", "--image", img], text=True)
    (out / (part + ".avb.txt")).write_text(info)
    return dict(ext4_bytes=size, free_bytes=free, ext4_sha256=raw, sha256=digest(img),
                expanded_bytes=img.stat().st_size, avb_info_sha256=hashlib.sha256(info.encode()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("images", "stage", "tools", "avb", "out"):
        parser.add_argument(key, type=lambda p: Path(p).resolve())
    parser.add_argument("--fiio-libc", type=lambda p: Path(p).resolve(),
                        help="opt into M5.1 service changes using pinned ARM64 Bionic libc.so")
    parser.add_argument("--integration", type=lambda p: Path(p).resolve(),
                        help="verified candidate bundle; requires --fiio-libc; remains nonflashable")
    args = parser.parse_args()
    if args.integration:
        require(args.fiio_libc, "candidate integration requires the reviewed FiiO service changes")
        args.integration = runpy.run_path(str(HERE / "fiio/integrated.py"))["Bundle"](args.integration)
    os.umask(0o077)
    P["check"](args.stage)
    verify(args.avb, AVB)
    for path, sha in TOOLS.items():
        verify(args.tools / path, sha)
    pins = json.loads(verify(HERE / "r9-inputs.json", G["LOCK"]["r9-inputs.json"]).read_text())
    sources = {part: verify(args.images / source / (part + ".img"),
                           pins[source]["partitions"][part]["sha256"])
               for part, source in (("system", "gsi"), ("vendor", "stock"))}
    group = json.loads((HERE / "r9-gsi.json").read_text())["group"]
    require(group["bytes"] == 5314772992 and set(group["partitions"]) == set(SIZES), "unexpected group")
    if args.fiio_libc:
        args.fiio = runpy.run_path(str(HERE / "fiio/rom.py"))
        args.events = args.fiio["compile_events"](args.tools, args.fiio_libc)
    args.out.mkdir()
    records = {}
    for part in SIZES:
        src = sources["vendor" if part == "vendor" else "system"]
        print("Rebuilding", part, flush=True)
        with tempfile.TemporaryDirectory(dir=args.out) as replay:
            first = build(part, src, args, Path(replay))
        G["write_json"](args.out / (part + ".first.json"), first)
        second = build(part, src, args, args.out)
        require(first == second, "replay mismatch " + part + str((first, second)))
        records[part] = second
        print("Verified twice", part, second, flush=True)
    finish(args, records, group)


def finish(args, records, group, component_reuse=None):
    require(set(records) == set(SIZES), "incomplete candidate partition set")
    for part, row in records.items():
        require(json.loads((args.out / (part + ".first.json")).read_text()) == row,
                "missing or mismatched replay evidence " + part)
    remaining = group["bytes"] - sum(r["expanded_bytes"] for r in records.values())
    require(remaining >= 0, "group overflow")
    G["write_json"](args.out / "build.json", dict(partitions=records, group=group,
                    remaining_bytes=remaining, vndk=31, flashable=False, signed=False,
                    audio_scope="audioserver", resolution=P["INDEX"], avbtool=AVB,
                    **({"fiio_services": "M5.1"} if args.fiio_libc else {})))
    (args.out / "SHA256SUMS").write_text("".join(
        f"{row['sha256']}  {part}.img\n" for part, row in records.items()))
    if args.integration:
        import shutil
        bundle = args.integration
        for name in bundle.info["files"]:
            shutil.copyfile(bundle.root / name, args.out / name)
        report = dict(bundle.info, partitions=records, group=group, remaining_bytes=remaining,
                      bundle_sha256=digest(bundle.root / "candidate.json"),
                      resolution=P["INDEX"], avbtool=AVB, audio_scope="audioserver",
                      fiio_services="M5.1 plus RGB and bounded USB stop")
        if component_reuse:
            source = args.out / "component-source.json"
            require(digest(source) == component_reuse["sha256"], "changed component source manifest")
            previous = json.loads(source.read_text())
            require(set(component_reuse["partitions"]) <= set(records), "unknown reused partition")
            for part in component_reuse["partitions"]:
                require(previous["partitions"][part] == records[part], "changed reused component " + part)
            report["component_reuse"] = component_reuse
        G["write_json"](args.out / "candidate.json", report)
        with (args.out / "SHA256SUMS").open("a") as stream:
            for name in (*sorted(bundle.info["files"]), "candidate.json", "build.json"):
                stream.write(f"{digest(args.out / name)}  {name}\n")
            if component_reuse:
                stream.write(f"{digest(args.out / 'component-source.json')}  component-source.json\n")


if __name__ == "__main__":
    main()
