"""Create an isolated R9 adapter copy. Never edit the Soong output."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

UPSTREAM = b"android.hardware.audio@6.0.so"
LOCAL = b"/system/lib64/hw/r9.so"


def redirect(data):
    if data[:6] != b"\x7fELF\x02\x01" or data[16:20] != b"\x03\x00\xb7\x00":
        raise ValueError("expected AArch64 shared library")
    old = b"\0" + UPSTREAM + b"\0"
    if data.count(UPSTREAM) != 1 or old not in data or LOCAL in data:
        raise ValueError("expected one unmodified audio client name")
    return data.replace(old, (b"\0" + LOCAL).ljust(len(old), b"\0"))


def inspect(path):
    # Include dynamic symbols and version records to catch suffix references
    # shared with the replaced DT_NEEDED name in the dynamic string table.
    result = subprocess.run(["readelf", "-W", "-d", "--dyn-syms", "-V", path],
                            env=dict(os.environ, LC_ALL="C"), capture_output=True, check=True)
    if result.stderr:
        raise ValueError(result.stderr)
    return result.stdout


def link(adapter, dest):
    before = inspect(adapter)
    if (before.count(b"Shared library: [" + UPSTREAM + b"]") != 1
            or b"Library soname: [libaudiohal@6.0.so]" not in before):
        raise ValueError("adapter SONAME or DT_NEEDED mismatch")
    raw = adapter.read_bytes()
    new = redirect(raw)
    with dest.open("xb") as out:
        out.write(new)
    if inspect(dest) != before.replace(UPSTREAM, LOCAL):
        raise ValueError("unexpected dynamic metadata changes, reject output")
    for name, data in ((adapter, raw), (dest, new)):
        print(hashlib.sha256(data).hexdigest(), name)


if __name__ == "__main__":
    link(Path(sys.argv[1]), Path(sys.argv[2]))
