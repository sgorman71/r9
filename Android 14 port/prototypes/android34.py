"""Run the independent API 34 ARM client with a local typed Parcel bridge."""

import os, struct
from elftools.elf.elffile import ELFFile
import unicorn as uc
from unicorn.arm64_const import *
from fiio_stub import Stub

EMIT, STOP, REQ, BUS, SUB, TRACK, OUT = (
    0x100000,
    0x100100,
    0x110000,
    0x120000,
    0x121000,
    0x130000,
    0x140000,
)


class Android34:
    def __init__(self):
        self.vm = v = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM)
        v.mem_map(0, 0x300000)
        with open(os.getenv("R9_CLIENT", "/tmp/r9-api34.so"), "rb") as f:
            elf = ELFFile(f)
            assert elf["e_machine"] == "EM_AARCH64" and not elf.get_section_by_name(
                ".rela.dyn"
            )
            self.exports = {
                s.name: s["st_value"]
                for s in elf.get_section_by_name(".dynsym").iter_symbols()
            }
            for seg in elf.iter_segments():
                if seg["p_type"] == "PT_LOAD":
                    v.mem_write(seg["p_vaddr"], seg.data())
        v.hook_add(uc.UC_HOOK_CODE, self.emit, begin=EMIT, end=EMIT)
        self.stream = 0
        self.tx = None

    def call(self, name, *args):
        v = self.vm
        v.reg_write(UC_ARM64_REG_SP, 0x2F0000)
        v.reg_write(UC_ARM64_REG_LR, STOP)
        for i, n in enumerate(args):
            v.reg_write(UC_ARM64_REG_X0 + i, n & 0xFFFFFFFFFFFFFFFF)
        v.emu_start(self.exports[name], STOP, count=2000000)
        assert v.reg_read(UC_ARM64_REG_PC) == STOP
        return struct.unpack("<i", struct.pack("<I", v.reg_read(UC_ARM64_REG_W0)))[0]

    def emit(self, v, pc, size, _):
        op, addr, n, parent, offset = [
            v.reg_read(UC_ARM64_REG_X0 + i) for i in range(5)
        ]
        if op == 6:
            self.tx = n
        else:
            if op == 1:
                self.ops = []
                self.tx = None
            name = self.order[len(self.ops)]
            raw = v.mem_read(addr, n) if n else bytearray()
            if op == 1:
                assert raw[-1] == 0
                value = raw[:-1].decode()
            else:
                if op == 4:
                    assert (parent, offset) == (1, 16 if name == "bus" else 32)
                if op == 5:
                    assert (parent, offset) == (3, 0)
                if op == 3:
                    for k in {"device": [16, 32], "config": [], "metadata": [0]}[name]:
                        struct.pack_into("<Q", raw, k, 0)
                value = bytes(raw)
            self.ops.append((name, value))
        v.reg_write(UC_ARM64_REG_X0, 0)
        v.reg_write(UC_ARM64_REG_PC, v.reg_read(UC_ARM64_REG_LR))

    def open(
        self,
        rate=44100,
        bus="",
        submix="",
        tracks=(),
        flags=0,
        *,
        handle=1,
        device=2,
        address=bytes(8),
        config=None,
        **kwargs
    ):
        v = self.vm
        if getattr(self, "queues", None):
            raise ValueError("use a new client for another prepared stream")
        self.stream = 0
        self.order = (
            "token handle device bus submix config flags metadata tracks".split()
        )
        v.mem_write(REQ, bytes(160))
        v.mem_write(REQ, struct.pack("<iiI8s", handle, flags, device, address))
        for pos, ptr, text in [(24, BUS, bus), (40, SUB, submix)]:
            data = text.encode()
            if len(data) > 4095 or b"\0" in data:
                raise ValueError("address")
            v.mem_write(ptr, data + b"\0")
            v.mem_write(REQ + pos, struct.pack("<QI", ptr, len(data)))
        if config is not None and len(config) != 88:
            raise ValueError("config")
        v.mem_write(
            REQ + 56, config if config is not None else struct.pack("<III", rate, 3, 5)
        )
        if len(tracks) > 4096:
            raise ValueError("track count")
        for i, t in enumerate(tracks):
            v.mem_write(TRACK + 12 * i, struct.pack("<iIf", *t))
        v.mem_write(REQ + 144, struct.pack("<QI", TRACK if tracks else 0, len(tracks)))
        rc = self.call("open34", EMIT, REQ)
        if rc:
            return rc
        assert self.tx == 17
        self.device = s = Stub(operations=self.ops, **kwargs)
        rc = s.run(self.tx)
        if s.trap:
            raise RuntimeError(s.trap)
        if rc:
            return rc
        if [k for k, x in s.reply] != ["status", "result", "binder", "suggested"]:
            return -22
        status, result, stream, config = [x for k, x in s.reply]
        v.mem_write(OUT, config)
        rc = self.call(
            "accept34",
            status,
            s.completions,
            result,
            stream,
            OUT,
            len(config),
            OUT + 256,
        )
        if rc == 0:
            self.stream = stream
        return rc


