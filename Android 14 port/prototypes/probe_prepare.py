"""Observe native prepareForWriting decisions up to event creation or sendError."""

import struct
import unicorn as uc
from unicorn.arm_const import *
from writer34 import Implementation


def probe(unit, size, existing=False):
    native = Implementation()
    v = native.vm
    calls = []
    constructors = {0x23E20: "command", 0x23AE0: "data", 0x23E30: "status"}

    def hook(vm, pc, length, user):
        a, b, c = [native.r(UC_ARM_REG_R0 + i) for i in range(3)]
        if pc == 0x23420:
            a = 0x130000 + len(calls) * 4096
        elif pc == 0x23AA0:
            a = 0x150000
        elif pc in constructors:
            calls.append((constructors[pc], b, c))
            # Stand in for valid allocated descriptors, ring and pointers.
            vm.mem_write(a, struct.pack("<6I", *[a + 256 + i * 8 for i in range(6)]))
        elif pc != 0x233B0:
            raise RuntimeError(hex(pc))
        native.w(UC_ARM_REG_R0, a)
        native.w(UC_ARM_REG_PC, native.r(UC_ARM_REG_LR))

    v.hook_add(uc.UC_HOOK_CODE, hook, begin=0x23300, end=0x24000)
    v.hook_add(
        uc.UC_HOOK_CODE, lambda vm, *_: vm.emu_stop(), begin=0x1FB20, end=0x1FB20
    )
    for i, val in enumerate([0x100000, 0x101000, unit, size]):
        native.w(UC_ARM_REG_R0 + i, val)
    v.mem_write(0x101028, struct.pack("<I", int(existing)))
    native.w(UC_ARM_REG_SP, 0x1F0000)
    v.emu_start(0x1F615, 0x1F84C, count=3000)
    pc = native.r(UC_ARM_REG_PC)
    if pc == 0x1FB20:
        return native.r(UC_ARM_REG_R1), calls
    assert pc == 0x1F84C and native.r(UC_ARM_REG_R0) == 0x131120
    return None, calls


if __name__ == "__main__":
    for args, expected in [
        ((1, 4096), None),
        ((8, 512), None),
        ((0, 8), 2),
        ((8, 0), 2),
        ((1, 4096, True), 3),
    ]:
        result, calls = probe(*args)
        print(args, result, calls)
        assert expected == result
        if result is None:
            assert calls == [("command", 1, 0), ("data", 4096, 1), ("status", 1, 0)]
