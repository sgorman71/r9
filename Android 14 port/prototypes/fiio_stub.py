"""Execute the pinned ARM32 HIDL dispatch, request readers and callback in Unicorn.
No Android runtime, kernel IPC or physical audio endpoint is used.
"""

from pathlib import Path
import hidl_support as hb
import hashlib
import struct
import unicorn as uc
from unicorn.arm_const import *
from elftools.elf.elffile import ELFFile
from open_stream import TOKEN, OPEN, Open, Config

ROOT = Path(__file__).resolve().parents[2] / "scratch/vendor/lib"
COMMON = 0x100000
HOST = 0x200000
SP = 0x2F0000
STOP = 0x2FF000
STUB, DEVICE, VTABLE, REQUEST, REPLY, FUN, TABLE, CLOSURE = range(
    0x220000, 0x220800, 0x100
)
RESULT, STREAM, SUGGEST, BINDER, TOKEN_PTR = range(0x221000, 0x221500, 0x100)
HASHES = (
    "f47cb04a799d6bd4d39e3535b59ed15b49417b1fe0477065dafdb1a7048bffa8",
    "9cdb8d31c07b4eda573682e016d29a8e3ceba03beb4beb11f32bb19350d46664",
)


class Stub:
    def __init__(
        self,
        msg=Open(),
        *,
        operations=None,
        result=0,
        stream=True,
        suggested=None,
        fault="",
        error=-22,
        callbacks=1,
    ):
        self.ops = list(msg.operations() if operations is None else operations)
        self.result, self.stream = result, stream
        self.suggested = suggested.pack() if suggested else None
        self.fault, self.error, self.callbacks = fault, error, callbacks
        self.calls, self.reply, self.roots, self.events = [], [], {}, []
        self.completions = 0
        self.trap = None
        self.vm = v = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_ARM)
        v.mem_map(0, 0x300000)
        for base, suffix, digest in zip((0, COMMON), ("", ".common"), HASHES):
            with (ROOT / f"android.hardware.audio{suffix}@6.0.so").open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise ValueError("unexpected beta library")
                for seg in ELFFile(f).iter_segments():
                    if seg["p_type"] == "PT_LOAD":
                        v.mem_write(base + seg["p_vaddr"], seg.data())
        hb.load(v, 32)
        self.r, self.w = v.reg_read, v.reg_write
        self.w(UC_ARM_REG_C1_C0_2, 0xF00000)
        self.w(UC_ARM_REG_FPEXC, 0x40000000)
        self.put(0x801B8, TOKEN_PTR)
        self.put(TOKEN_PTR, TOKEN_PTR + 8)
        v.mem_write(TOKEN_PTR + 8, TOKEN.encode() + b"\0")
        # Synthetic C++ device and completion function. The service creates
        # its own openOutputStream callback closure and selects its vtable.
        for addr, value in [
            (STUB + 64, DEVICE),
            (DEVICE, VTABLE),
            (VTABLE + 0x74, HOST),
            (FUN + 16, FUN + 32),
            (FUN + 32, TABLE),
            (TABLE + 8, HOST + 4),
            (TABLE + 0x14, HOST + 8),
            (TABLE + 0x18, HOST + 12),
            (BINDER, VTABLE),
            (SP + 4, FUN),
            (RESULT, result),
            (STREAM, DEVICE if stream else 0),
        ]:
            self.put(addr, value)
        if self.suggested is not None:
            v.mem_write(SUGGEST, self.suggested)
        for lo, hi in [
            (hb.BASE + 0x6A400, hb.BASE + 0x6AA00),
            (0x77610, 0x79000),
            (COMMON + 0x34C0, COMMON + 0x3580),
            (HOST, HOST + 20),
            (0x3D452, 0x3D452),
            (0x3D26C, 0x3D26C),
        ]:
            v.hook_add(uc.UC_HOOK_CODE, self.hook, begin=lo, end=hi)

    def put(self, addr, value):
        self.vm.mem_write(addr, struct.pack("<I", value & 0xFFFFFFFF))

    def get(self, addr):
        return struct.unpack("<I", self.vm.mem_read(addr, 4))[0]

    def args(self, *values):
        for i, x in enumerate(values):
            self.w(UC_ARM_REG_R0 + i, x)

    def take(self, name):
        self.events.append(name)
        if self.fault == name or not self.ops or self.ops[0][0] != name:
            return None
        return self.ops.pop(0)[1]

    def stop(self, reason):
        self.trap = reason
        self.vm.emu_stop()

    def hook(self, v, pc, size, _):
        a, b, c, d = (self.r(UC_ARM_REG_R0 + i) for i in range(4))
        sp, lr = self.r(UC_ARM_REG_SP), self.r(UC_ARM_REG_LR)
        ret = 0
        if pc in (0x77FB0, 0x77E00, 0x77E10):
            target = {
                0x77FB0: 0x37C5C,
                0x77E00: COMMON + 0x2A22,
                0x77E10: COMMON + 0x2A84,
            }[pc]
            self.events.append(hex(target))
            self.w(UC_ARM_REG_PC, target | 1)
            return
        if pc == 0x77D80:
            assert a == REQUEST
            ret = int(self.take("token") == bytes(v.mem_read(b, len(TOKEN))).decode())
        elif pc == 0x778D0:
            raw = self.take("handle" if not self.roots else "flags")
            if raw is None or len(raw) != 4:
                ret = self.error
            else:
                v.mem_write(b, raw)
        elif pc == 0x77DF0:
            idx = len(self.roots) + 1
            key = ("device", "config", "metadata")[idx - 1]
            raw = self.take(key)
            if raw is None or len(raw) != b:
                ret = self.error
            else:
                addr = 0x230000 + idx * 256
                self.roots[idx] = addr
                self.put(c, idx)
                self.put(d, addr)
                v.mem_write(addr, raw)
        elif pc == COMMON + 0x34D0:
            assert c == 1 and d in (16, 32) and a == self.roots[c] + d and b == REQUEST
            self.w(UC_ARM_REG_PC, hb.BASE + 0x31F01)
            return
        elif pc == hb.BASE + 0x6A990:
            self.w(UC_ARM_REG_PC, hb.BASE + 0x2F65D)
            return
        elif pc == hb.BASE + 0x6A9A0:
            offset = self.get(sp)
            assert a == REQUEST and d == 1 and offset in (16, 32)
            raw = self.take({16: "bus", 32: "submix"}[offset])
            if raw is None or len(raw) != b or b > 65536:
                ret = self.error
            else:
                addr = 0x240000 if offset == 16 else 0x250000
                v.mem_write(addr, raw)
                self.put(self.roots[1] + offset, addr)
                self.put(self.get(sp + 4), addr)
        elif pc == hb.BASE + 0x6A6E0:
            self.events.append("string rejection")
        elif pc == COMMON + 0x34F0:
            assert a == REQUEST and d == 3 and self.get(sp) == 0
            raw = self.take("tracks")
            if raw is None or len(raw) != b or b > 65536:
                ret = self.error
            else:
                addr = 0x260000 if b else 0
                if b:
                    v.mem_write(addr, raw)
                self.put(c, 4)
                self.put(self.get(sp + 4), addr)
                self.put(self.roots[3], addr)
        elif pc == HOST:
            assert b == DEVICE and d == self.roots[1]
            cfg, flags, meta, cb = [self.get(sp + i) for i in (0, 4, 8, 12)]
            assert cfg == self.roots[2] and meta == self.roots[3]
            if self.suggested is None:
                v.mem_write(SUGGEST, bytes(v.mem_read(cfg, 88)))
            strings = tuple(
                bytes(v.mem_read(self.get(d + i), self.get(d + i + 8)))
                for i in (16, 32)
            )
            tracks = (
                bytes(v.mem_read(self.get(meta), 12 * self.get(meta + 8)))
                if self.get(meta)
                else b""
            )
            self.calls.append(
                (
                    c,
                    bytes(v.mem_read(d, 12)),
                    strings,
                    bytes(v.mem_read(cfg, 88)),
                    flags,
                    tracks,
                )
            )
            self.closure = self.get(cb + 16)
            self.back = lr
            self.count = 0
            self.events.append("endpoint")
            return self.callback()
        elif pc == HOST + 16:
            return self.callback()
        elif pc == HOST + 4:
            ret = FUN + 32
        elif pc == HOST + 12:
            assert b == REPLY
            self.completions += 1
            self.events.append("complete")
        elif pc == 0x77640:
            assert a == 20
            ret = CLOSURE
        elif pc == 0x780C0:
            assert b == 0xFFFFFFFC
            self.events.append("exception -4")
            v.mem_write(a, bytes(20))
            self.put(a, b)
        elif pc == 0x77D90:
            v.mem_write(a, bytes(20))
        elif pc == 0x77DA0:
            assert b == REPLY
            if self.fault == "status":
                ret = self.error
            else:
                self.reply.append(("status", self.get(a)))
        elif pc == 0x777D0:
            self.put(a, 0 if self.fault == "cache" else BINDER)
        elif pc in (0x77940, 0x782B0, 0x77930):
            assert a == REPLY
            name = {0x77940: "result", 0x782B0: "binder", 0x77930: "suggested"}[pc]
            if self.fault == name:
                ret = self.error
            elif name == "result":
                self.reply.append((name, b))
            elif name == "binder":
                self.reply.append((name, self.get(b)))
            else:
                assert c == 88
                self.reply.append((name, bytes(v.mem_read(b, c))))
        elif pc == 0x77DD0:
            return self.stop(
                "missing callback" if lr == 0x37E23 else "duplicate callback"
            )
        elif pc == 0x3D26C:
            return self.stop("empty completion")
        elif pc == 0x77DC0:
            if self.fault == "return_status":
                return self.stop("assertOk")
        elif pc not in (0x77860, 0x77770, 0x77780, 0x77800, 0x3D452, HOST + 8):
            raise RuntimeError(f"unexpected call {pc:x} from {lr:x}")
        self.w(UC_ARM_REG_R0, ret & 0xFFFFFFFF)
        self.w(UC_ARM_REG_PC, lr)

    def callback(self):
        if self.count == self.callbacks:
            self.w(UC_ARM_REG_PC, self.back)
            return
        self.count += 1
        target = self.get(self.get(self.closure) + 0x18)
        assert target == 0x3F1C9
        self.events.append("callback")
        self.args(self.closure, RESULT, STREAM, SUGGEST)
        self.w(UC_ARM_REG_LR, HOST + 16)
        self.w(UC_ARM_REG_PC, target)

    def run(self, transaction=OPEN):
        if self.fault == "empty_completion":
            self.put(FUN + 16, 0)
        self.args(STUB, transaction, REQUEST, REPLY)
        self.w(UC_ARM_REG_SP, SP)
        self.w(UC_ARM_REG_LR, STOP)
        self.vm.emu_start(0x3941D, STOP, count=5000)
        if self.trap:
            return self.trap
        assert self.r(UC_ARM_REG_PC) == STOP and self.r(UC_ARM_REG_SP) == SP
        return struct.unpack("<i", struct.pack("<I", self.r(UC_ARM_REG_R0)))[0]
