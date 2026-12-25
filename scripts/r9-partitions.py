"""Build and independently read back two private, unsigned M3 ext4 filesystems."""
import argparse
import hashlib
import json
import mmap
import os
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
R = runpy.run_path(str(HERE / "r9-resolve.py"))
M = R["GSI"]["M1"]
verified, require = R["verified"], R["require"]
INDEX = "91e5de3b8ba4d2265aa94ca8ef2414362a73128fe80097d5ff9da7e62c15368a"
SIZES = {"product": 320, "system_ext": 1344}


def check(stage):
    listed = set()
    for line in verified(stage / "SHA256SUMS", INDEX).read_text().splitlines():
        digest, name = line.split(" *")
        verified(stage / name, digest)
        listed.add(stage / name)
    for p in (stage / "overlay").rglob("*"):
        require(not p.is_symlink() and (p.is_dir() or p in listed), f"unverified overlay entry {p}")


def entries(fs, number=2, name=""):
    """Include directories and all Android security attributes, even on links."""
    inode = fs.inode(number)
    mode, uid, _, _, _, _, _, gid = struct.unpack_from("<HHIIIIIH", inode)
    require(not any(inode[120:124]), "high uid/gid")
    attrs = {}
    start = 132 + M["u16"](inode, 128)
    block = M["u32"](inode, 104) * 4096
    for buf, pos, base in ((inode, start, start),
                           (fs.image[block:block+4096] if block else b"", 32, 0)):
        while pos + 16 <= len(buf) and buf[pos]:
            length, index, offset, external, size = struct.unpack_from("<BBHII", buf, pos)
            key = buf[pos+16:pos+16+length].decode()
            require(index == 6 and not external, f"unexpected xattr {name} {key}")
            attrs[key] = buf[base+offset:base+offset+size]
            pos += 16 + ((length + 3) & ~3)
    kind = mode >> 12
    require(kind in (4, 8, 10), name)
    yield name, (mode, uid, gid, attrs), inode
    if kind == 4:
        data = fs.content(inode)
        pos = 0
        while pos < len(data):
            child, length, size = struct.unpack_from("<IHB", data, pos)
            require(length >= 8 + size, name)
            part = data[pos+8:pos+8+size].decode()
            pos += length
            if child and part not in (".", ".."):
                yield from entries(fs, child, name + "/" + part)


def build(fs, source, stage, part, out, work, tools, identity=None):
    owners = json.loads((stage / "owners.json").read_text())
    prefix = "/" + part
    overlay = stage / "overlay" / part

    def populate(add, expected):
        for name, meta, inode in entries(fs, source):
            if meta[0] >> 12 == 4:
                add(name, meta)
            else:
                row = owners[prefix + name]
                data = fs.content(inode)
                require(hashlib.sha256(data).hexdigest() == row["sha256"], name)
                add(name, meta, data)
        require(all(p[len(prefix):] in expected for p in owners if p.startswith(prefix + "/")), part)
        for p in sorted(overlay.rglob("*")):
            if not p.is_file():
                continue
            name = "/" + str(p.relative_to(overlay))
            if name in expected:
                verified(p, expected[name][1])
                continue
            require(name.startswith("/etc/selinux/") and name.endswith(".cil"), name)
            for d in ("/etc/selinux", "/etc/selinux/mapping"):
                if d not in expected:
                    add(d, expected["/etc"][0])
            add(name, (0o100644, 0, 0, {"selinux": b"u:object_r:system_file:s0\0"}), p.read_bytes())

    return write_ext4(part, out, work, tools, SIZES[part], populate, identity)


def write_ext4(part, out, work, tools, size, populate, identity=None):
    expected = {}
    commands = ["rmdir /lost+found"]
    values = {}

    def add(name, meta, data=None):
        mode, uid, gid, attrs = meta
        path = name or "/"
        require(name not in expected and "selinux" in attrs, path)
        if data is None:
            if name:
                commands.append(f"mkdir {path}")
        elif mode >> 12 == 10:
            commands.append(f"symlink {path} {data.decode()}")
        else:
            src = work / str(len(expected))
            src.write_bytes(data)
            commands.append(f"write {src.name} {path}")
        for field, value in zip(("mode", "uid", "gid"), (mode, uid, gid)):
            commands.append(f"set_inode_field {path} {field} {value}")
        for key, value in attrs.items():
            file = values.setdefault(value, work / f"x{len(values)}")
            if not file.exists():
                file.write_bytes(value)
            commands.append(f"ea_set -f {file.name} {path} security.{key}")
        expected[name] = meta, None if data is None else hashlib.sha256(data).hexdigest()

    populate(add, expected)

    def run(tool, *args):
        env = dict(os.environ, LD_LIBRARY_PATH=str(tools / 'usr/lib/x86_64-linux-gnu'),
                   MKE2FS_CONFIG=str(tools / 'etc/mke2fs.conf'))
        if identity:
            env["E2FSPROGS_FAKE_TIME"] = "1701734400"
        subprocess.run([tools / "usr/sbin" / tool, *args], cwd=work, env=env, check=True)

    img = out / (part + ".img")
    options = ["-U", identity, "-E", "hash_seed=" + identity] if identity else []
    run("mke2fs", *options, "-q", "-t", "ext4", "-b", "4096", "-I", "256", "-N", "8192",
        "-O", "^has_journal,^orphan_file,^metadata_csum_seed,^64bit", "-m", "0",
        "-L", part, img, f"{size}M")
    (work / "commands").write_text("\n".join(commands) + "\n")
    run("debugfs", "-w", "-f", "commands", img)
    run("e2fsck", "-fn", img)
    with img.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        result = M["Ext4"](mm)
        for name, meta, inode in entries(result):
            want, digest = expected.pop(name)
            require(meta == want, f"metadata mismatch {name}: {meta} {want}")
            if digest is not None:
                require(hashlib.sha256(result.content(inode)).hexdigest() == digest, name)
        require(not expected, "incomplete partition")
        free = M["u32"](mm, 1024+12)*4096
        print(part, "free bytes", free)
        return free


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("images", "stage", "tools", "out"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    check(args.stage)
    pins = json.loads(verified(HERE / "r9-inputs.json", R["GSI"]["LOCK"]["r9-inputs.json"]).read_text())
    img = verified(args.images / "gsi/system.img", pins["gsi"]["partitions"]["system"]["sha256"])
    out = args.out.resolve()
    out.mkdir(mode=0o700)
    with img.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        fs = M["Ext4"](mm)
        for part in SIZES:
            # Locate the two source directories without following root aliases.
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                build(fs, locate(fs, ["system", part]), args.stage, part, out,
                      Path(tmp), args.tools.resolve())
    with (out / "SHA256SUMS").open("w") as index:
        for img in sorted(out.glob("*.img")):
            with img.open("rb") as f:
                print(hashlib.file_digest(f, "sha256").hexdigest(), img.name, sep="  ", file=index)


def locate(fs, parts):
    number = 2
    for part in parts:
        data = fs.content(fs.inode(number))
        pos = 0
        while pos < len(data):
            child, length, size = struct.unpack_from("<IHB", data, pos)
            require(length >= 8 + size, part)
            if child and data[pos+8:pos+8+size] == part.encode():
                number = child
                break
            pos += length
        else:
            raise ValueError(part)
    return number


if __name__ == "__main__":
    main()
