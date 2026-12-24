"""Single-step beta ARM32 WriteThread over the same pages as the API 34 client."""

import hashlib, struct, mmap, ctypes
from elftools.elf.elffile import ELFFile
import unicorn as uc
from unicorn.arm_const import *
from fiio_stub import ROOT
from android34 import Android34, prepare

CMD, DATA, STATUS = 0x500000, 0x510000, 0x530000
BASES = (CMD, DATA, STATUS)
THREAD, STOPFLAG, STREAM, BUFFER = 0x100000, 0x101000, 0x102000, 0x110000
PCM, REPORT = 0x160000, 0x180000


class Implementation:
    def __init__(self):
        self.vm = v = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_ARM)
        v.ctl_set_cpu_model(UC_CPU_ARM_MAX)
        v.mem_map(0, 0x200000)
        with (ROOT / "hw/android.hardware.audio@6.0-impl.so").open("rb") as f:
            assert (
                hashlib.file_digest(f, "sha256").hexdigest()
                == "ae93a74175603e31aa1e44452ec5943ac159f25605476e1ffe4cfee3d9156e73"
            )
            for seg in ELFFile(f).iter_segments():
                if seg["p_type"] == "PT_LOAD":
                    v.mem_write(seg["p_vaddr"], seg.data())
        self.r, self.w = v.reg_read, v.reg_write
        self.w(UC_ARM_REG_C1_C0_2, 0xF00000)
        self.w(UC_ARM_REG_FPEXC, 0x40000000)


class Writer(Implementation):
    def __init__(self, client):
        self.client = client
        super().__init__()
        v = self.vm
        self.pages = []
        self.captured = []
        self.write_result = None
        for i, (root, grants, fd, regions) in enumerate(client.queues):
            base = BASES[i]
            length = (regions[-1][2] + regions[-1][3] + 4095) & ~4095
            page = mmap.mmap(-1, length)
            self.pages.append(page)
            ptr = ctypes.addressof(ctypes.c_char.from_buffer(page))
            for vm in (v, client.vm):
                vm.mem_map_ptr(base, length, uc.UC_PROT_READ | uc.UC_PROT_WRITE, ptr)
            queue = 0x130000 + i * 0x1000
            desc = queue + 256
            v.mem_write(desc, root + grants)
            self.put(desc, desc + 32)
            self.put(THREAD + 0x2C + i * 4, queue)
            for j, x in enumerate((desc, base + 16, base, base + 8)):
                self.put(queue + j * 4, x)
            if i == 1:
                self.capacity = regions[2][3]
                self.event = base + regions[3][2]
        for k, x in (
            (0x24, STOPFLAG),
            (0x28, STREAM),
            (0x38, self.event),
            (0x3C, BUFFER),
        ):
            self.put(THREAD + k, x)
        self.put(STREAM + 0x40, 0x140000)
        self.put(STREAM + 0x38, 0x140004)
        for lo, hi in [(0x23300, 0x24000), (0x22BF0, 0x22C14), (0x140000, 0x140004)]:
            v.hook_add(uc.UC_HOOK_CODE, self.hook, begin=lo, end=hi)

    def put(self, addr, x):
        self.vm.mem_write(addr, struct.pack("<I", x))

    def get(self, addr):
        return struct.unpack("<I", self.vm.mem_read(addr, 4))[0]

    def hook(self, v, pc, size, _):
        a, b, c, d = [self.r(UC_ARM_REG_R0 + i) for i in range(4)]
        lr = self.r(UC_ARM_REG_LR)
        real = {0x23F20: 0x22718, 0x23F30: 0x22934, 0x23F40: 0x22A58, 0x23F50: 0x22818}
        if pc in real:
            self.w(UC_ARM_REG_PC, real[pc] | 1)
            return
        ret = 0
        if pc == 0x23D70:
            assert a == self.event and b == 1 and self.get(a) == 1
            self.put(c, 1)
            self.put(a, 0)
        elif pc == 0x23A70:
            assert a == self.event and b == 2
            self.put(a, 2)
            v.emu_stop()
            return
        elif pc == 0x22BF0:
            v.mem_write(a, bytes(v.mem_read(b, c)))
            ret = a
        elif pc == 0x22C14:
            q, m = divmod(a + (b << 32), c + (d << 32))
            ret = q
            self.w(UC_ARM_REG_R1, q >> 32)
            self.w(UC_ARM_REG_R2, m & 0xFFFFFFFF)
            self.w(UC_ARM_REG_R3, m >> 32)
        elif pc == 0x140000:
            self.captured.append(bytes(v.mem_read(b, c)))
            ret = c if self.write_result is None else self.write_result
        elif pc == 0x140004:
            ret = 23
        elif pc == 0x23EA0:
            v.mem_write(b, struct.pack("<Q", 128))
            v.mem_write(c, struct.pack("<QQ", 9, 456))
        elif pc == 0x23A20:
            ret = 2
        else:
            raise RuntimeError(hex(pc), hex(lr))
        self.w(UC_ARM_REG_R0, ret & 0xFFFFFFFF)
        self.w(UC_ARM_REG_PC, lr)

    def step(self):
        self.w(UC_ARM_REG_SP, 0x1F0000)
        self.w(UC_ARM_REG_R0, THREAD)
        self.w(UC_ARM_REG_LR, 0x1FF000)
        self.vm.emu_start(0x224B9, 0x1FF000, count=10000)
        assert self.r(UC_ARM_REG_PC) == 0x23A70

    def submit(self, cmd, pcm=b""):
        if len(pcm) > 65536:
            raise ValueError("fixture limit")
        if pcm:
            self.client.vm.mem_write(PCM, pcm)
        return self.client.call("submit34", *BASES, self.capacity, cmd, PCM, len(pcm))

    def receive(self, cmd, n):
        rc = self.client.call("receive34", DATA, STATUS, self.capacity, cmd, n, REPORT)
        return rc, (
            None if rc else struct.unpack("<iiQQQ", self.client.vm.mem_read(REPORT, 32))
        )


if __name__ == "__main__":
    a = Android34()
    assert a.open() == 0
    prepare(a, 64, 16)
    w = Writer(a)
    for cmd, n in [(0, 48), (0, 40), (1, 0), (2, 0)]:
        print("submit", w.submit(cmd, bytes(range(n))))
        try:
            w.step()
        finally:
            print("pc", hex(w.r(UC_ARM_REG_PC)))
        print(w.receive(cmd, n))
