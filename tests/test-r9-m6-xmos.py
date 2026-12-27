"""Offline R9 boot validation. Supply stock boot.img to include ARM64 checks."""
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / "scripts/r9-m6-xmos.py"))
B, R = M["BOOT"], M["RGB"]
inputs = sys.argv[1:]
sys.argv[1:] = []


def wrapper(kernel, label):
    # Execute only register operations and branches on local test data.
    # Substitute the slot address, filp_open result and printk sink. Retain
    # original instruction spacing and page offsets for B.LO, CBNZ and ADRP.
    def words(lo, hi):
        start = 0xD8CE34 + lo
        return "\n".join(f".long {v}" for v, in struct.iter_unpack("<I", kernel[start:start+hi-lo]))

    return f"""
    .text
    .p2align 12
    .space 0xe34
    .globl _{label}
_{label}:
    mov x10, x19
    sub x19, x1, #0x590
    mov x9, x2
    nop
    {words(0x10, 0x18)}
    .rept 5
    nop
    .endr
    {words(0x2c, 0x54)}
    b 1f
    nop
    {words(0x5c, 0x6c)}
    b 1f
    nop
    {words(0x74, 0x8c)}
1:
    stp x0, x1, [x9]
    stp x2, x3, [x9, #16]
    mov x19, x10
    ret
"""


HARNESS = r"""
#include <assert.h>
#include <stdint.h>
typedef uintptr_t word;
extern void original(word, word *, word *);
extern void fixed(word, word *, word *);
static void check(word result, word initial, int failed) {
    word before = initial, after = initial, a[4], b[4];
    original(result, &before, a);
    fixed(result, &after, b);
    assert(before == (initial ? initial : result));
    assert(after == (initial ? initial : failed ? 0 : result));
    // The two copies occupy different code pages. Compare all message
    // pointers relative to the respective page, including the format.
    for (int i = 0; i < (initial ? 2 : 3); i++)
        assert(a[i] - (word)original == b[i] - (word)fixed);
    if (!initial && failed) assert(a[3] == result && b[3] == result);
    if (!initial && !failed) assert((b[0] & 4095) == 0x1a1);
}
int main(void) {
    for (word i = 1; i <= 4095; ++i) check(-i, 0, 1);
    check((word)-4096, 0, 0);
    check(0, 0, 0);
    check(0x12345000, 0, 0);
    check((word)-13, 0x12345000, 1);
    word slot = 0, args[4];
    fixed((word)-13, &slot, args);
    assert(!slot);
    fixed(0x12345000, &slot, args);
    assert(slot == 0x12345000);
    fixed(0x67890000, &slot, args);
    assert(slot == 0x12345000);
}
"""


class Xmos(unittest.TestCase):
    def test_wrong_input(self):
        with self.assertRaises(ValueError):
            M["build"](b"unrecognized stock")
        with self.assertRaises(ValueError):
            M["corrected"](bytes(128))


@unittest.skipUnless(len(inputs) == 1, "supply pinned stock boot.img")
class Image(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stock = Path(inputs[0]).read_bytes()
        cls.base = B["build"](stock, R["build"](stock))[0]
        cls.image = M["build"](stock)
        cls.original = R["unpack"](cls.base)
        cls.fixed = R["unpack"](cls.image)

    def test_kernel_diff(self):
        restored = bytearray(self.fixed)
        for pos, word in ((0xd8ce64, 0xd503201f), (0xd8cea8, 0xf902ca60), (0xd8ceb4, 0x91068420)):
            self.assertEqual(R["word"](restored, pos), word)
            restored[pos:pos+4] = self.original[pos:pos+4]
        self.assertTrue(restored == self.original)
        with self.assertRaises(ValueError):
            M["corrected"](self.fixed)

    def test_sections(self):
        self.assertEqual(len(self.image), 67108864)
        line = B["command_line"](self.image)
        self.assertIn(b"androidboot.selinux=enforcing", line.split())
        self.assertEqual(line, B["command_line"](self.base))
        capacity = R["align"](R["word"](self.base, 8))
        self.assertEqual(capacity, R["align"](R["word"](self.image, 8)))
        normalized = bytearray(self.image)
        offset = R["DIGEST"]
        for start, end in ((8, 12), (576, 596), (4096, 4096+capacity), (offset, offset+32)):
            normalized[start:end] = self.base[start:end]
        self.assertTrue(normalized == self.base)

    def test_arm64(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            asm = wrapper(self.original, "original") + wrapper(self.fixed, "fixed")
            (path / "fixture.s").write_text(asm)
            (path / "check.c").write_text(HARNESS)
            subprocess.run(["clang", "-arch", "arm64", "-Wall", "-Wextra", "-Werror",
                            "fixture.s", "check.c", "-o", "check"], cwd=path, check=True)
            subprocess.run([path / "check"], cwd=path, check=True)


if __name__ == "__main__":
    unittest.main()
