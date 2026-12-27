"""Build a private, unsigned R9 Android 14 trial boot image from pinned stock."""
import argparse
from pathlib import Path
import runpy
import struct
import zlib

BOOT = runpy.run_path(str(Path(__file__).with_name("r9-boot.py")))
RGB = BOOT["RGB"]
sha, require = BOOT["sha"], RGB["require"]
BASE = "0b43bf572058e66a8efec1b3aedfa52979864316c73965e16bbcfcdeb0087968"
KERNEL = "b6b7172bd89da3849440a54c58cb2f695aaf336ce8ce6a124dd5af558e15dde1"
FIXED = "cc45e1d430e8f43e70b8e79297a26dfc4584a0c810799689fb5b83477e9b69f5"
OUTPUT = "5774687ce7ed5cb702b67c47aacd854b697c593d9213f3f5e9ac4e528b947538"
OPEN = 0xD8CE34
# xmos_uart_open already skips a populated slot. Leave it empty on IS_ERR.
# CMN and B.LO stay in place. In the success block X1 and X0 originally
# used the same ADRP page. Consume X0 before preparing the printk arguments.
EDITS = (
    (0x30, 0xF902CA60, 0xD503201F),  # unconditional store -> nop
    (0x74, 0xB00065E0, 0xF902CA60),  # adrp x0 -> str x0, [x19, #0x590]
    (0x80, 0x91068400, 0x91068420),  # add x0, x1, #0x1a1
)


def corrected(kernel):
    require(sha(kernel) == KERNEL, "unexpected enforcing kernel")
    result = bytearray(kernel)
    for offset, before, after in EDITS:
        require(RGB["word"](kernel, OPEN + offset) == before, "unexpected XMOS instruction")
        struct.pack_into("<I", result, OPEN + offset, after)
    require(sha(result) == FIXED, "unexpected patched kernel")
    return bytes(result)


def build(stock):
    rgb = RGB["build"](stock)
    base, _ = BOOT["build"](stock, rgb)
    require(sha(base) == BASE, "unexpected enforcing baseline")
    kernel = corrected(RGB["unpack"](base))
    page = RGB["PAGE"]
    capacity = RGB["align"](RGB["word"](base, 8))
    encoder = zlib.compressobj(9, zlib.DEFLATED, 31)
    stream = encoder.compress(kernel) + encoder.flush()
    stream = base[page:page + 10] + stream[10:]
    require(RGB["align"](len(stream)) == capacity, "kernel page layout changed")
    image = bytearray(base)
    struct.pack_into("<I", image, 8, len(stream))
    image[page:page + capacity] = stream.ljust(capacity, b"\0")
    image[576:596] = RGB["header_id"](image)
    offset = RGB["DIGEST"]
    image[offset:offset + 32] = RGB["digest"](image)
    require(RGB["unpack"](image) == kernel, "kernel readback mismatch")
    require(BOOT["command_line"](image) == BOOT["command_line"](base), "boot arguments changed")
    require(sha(image) == OUTPUT, "unexpected boot image")
    return bytes(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    image = build(args.stock.read_bytes())
    with args.output.open("xb") as out:
        out.write(image)
    require(args.output.read_bytes() == image, "disk readback mismatch")
    print(sha(image), args.output, "unsigned, offline only")


if __name__ == "__main__":
    main()
