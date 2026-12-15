"""Offline command-3 simulator. Never executes firmware or contacts a device."""
from dataclasses import dataclass
import argparse
import hashlib
import importlib.util
from pathlib import Path
import random
import re
import struct
import subprocess
import sys
import unittest

MASK = 0xffffffff
DEVICE = 0x4000123456


@dataclass(frozen=True)
class Layout:
    entry: int
    block: int
    blue: int
    end: int
    send: int
    wait: int
    error: int
    table: int
    command_reg: int
    reference: str


def load_builder(path):
    # Both builders are named build.py. Keep them distinct even in one process.
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def decode(kernel, layout):
    # A memory-only Mach-O wrapper lets Apple's objdump decode the actual bytes.
    n = layout.end - layout.entry
    header = struct.pack("<8I", 0xfeedfacf, 0x100000c, 0, 1, 1, 152, 0, 0)
    header += struct.pack("<II16sQQQQIIII", 25, 152, b"", layout.entry, n, 184, n, 7, 5, 1, 0)
    header += struct.pack("<16s16sQQ8I", b"__text", b"__TEXT", layout.entry, n, 184, 2,
                          0, 0, 0x80000400, 0, 0, 0)
    raw = subprocess.check_output(["xcrun", "llvm-objdump", "-d", "--no-show-raw-insn", "-"],
                                  input=header + kernel[layout.entry:layout.end])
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


def trace(program, kernel, value, layout):
    # Model only the color path and mock both calls. Poison scratch registers
    # at every call and retain only what AArch64 guarantees across a call.
    reg = {19: DEVICE, layout.command_reg: 3, 21: value & MASK, 22: 0xfeedface}
    def read(arg):
        if isinstance(arg, int):
            return arg
        if arg in ("wzr", "xzr", "sp"):
            return 0
        v = reg[int(arg[1:])]
        return v & MASK if arg[0] == 'w' else v

    def write(arg, v):
        reg[int(arg[1:])] = v & (MASK if arg[0] == "w" else 0xffffffffffffffff)

    pc, packet, events = layout.entry, bytearray(2), []
    flags = None
    for _ in range(1100):
        if pc == layout.end or pc == layout.error:
            return events, pc
        op, a = program[pc]
        pc += 4
        if op == "bl":
            if a[0] == layout.send:
                if (reg[0], reg[1], reg[2]) != (DEVICE, 3, 4):
                    raise AssertionError("wrong send arguments")
                events.append(tuple(packet))
            elif a[0] == layout.wait:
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
            if a[3:] != ["sxtw", 2] or read(a[1]) != layout.table or read(a[2]) >= 8:
                raise AssertionError("unsafe table load")
            write(a[0], struct.unpack_from("<I", kernel, layout.table + 4 * read(a[2]))[0])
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


def expected(rgb, layout):
    return ([(0, 0)] + ["wait"]*80 + [(1, rgb >> 16 & 255)] + ["wait"]*30
            + [(2, rgb >> 8 & 255)] + ["wait"]*30 + [(3, rgb & 255)], layout.end)


class DriverChecks:
    """Mixed into each platform suite with an independently specified layout."""

    other_stock = None

    @classmethod
    def setUpClass(cls):
        cls.stock = cls.stock_path.read_bytes()
        cls.image = cls.image_path.read_bytes()
        cls.orig, cls.new = map(cls.builder.unpack, (cls.stock, cls.image))
        cls.before, cls.after = decode(cls.orig, cls.layout), decode(cls.new, cls.layout)

    def test_layout_and_reproduction(self):
        self.assertEqual(self.builder.build(self.stock), self.image)
        self.assertEqual(hashlib.sha256(self.image).hexdigest(), self.layout.reference)
        self.assertEqual(len(self.stock), len(self.image))
        pos = 4096 + self.builder.align(self.builder.word(self.stock, 8))
        for start, end in [(0,8), (12,576), (596,4096), (pos,self.builder.DIGEST), (self.builder.DIGEST+32,None)]:
            self.assertEqual(self.stock[start:end], self.image[start:end])
        self.assertEqual(len(self.orig), len(self.new))
        for start, end in [(0,self.layout.entry), (self.layout.entry+4,self.layout.block), (self.layout.blue,None)]:
            self.assertEqual(self.orig[start:end], self.new[start:end])
        for img, k in [(self.stock,self.orig), (self.image,self.new)]:
            self.assertEqual(subprocess.check_output(["gzip","-dc"],input=img[4096:4096+self.builder.word(img,8)]), k)

    def test_wrong_input(self):
        inputs = [self.image, b"", self.stock[:-1]]
        if self.other_stock is not None:
            inputs.append(self.other_stock)
        for invalid in inputs:
            with self.assertRaisesRegex(ValueError, "Requires exact stock"):
                self.builder.build(invalid)

    def test_legacy(self):
        for i in [*range(16), 255, 0xffffff, 0x02000000, 0x7fffffff, 0x80000000, MASK]:
            result = trace(self.after, self.new, i, self.layout)
            self.assertEqual(result, trace(self.before, self.orig, i, self.layout))
            if i < 8:
                self.assertEqual(result, expected(self.builder.PALETTE[i], self.layout))
            else:
                self.assertEqual(result, ([], self.layout.error) if i >= 2**31 else ([(0,1)], self.layout.end))

    def test_rgb(self):
        rng = random.Random(106)
        colors = [0, 1, 7, 8, 0xffffff, 0x123456, 0xff69b4, 0x40e0d0, 0x9370db]
        colors.extend(i * factor for i in range(256) for factor in (1, 256, 65536, 0x010101))
        colors.extend(rng.randrange(1 << 24) for _ in range(1024))
        for rgb in colors:
            self.assertEqual(trace(self.after, self.new, 0x01000000 | rgb, self.layout), expected(rgb, self.layout), hex(rgb))


def run(suite):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("image", type=Path)
    parser.add_argument("--reject", type=Path, help="also verify rejection of another build")
    args = parser.parse_args()
    if args.reject:
        wrong = args.reject.read_bytes()
        if len(wrong) != 64 * 1024 * 1024 or not wrong.startswith(b"ANDROID!"):
            parser.error("--reject expects a 64 MiB Android boot image")
        suite.other_stock = wrong
    suite.stock_path, suite.image_path = args.stock, args.image
    unittest.main(argv=[sys.argv[0]], verbosity=2)
