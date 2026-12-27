"""Make a private unsigned M6 audio filesystem copy with R9 ICE-aware e2fsck."""
import argparse
import hashlib
import mmap
import os
from pathlib import Path
import runpy

PART = runpy.run_path(str(Path(__file__).with_name("r9-partitions.py")))
SOURCE = "15b2bf458be3b379de312816f31f282b23d769d724da96fc591fa4c46ffd0f43"
RAW_HASH = "6304c81cbc4fd3c85c71d29f6359b932e5f7c9489b7a8661fce47eb132566051"
RAW_SIZE = 1241513984
CHECKER = "/system/bin/e2fsck"
ORIGINAL = "edd9a425bd6a967bea5e17f1186b9615a9562b3739d542363a096ae69b937437"
PATCHED = "1d27bede5af4fbd1cc9f5e300349feafbc762a469ffd6668c9fefc7bb7e88936"
OFFSET = 0x441F4
OLD = bytes.fromhex("28008052090440390a0440790b4040f8e8830039e9870039ea470079eb4302f8")

# The preceding guards require v1 and a 28-byte context. Build the same 12-byte
# stack policy, normalizing only the SDHCI marker on v1 ICE/CTS with no other
# flags. The descriptor at bytes 4..11 survives verbatim. Never edit the xattr.
NEW = bytes.fromhex(
    "082440a9"  # ldp x8,x9,[x0]
    "2ae08f52"  # mov w10,#0x7f01
    "8a00a272"  # movk w10,#0x1004,lsl #16
    "1f010a6b"  # cmp w8,w10
    "41000054"  # b.ne store
    "08f96392"  # bic x8,x8,#0x10000000
    "e81300f9"  # store: str x8,[sp,#32]
    "e92b00b9"  # str w9,[sp,#40]
)


def corrected(binary):
    end = OFFSET + len(OLD)
    if hashlib.sha256(binary).hexdigest() != ORIGINAL or binary[OFFSET:end] != OLD:
        raise ValueError("unexpected Android 14 e2fsck")
    result = binary[:OFFSET] + NEW + binary[end:]
    if len(result) != len(binary) or hashlib.sha256(result).hexdigest() != PATCHED:
        raise ValueError("unexpected checker output")
    return result


def locate(image):
    fs = PART["M"]["Ext4"](image)
    node, = (ino for name, _, ino in PART["entries"](fs) if name == CHECKER)
    block, within = divmod(OFFSET, 4096)
    physical, = (p + block - b for b, count, p in fs.extents(node[40:100])
                 if b <= block < b + count)
    return physical * 4096 + within, fs.content(node)


def build(source, output):
    if not source.is_file() or source.is_symlink():
        raise ValueError("expected a regular image file")
    with source.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as image:
        if hashlib.sha256(image).hexdigest() != SOURCE:
            raise ValueError("expected the pinned M6 audio image")
        pos, original = locate(image)
        expected = corrected(original)
        if not 0 <= pos <= RAW_SIZE - len(NEW) or image[pos:pos+len(OLD)] != OLD:
            raise ValueError("unexpected checker extent")
        with output.open("xb") as out:
            os.fchmod(out.fileno(), 0o600)
            for start in range(0, RAW_SIZE, 1 << 20):
                out.write(image[start:min(start + (1 << 20), RAW_SIZE)])
            out.seek(pos)
            out.write(NEW)
        with output.open("rb") as out, mmap.mmap(out.fileno(), 0, access=mmap.ACCESS_READ) as raw:
            if len(raw) != RAW_SIZE or locate(raw) != (pos, expected):
                raise ValueError("checker readback failed")
            digest = hashlib.sha256(raw).hexdigest()
            if digest != RAW_HASH:
                raise ValueError("unrelated filesystem change")
            return digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(build(args.source, args.output))
