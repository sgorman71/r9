"""Offline command-3 simulator. Never executes firmware or contacts a device."""
import argparse
import hashlib
from pathlib import Path
import random
import re
import struct
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kernel" / "android-10"))
import build

STOCK_PATH = ROOT / "inbox" / "stock-boot.img"
IMAGE_PATH = ROOT / "inbox" / "rgb-test.img"
REFERENCE = "29130624f8d666de8632bc0a8bae2d4a97814dd1f24c9f9372f71e88f56c7a7f"
BASE = 0xd7a964
END = 0xd7ab0c
SEND = 0xd7ab54
WAIT = 0x1056074
ERROR = 0xd7ab10
TABLE = 0x16b9228
MASK = 0xffffffff
DEVICE = 0x4000123456


def decode(kernel):
    # A memory-only Mach-O wrapper lets Apple's objdump decode the actual bytes.
    n = END - BASE
    header = struct.pack("<8I", 0xfeedfacf, 0x100000c, 0, 1, 1, 152, 0, 0)
    header += struct.pack("<II16sQQQQIIII", 25, 152, b"", BASE, n, 184, n, 7, 5, 1, 0)
    header += struct.pack("<16s16sQQ8I", b"__text", b"__TEXT", BASE, n, 184, 2,
                          0, 0, 0x80000400, 0, 0, 0)
    raw = subprocess.check_output(["xcrun", "llvm-objdump", "-d", "--no-show-raw-insn", "-"],
                                  input=header + kernel[BASE:END])
    program = {}
    for line in raw.decode().splitlines():
        match = re.match(r"\s*([0-9a-f]+):\s+(\S+)\s*(.*)", line)
        if not match:
            continue
        pc, op, args = match.groups()
        args = re.split("[;<]", args)[0]
        tokens = re.findall(r"0x[0-9a-f]+|[a-z]+[0-9]*|[0-9]+", args)
        program[int(pc, 16)] = op, [int(t, 0) if t[0].isdigit() else t for t in tokens]
    return program


def trace(program, kernel, value):
    # Model only the color path and mock both calls. Poison scratch registers
    # at every call and retain only what AArch64 guarantees across a call.
    reg = {19: DEVICE, 20: 3, 21: value & MASK, 22: 0xfeedface}
    def read(arg):
        if isinstance(arg, int):
            return arg
        if arg in ("wzr", "xzr", "sp"):
            return 0
        v = reg[int(arg[1:])]
        return v & MASK if arg[0] == 'w' else v

    def write(arg, v):
        reg[int(arg[1:])] = v & (MASK if arg[0] == "w" else 0xffffffffffffffff)

    pc, packet, events = BASE, bytearray(2), []
    flags = None
    for _ in range(1100):
        if pc == END or pc == ERROR:
            return events, pc
        op, a = program[pc]
        pc += 4
        if op == "bl":
            if a[0] == SEND:
                if (reg[0], reg[1], reg[2]) != (DEVICE, 3, 4):
                    raise AssertionError("wrong send arguments")
                events.append(tuple(packet))
            elif a[0] == WAIT:
                if reg[0] != 0x418958:
                    raise AssertionError("wrong delay")
                events.append("wait")
            else:
                raise AssertionError("unexpected call")
            for i in (0, 1, 2, 8, 9):
                reg.pop(i, None)
            flags = None
        elif op == "cmp":
            flags = read(a[0]), read(a[1])
        elif op in ("b.lt", "b.eq", "b.hs"):
            x, y = flags
            if {"b.lt": (x ^ 0x80000000) < (y ^ 0x80000000),
                "b.eq": x == y, "b.hs": x >= y}[op]:
                pc = a[0]
        elif op == "b":
            pc = a[0]
        elif op == "tbnz":
            if read(a[0]) & (1 << a[1]):
                pc = a[2]
        elif op == "cbnz":
            if read(a[0]):
                pc = a[1]
        elif op in ("mov", "adrp"):
            write(a[0], read(a[1]))
        elif op == "movk":
            write(a[0], (read(a[0]) & ~(65535 << a[3])) | (a[1] << a[3]))
        elif op in ("add", "sub", "lsl", "lsr", "orr"):
            x, y = read(a[1]), read(a[2])
            write(a[0], {"add": x+y, "sub": x-y, "lsl": x<<y, "lsr": x>>y, "orr": x|y}[op])
        elif op == "ldr":
            if a[3:] != ["sxtw", 2] or read(a[1]) != TABLE or read(a[2]) >= 8:
                raise AssertionError("unsafe table load")
            write(a[0], build.word(kernel, TABLE + 4 * read(a[2])))
        elif op in ("strh", "strb"):
            if a[1] != "sp" or a[2] not in ([4] if op == "strh" else [4, 5]):
                raise AssertionError("unexpected store")
            if op == "strh":
                packet[:] = struct.pack("<H", read(a[0]) & 65535)
            else:
                packet[a[2]-4] = read(a[0]) & 255
        else:
            raise AssertionError((hex(pc-4), op, a))
    raise AssertionError("did not terminate")


