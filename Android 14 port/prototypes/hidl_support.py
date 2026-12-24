"""Load pinned string helpers from the original, locally extracted system image."""

import hashlib
import io
from functools import lru_cache
from pathlib import Path
from dissect.extfs import ExtFS
from elftools.elf.elffile import ELFFile

BASE = 0x400000
PATHS = {
    32: (
        "/system/apex/com.android.vndk.current/lib/libhidlbase.so",
        "d8e599b4dc15997de746ca5f2c1fa7bf7ac6f624b15cf1f379f2934818f5adf2",
    ),
    64: (
        "/system/lib64/libhidlbase.so",
        "86c3100111a4baac7a21fc7fc36788d346e4fbde61328277971f6442f8e0267d",
    ),
}


@lru_cache
def segments(bits):
    path, digest = PATHS[bits]
    with (Path(__file__).resolve().parents[2] / "scratch/system.img").open(
        "rb"
    ) as image:
        buf = ExtFS(image).get(path).open().read()
    if hashlib.sha256(buf).hexdigest() != digest:
        raise ValueError("unexpected libhidlbase")
    return [
        (s["p_vaddr"], s.data())
        for s in ELFFile(io.BytesIO(buf)).iter_segments()
        if s["p_type"] == "PT_LOAD"
    ]


def load(vm, bits):
    vm.mem_map(BASE, 0x100000)
    for addr, data in segments(bits):
        vm.mem_write(BASE + addr, data)
