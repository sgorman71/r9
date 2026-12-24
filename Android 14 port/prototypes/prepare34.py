"""R9 StreamOut transaction 30 with synthetic endpoint and native reply closure."""

from fiio_stub import (
    Stub,
    DEVICE,
    VTABLE,
    HOST,
    TOKEN_PTR,
    STUB,
    REQUEST,
    REPLY,
    RESULT,
    STOP,
    SP,
)
from unicorn.arm_const import *
import struct

TOKEN_OUT = "android.hardware.audio@6.0::IStreamOut"
DESC = 0x271000
INFO = 0x273000


def descriptor(i, size):
    # One synthetic shared-memory handle per FMQ. Counters count bytes.
    width = (4, 1, 32)[i]
    extent = (4, size, 32)[i]
    regions = [(0, 8), (8, 8), (16, extent)]
    if i == 1:
        regions.append(((16 + extent + 7) & ~7, 4))
    grants = b"".join(struct.pack("<III4xQ", 0, 0, offset, n) for offset, n in regions)
    addr = DESC + i * 256
    root = struct.pack("<QIIQII", addr + 32, len(regions), 0, addr + 160, width, 1)
    return root, grants


class Prepare(Stub):
    def __init__(self, operations, **kw):
        super().__init__(operations=operations, **kw)
        self.put(0x801E4, TOKEN_PTR)
        self.vm.mem_write(TOKEN_PTR + 8, TOKEN_OUT.encode() + b"\0")
        self.put(VTABLE + 0xA8, HOST)
        self.vm.mem_write(INFO, struct.pack("<qq", 120, 121))
        self.queue = -1
        self.words = []

    def hook(self, v, pc, size, user):
        a, b, c, d = [self.r(UC_ARM_REG_R0 + i) for i in range(4)]
        lr = self.r(UC_ARM_REG_LR)
        sp = self.r(UC_ARM_REG_SP)
        rc = 0
        if pc == 0x78E10:
            self.events.append("prepareForWriting")
            self.w(UC_ARM_REG_PC, 0x68B29)
            return
        if pc == 0x77D80:
            rc = int(
                self.take("token") == bytes(v.mem_read(b, len(TOKEN_OUT))).decode()
            )
        elif pc == 0x77DB0:
            raw = self.take(("unit", "size")[len(self.words)])
            if raw is None or len(raw) != 4:
                rc = -22
            else:
                self.words.append(struct.unpack("<I", raw)[0])
                v.mem_write(b, raw)
        elif pc == HOST:
            assert b == DEVICE and [c, d] == self.words
            self.calls.append((c, d))
            if not c or not d or c * d > 65536:
                self.result = 2  # bounded fixture
                self.put(RESULT, 2)
            for i in range(3):
                root, grants = descriptor(i, c * d)
                addr = DESC + 256 * i
                if not self.result:
                    v.mem_write(addr, root + grants)
                    v.mem_write(addr + 160, struct.pack("<iiii", 12, 1, 0, 101 + i))
                else:
                    v.mem_write(INFO, bytes(16))
            self.closure = self.get(self.get(sp) + 16)
            self.back = lr
            self.count = 0
            return self.callback()
        elif pc == 0x77930:
            assert a == REPLY
            self.queue += 1
            assert c == (16 if self.queue == 3 else 32)
            self.put(d, self.queue + 1)
            self.reply.append(
                ("thread" if self.queue == 3 else "root", bytes(v.mem_read(b, c)))
            )
        elif pc == 0x77990:
            assert self.get(sp) == self.queue + 1 and self.get(sp + 4) == 0
            self.put(d, 20 + self.queue)
            self.reply.append(("grants", bytes(v.mem_read(b, c)) if c else b""))
            if self.fault == "grants":
                rc = -22
        elif pc == 0x78BF0:
            assert c == self.queue + 1 and d == 16
            self.reply.append(("native", bytes(v.mem_read(b, 16)) if b else b""))
            if self.fault == "native":
                rc = -22
        elif pc == 0x77DD0:
            return self.stop(
                "missing callback" if lr == 0x68C5D else "duplicate callback"
            )
        else:
            return super().hook(v, pc, size, user)
        self.w(UC_ARM_REG_R0, rc & 0xFFFFFFFF)
        self.w(UC_ARM_REG_PC, lr)

    def callback(self):
        if self.count == self.callbacks:
            self.w(UC_ARM_REG_PC, self.back)
            return
        self.count += 1
        fn = self.get(self.get(self.closure) + 24)
        assert fn == 0x6FC45
        self.events.append("callback")
        self.args(self.closure, RESULT, DESC, DESC + 256)
        sp = self.r(UC_ARM_REG_SP)
        self.put(sp, DESC + 512)
        self.put(sp + 4, INFO)
        self.w(UC_ARM_REG_LR, HOST + 16)
        self.w(UC_ARM_REG_PC, fn)

    def run(self, tx):
        assert tx == 30
        self.args(STUB, tx, REQUEST, REPLY)
        self.w(UC_ARM_REG_SP, SP)
        self.w(UC_ARM_REG_LR, STOP)
        self.vm.emu_start(0x6A445, STOP, count=5000)
        if self.trap:
            return self.trap
        assert self.r(UC_ARM_REG_PC) == STOP and self.r(UC_ARM_REG_SP) == SP
        return struct.unpack("<i", struct.pack("<I", self.r(UC_ARM_REG_R0)))[0]