def expected(rgb):
    return ([(0, 0)] + ["wait"]*80 + [(1, rgb >> 16 & 255)] + ["wait"]*30
            + [(2, rgb >> 8 & 255)] + ["wait"]*30 + [(3, rgb & 255)], END)


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = Path(STOCK_PATH).read_bytes()
        cls.image = Path(IMAGE_PATH).read_bytes()
        cls.orig, cls.new = map(build.unpack, (cls.stock, cls.image))
        cls.before, cls.after = map(decode, (cls.orig, cls.new))

    def test_layout_and_reproduction(self):
        self.assertEqual(build.build(self.stock), self.image)
        self.assertEqual(hashlib.sha256(self.image).hexdigest(), REFERENCE)
        self.assertEqual(len(self.stock), len(self.image))
        pos = 4096 + build.align(build.word(self.stock, 8))
        for start, end in [(0,8), (12,576), (596,4096), (pos,build.DIGEST), (build.DIGEST+32,None)]:
            self.assertEqual(self.stock[start:end], self.image[start:end])
        self.assertEqual(len(self.orig), len(self.new))
        for start, end in [(0,BASE), (BASE+4,0xd7aa64), (0xd7aae4,None)]:
            self.assertEqual(self.orig[start:end], self.new[start:end])
        for img, k in [(self.stock,self.orig), (self.image,self.new)]:
            self.assertEqual(subprocess.check_output(["gzip","-dc"],input=img[4096:4096+build.word(img,8)]), k)

    def test_wrong_input(self):
        for invalid in (self.image, b"", self.stock[:-1]):
            with self.assertRaisesRegex(ValueError, "Requires exact stock"):
                build.build(invalid)

    def test_legacy(self):
        for i in [*range(16), 255, 0xffffff, 0x02000000, 0x7fffffff, 0x80000000, MASK]:
            result = trace(self.after, self.new, i)
            self.assertEqual(result, trace(self.before, self.orig, i))
            if i < 8:
                self.assertEqual(result, expected(build.PALETTE[i]))
            else:
                self.assertEqual(result, ([], ERROR) if i >= 2**31 else ([(0,1)], END))

    def test_rgb(self):
        rng = random.Random(106)
        colors = [0, 1, 7, 8, 0xffffff, 0x123456, 0xff69b4, 0x40e0d0, 0x9370db]
        colors.extend(i * factor for i in range(256) for factor in (1, 256, 65536, 0x010101))
        colors.extend(rng.randrange(1 << 24) for _ in range(1024))
        for rgb in colors:
            self.assertEqual(trace(self.after, self.new, 0x01000000 | rgb), expected(rgb), hex(rgb))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    STOCK_PATH, IMAGE_PATH = args.stock, args.image
    unittest.main(argv=[sys.argv[0]], verbosity=2)
