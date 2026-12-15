"""Build only from the verified FiiO R9 Android 12 beta 20241105 stock boot image, offline."""
import argparse
import gzip
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

STOCK = "c8a914959bdaca2b58a8a18391e733c94f7deebde5f5fb770d23e8608a213411"
ENTRY = 0xDAB934
BLOCK = 0xDABA28
BLUE = 0xDABAA8
TABLE = 0x1A4D7B0
PAGE = 4096
VBMETA = 17178624
DIGEST = VBMETA + 424
PALETTE = (0xFF0000, 0xFF, 0xFFFF, 0xFF00FF, 0xFFFF00, 0xFFFFFFFF, 0xFF00, 0xFF8000)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def word(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def align(size):
    return (size + PAGE - 1) // PAGE * PAGE


def assemble():
    with tempfile.TemporaryDirectory() as tmp:
        obj = Path(tmp) / "rgb.o"
        subprocess.run(["clang", "-target", "arm64-apple-macos11", "-c",
                        str(Path(__file__).with_name("rgb.s")), "-o", str(obj)], check=True)
        data = obj.read_bytes()
    require(word(data, 0) == 0xFEEDFACF and word(data, 4) == 0x100000C, "Not arm64")
    pos = 32
    for _ in range(word(data, 16)):
        if word(data, pos) == 0x19:
            section = pos + 72
            require(data[section:section+7] == b"__text\0", "Unexpected section")
            require(word(data, section+60) == 0, "Unresolved relocations")
            start = word(data, section+48)
            return data[start:start+BLUE-ENTRY]
        pos += word(data, pos+4)
    raise ValueError("Missing text section")


def header_id(image):
    sha = hashlib.sha1()
    pos = PAGE
    for field in (8, 16, 24, 1632, 1648):
        size = word(image, field)
        sha.update(image[pos:pos+size])
        sha.update(image[field:field+4])
        pos += align(size)
    require(pos == VBMETA, "Unexpected section layout")
    return sha.digest()


def digest(image):
    return hashlib.sha256(image[DIGEST-32:DIGEST] + image[:VBMETA]).digest()


def unpack(image):
    require(image[:8] == b"ANDROID!" and word(image, 36) == PAGE and word(image, 40) == 2,
            "Unexpected Android boot header")
    require(image[-64:-60] == b"AVBf" and
            struct.unpack_from(">QQQ", image, len(image)-52) == (VBMETA, VBMETA, 896),
            "Unexpected AVB footer")
    require(image[VBMETA:VBMETA+4] == b"AVB0" and
            struct.unpack_from(">QQQ", image, VBMETA+256) == (2, 184, VBMETA) and
            image[VBMETA+280:VBMETA+287] == b"sha256" + bytes(1) and
            image[DIGEST-36:DIGEST-32] == b"boot", "Unexpected boot hash descriptor")
    require(image[576:596] == header_id(image), "Bad header hash")
    require(image[DIGEST:DIGEST+32] == digest(image), "Bad embedded boot digest")
    return gzip.decompress(image[PAGE:PAGE+word(image, 8)])


def build(stock):
    require(hashlib.sha256(stock).hexdigest() == STOCK, "Requires exact stock R9 Android 12 beta 20241105 boot.img")
    kernel = bytearray(unpack(stock))
    require(struct.unpack_from("<8I", kernel, TABLE) == PALETTE, "Unexpected palette")
    require(word(kernel, ENTRY) == 0x710022bf and word(kernel, ENTRY+4) == 0x540005eb,
            "Unexpected stock color dispatch")
    require(hashlib.sha256(kernel[BLOCK:BLUE]).hexdigest() ==
            "6d9943808b380730cbd4e377c8dc5ea955f07db5b0ec878155e11069505d160f",
            "Unexpected stock color block")
    code = assemble()
    require(len(code) == BLUE-ENTRY, "Invalid patch span")
    kernel[ENTRY:ENTRY+4] = code[:4]
    kernel[BLOCK:BLUE] = code[BLOCK-ENTRY:]
    encoder = zlib.compressobj(9, zlib.DEFLATED, 31)
    stream = encoder.compress(kernel) + encoder.flush()
    stream = stock[PAGE:PAGE+10] + stream[10:]
    capacity = align(word(stock, 8))
    require(align(len(stream)) == capacity, "Compressed size changed page layout")
    image = bytearray(stock)
    struct.pack_into("<I", image, 8, len(stream))
    image[PAGE:PAGE+capacity] = stream.ljust(capacity, b"\0")
    image[576:596] = header_id(image)
    image[DIGEST:DIGEST+32] = digest(image)
    require(unpack(image) == kernel and len(image) == len(stock), "Repack mismatch")
    return bytes(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    image = build(args.stock.read_bytes())
    with args.output.open("xb") as fp:
        fp.write(image)
    require(args.output.read_bytes() == image, "Failed disk verification")
    print(hashlib.sha256(image).hexdigest(), args.output)


if __name__ == "__main__":
    main()
