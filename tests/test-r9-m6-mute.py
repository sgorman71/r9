"""Execute the guard's ARM64 spans on a Mac with simulated regmap callbacks."""
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / "scripts/r9-m6-mute.py"))
R, X = M["R"], M["X"]
stock = Path(sys.argv.pop(1))


def target(pc, ins):
    # B or BL with signed imm26.
    return pc + ((ins & 0x1ffffff) - (ins & 0x2000000)) * 4


def fixture(kernel):
    # Preserve internal offsets including conditional branches. Only redirect
    # the external calls to local mocks and replace the GPIO frame boilerplate.
    calls = {0x750044: "_update", 0x74f590: "_write_bus", 0x7507ac: "_read_bus",
             0x4a974c: "_latch"}
    asm = [".text"]
    for name, lo, end, setup in [
        ("init_bus", 0x4a92e4, 0x4a9364, ""),
        ("latch", 0x4a9794, 0x4a97e8, ""),
        ("direction", 0x4a9574, 0x4a95e8, "mov w20,w1\nmov w19,w2"),
        ("input_pin", 0x4a9470, 0x4a94d4, "mov w19,w1"),
    ]:
        asm.extend([f".globl _{name}", f"_{name}:"])
        if setup:
            asm.extend(["stp x29,x30,[sp,#-48]!", "stp x19,x20,[sp,#16]",
                        "str x21,[sp,#32]", setup])
        elif name == "latch":
            asm.append("stp x29,x30,[sp,#-16]!")
        for pc in range(lo, end, 4):
            ins = R["word"](kernel, pc)
            if ins >> 26 == 0x25:
                asm.append("bl " + calls[target(pc, ins)])
            else:
                asm.append(f".long {ins}")
        if setup:
            asm.extend(["ldr x21,[sp,#32]", "ldp x19,x20,[sp,#16]",
                        "ldp x29,x30,[sp],#48", "ret"])
        elif name == "latch":
            asm.extend(["ldp x29,x30,[sp],#16", "ret"])
    # Replay the exact ramp comparisons. Omit unrelated state loads and
    # abort if any nonzero-length route enters the variable table path.
    asm.extend([".globl _ramp", "_ramp:", "stp x24,x25,[sp,#-16]!", "mov w24,w0"])
    for pc in range(0xe043c0, 0xe0447c, 4):
        if pc in (0xe043c4, 0xe043c8, 0xe043cc):
            asm.append("nop")
        elif pc >= 0xe04418:
            asm.append("brk #0")
        else:
            asm.append(f".long {R['word'](kernel, pc)}")
    asm.extend(["mov w0,w24", "ldp x24,x25,[sp],#16", "ret"])
    return "\n".join(asm) + "\n"


class Guard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = stock.read_bytes()
        cls.base = X["build"](src)
        cls.image = M["build"](src)
        cls.kernel = R["unpack"](cls.image)

    def test_pins_and_layout(self):
        with self.assertRaises(ValueError):
            M["build"](b"wrong build")
        with self.assertRaises(ValueError):
            M["guard"](self.kernel)
        original = R["unpack"](self.base)
        restored = bytearray(self.kernel)
        for lo, hi in M["SPANS"]:
            restored[lo:hi] = original[lo:hi]
        for addr, before, after in M["EDITS"]:
            self.assertEqual(R["word"](restored, addr), after)
            struct.pack_into("<I", restored, addr, before)
        self.assertTrue(restored == original)
        other = bytearray(self.image)
        end = 4096 + R["align"](R["word"](self.base, 8))
        for lo, hi in [(8, 12), (576, 596), (4096, end), (R["DIGEST"], R["DIGEST"]+32)]:
            other[lo:hi] = self.base[lo:hi]
        self.assertTrue(other == self.base)
        self.assertIn(b"androidboot.selinux=enforcing", X["BOOT"]["command_line"](other).split())

    def test_codec(self):
        w = lambda pc: R["word"](self.kernel, pc)
        self.assertEqual(target(0xe031b4, w(0xe031b4)), 0xe02f44)
        self.assertEqual(w(0xe031b4) >> 26, 5)
        for pc, reg in [(0xe058b4, 19), (0xe058c4, 21), (0xe03234, 20), (0xe05160, 1)]:
            self.assertEqual(w(pc), 0x52800020 | reg)  # MOV Wn, #1
        self.assertEqual(w(0xe0335c), 0x2a1f03e8)
        self.assertEqual(w(0xe043c0), 0x2a1f03f8)
        self.assertEqual(w(0xe03378), 0xaa1f03ea)  # MOV X10, XZR
        self.assertEqual(w(0xe03384), 0xb86a792c)
        self.assertEqual(w(0xe033a0), 0xb86a792a)
        self.assertEqual(w(0xe05f50), 0x2a1f03e1)
        for i, reg in enumerate([16, 18, 20, 22, 17, 19, 21, 23]):
            pc = 0xe03600 + i*12
            self.assertEqual(w(pc-4), 0x52800000 | reg << 5)
            self.assertEqual(w(pc), 0x52801fe1)  # MOV W1, #255
            self.assertEqual(target(pc+4, w(pc+4)), 0xe03668)

    def test_arm64(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "guard.s").write_text(fixture(self.kernel))
            subprocess.run(["clang", "-arch", "arm64", "-std=c11", "-Wall", "-Wextra",
                            "-Werror", "guard.s", ROOT / "tests/r9-mute-bus.c", "-o", "check"],
                           cwd=work, check=True)
            subprocess.run([work / "check"], check=True)


if __name__ == "__main__":
    unittest.main()
