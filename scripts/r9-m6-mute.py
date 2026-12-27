"""Build the private R9 mute-only experiment. Offline, unsigned, no release path."""
import argparse
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
X = runpy.run_path(str(ROOT / "scripts/r9-m6-xmos.py"))
R = X["RGB"]
require, word, sha = X["require"], R["word"], X["sha"]
KERNEL = "ed5a8d129ad2b116a88f4d8b711fd541bd925b22218a06886c6ce3329ed94dec"
IMAGE = "46e279fc98ed6239858eb9b0d147c78db277902250d9e739adf603e505781e02"
ORIGIN = 0x4A9210
# Only assembled instructions, never .org padding. Keep canary checks and
# prologues of the GPIO callbacks, plus the alternate error entry at 4a92d4.
SPANS = (
    (0x4A92C8, 0x4A92D4), (0x4A92E4, 0x4A9364),
    (0x4A9470, 0x4A94C8), (0x4A94EC, 0x4A94F0),
    (0x4A9574, 0x4A95B8), (0x4A9600, 0x4A9604),
    (0x4A9794, 0x4A97E8),
)
# Exact before/after words in the XMOS-fixed kernel.
EDITS = (
    (0x4A98D8, 0x2A1F03E0, 0xD503201F),  # preserve resume status
    (0xE031B4, 0xF947FEC8, 0x17FFFF64),  # skip dynamic debug writes to both DACs
    (0xE03234, 0x12000034, 0x52800034),  # soft mute both DACs
    (0xE0335C, 0xB9427A68, 0x2A1F03E8),  # use Low for signed offset lookup
    (0xE03378, 0xB9825A6A, 0xAA1F03EA),  # force table entry zero before both loads
    (0xE043C0, 0xB9425A78, 0x2A1F03F8),  # zero ramp length, skip variable lookup
    (0xE05160, 0x2A1F03E1, 0x52800021),  # init register 7 with bit 0 set
    (0xE058B4, 0x12000033, 0x52800033),  # cached hardware mute request
    (0xE058C4, 0x2A0103F5, 0x52800035),  # route all workers to the stock mute branch
    (0xE05F50, 0x52800021, 0x2A1F03E1),  # never request amplifier enable
    # Final paired channel requests, after the selector/LO and swap paths.
    *((i, 0x2A1403E1 if i < 0xE03630 else 0x2A1303E1, 0x52801FE1)
      for i in range(0xE03600, 0xE03655, 12)),
)


def assemble():
    with tempfile.TemporaryDirectory() as tmp:
        obj = Path(tmp) / "mute.o"
        subprocess.run(["clang", "-target", "arm64-apple-macos11", "-c",
                        ROOT / "kernel/android-12/mute.s", "-o", obj], check=True)
        data = obj.read_bytes()
    require(word(data, 0) == 0xFEEDFACF and word(data, 4) == 0x100000C, "not arm64")
    pos = 32
    for _ in range(word(data, 16)):
        if word(data, pos) == 0x19:
            section = pos + 72
            require(data[section:section+7] == b"__text\0" and not word(data, section+60),
                    "unexpected section or relocations")
            start = word(data, section+48)
            return data[start:start + SPANS[-1][1] - ORIGIN]
        pos += word(data, pos+4)
    raise ValueError("missing text")


def guard(kernel):
    require(sha(kernel) == X["FIXED"], "requires exact enforcing XMOS kernel")
    result = bytearray(kernel)
    code = assemble()
    for lo, hi in SPANS:
        block = code[lo-ORIGIN:hi-ORIGIN]
        require(len(block) == hi-lo and all(v for v, in struct.iter_unpack("<I", block)),
                f"missing code at {lo:x}")
        result[lo:hi] = block
    for offset, before, after in EDITS:
        require(word(kernel, offset) == before, f"unexpected instruction at {offset:x}")
        struct.pack_into("<I", result, offset, after)
    require(sha(result) == KERNEL, "unexpected guard kernel")
    return bytes(result)


def build(stock):
    base = X["build"](stock)
    kernel = guard(R["unpack"](base))
    offset = R["PAGE"]
    capacity = R["align"](word(base, 8))
    encoder = zlib.compressobj(9, zlib.DEFLATED, 31)
    stream = encoder.compress(kernel) + encoder.flush()
    stream = base[offset:offset+10] + stream[10:]
    require(R["align"](len(stream)) == capacity, "kernel page layout changed")
    image = bytearray(base)
    struct.pack_into("<I", image, 8, len(stream))
    image[offset:offset+capacity] = stream.ljust(capacity, b"\0")
    image[576:596] = R["header_id"](image)
    index = R["DIGEST"]
    image[index:index+32] = R["digest"](image)
    require(R["unpack"](image) == kernel and sha(image) == IMAGE, "unexpected boot image")
    return bytes(image)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stock", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    payload = build(args.stock.read_bytes())
    with args.output.open("xb") as out:
        out.write(payload)
    require(args.output.read_bytes() == payload, "disk readback mismatch")
    print(IMAGE, "mute-only experiment, unsigned, not cleared for hardware")
