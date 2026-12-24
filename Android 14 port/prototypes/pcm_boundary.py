"""Stage bytes captured from the R9 writer into the R9-02 float path."""

import hashlib, struct
import unicorn as uc
from unicorn.arm_const import *
from elftools.elf.elffile import ELFFile
from fiio_stub import ROOT


class Boundary:
    def __init__(self):
        self.vm = v = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_ARM)
        v.mem_map(0, 0x400000)
        with (ROOT / "hw/audio.primary.sdm660.so").open("rb") as f:
            assert (
                hashlib.file_digest(f, "sha256").hexdigest()
                == "cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78"
            )
            for s in ELFFile(f).iter_segments():
                if s["p_type"] == "PT_LOAD":
                    v.mem_write(s["p_vaddr"], s.data())
        v.reg_write(UC_ARM_REG_C1_C0_2, 0xF00000)
        v.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
        # Internal float converter, successful allocation and non-offload.
        v.mem_write(
            0xACB90,
            struct.pack("<I", 0xEA000000 | (((0x96270 - 0xACB98) // 4) & 0xFFFFFF)),
        )
        for pc, value in [(0xABB20, 0x240000), (0xABBD0, 0)]:
            v.mem_write(pc, struct.pack("<III", 0xE59F0000, 0xE12FFF1E, value))

    def convert(self, pcm):
        n = len(pcm)
        assert 0 < n <= 65536 and n % 8 == 0
        v = self.vm
        v.mem_write(0x200000, pcm)
        v.mem_write(0x240000, b"\xcc" * n + b"guard")
        for reg, value in [
            (UC_ARM_REG_R0, 0x300000),
            (UC_ARM_REG_R1, 0x200000),
            (UC_ARM_REG_R2, n),
            (UC_ARM_REG_SP, 0x3F0000),
            (UC_ARM_REG_LR, 0x3FF000),
        ]:
            v.reg_write(reg, value)
        v.emu_start(0x9A308, 0xAA520, count=2000000)
        assert v.reg_read(UC_ARM_REG_PC) == 0xAA520
        assert v.reg_read(UC_ARM_REG_R1) == 0x240000 and v.reg_read(UC_ARM_REG_R2) == n
        assert v.mem_read(0x240000 + n, 5) == b"guard"
        return bytes(v.mem_read(0x240000, n))