if __name__ == "__main__":
    a = Android34()
    for rate in (44100, 96000):
        assert (
            a.open(rate, bus="r9", submix="0", tracks=[(1, 2, 0.75), (1, 2, 1.0)]) == 0
        )
        assert a.device.calls[0][2] == (b"r9", b"0")
        assert a.device.calls[0][3] == struct.pack("<III", rate, 3, 5) + bytes(76)
        assert a.device.calls[0][5] == struct.pack("<iIfiIf", 1, 2, 0.75, 1, 2, 1.0)
        assert a.vm.mem_read(OUT + 256, 88) == a.device.calls[0][3]
        print(rate, a.tx, a.device.events)
    assert a.open(stream=False, result=2) == 2 and not a.stream
    assert a.open(stream=False) == -22 and not a.stream
    assert a.open(fault="binder") == -22 and not a.stream
    print("PASS: API 34 open, HAL rejection, null success and Binder write failure")


def prepare(client, cached, first, **fault):
    from prepare34 import Prepare

    if not client.stream:
        raise ValueError("open first")
    if first and (
        min(cached, first) < 0 or max(cached, first) > 65536 or max(cached, first) % 8
    ):
        raise ValueError("fixture capacity")
    if getattr(client, "queues", None):
        raise ValueError("already prepared")
    client.order = ["token", "unit", "size"]
    client.tx = None
    rc = client.call("prepare34", EMIT, cached, first)
    if rc:
        raise RuntimeError("prepare request", rc)
    if not first:
        assert client.tx is None
        return None
    service = Prepare(client.ops, **fault)
    client.prepared = service
    status = service.run(client.tx)
    if status or service.completions != 1:
        raise RuntimeError("prepare transport", status)
    client.queues = decode(service.reply, max(cached, first))
    return client.queues


def decode(reply, capacity):
    if [k for k, v in reply] != ["status", "result"] + [
        "root",
        "grants",
        "native",
    ] * 3 + ["thread"]:
        raise ValueError("prepare reply order")
    if reply[0][1] or reply[1][1]:
        raise RuntimeError("HAL rejected", reply[1][1])
    pid, tid = struct.unpack("<qq", reply[-1][1])
    if min(pid, tid) <= 0:
        raise ValueError("thread")
    handles = set()
    queues = []
    for i, (quantum, n) in enumerate([(4, 4), (1, capacity), (32, 32)]):
        root, grants, handle = [v for k, v in reply[2 + i * 3 : 5 + i * 3]]
        _, count, _, _, q, flavor = struct.unpack("<QIIQII", root)
        regions = list(struct.iter_unpack("<III4xQ", grants))
        expected = [(0, 0, 0, 8), (0, 0, 8, 8), (0, 0, 16, n)]
        if i == 1:
            expected.append((0, 0, (16 + n + 7) & ~7, 4))
        if (q, flavor, count) != (quantum, 1, len(expected)) or regions != expected:
            raise ValueError("unsupported grantor layout")
        version, fds, ints, fd = struct.unpack("<iiii", handle)
        if (version, fds, ints) != (12, 1, 0) or fd < 0 or fd in handles:
            raise ValueError("native handle")
        handles.add(fd)
        queues.append((root, grants, fd, regions))
    return queues
