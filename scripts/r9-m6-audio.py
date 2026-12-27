"""Apply the tested guest audio binding to a candidate.2 raw ext4 work copy."""
import argparse
import hashlib
import mmap
from pathlib import Path
import runpy

PART = runpy.run_path(str(Path(__file__).with_name("r9-partitions.py")))
ADAPTER = "/system/lib64/libaudiohal@6.0.so"
RC = "/system/etc/init/audioserver.rc"
CLIENT = "/system/lib64/r9/android.hardware.audio@6.0.so"
LINK = "/system/lib64/hw/r9.so"
OLD = b"android.hardware.audio@6.0.so\0"
PRELOAD = f"    setenv LD_PRELOAD {CLIENT}\n".encode()
PINS = {
    ADAPTER: "c7be8a4becd1270098c327525220cb2be5e61aaa12d6f51340f2e9afb379250e",
    RC: "d1173140218b3dc87780345dc370ca772c7a57e5c89edff6b9ac1caae189be1d",
    CLIENT: "5c9908fd2590b901b62eba6f4855f58a61877c3b1f487508b499c5e5ec166e23",
    LINK: "5c9908fd2590b901b62eba6f4855f58a61877c3b1f487508b499c5e5ec166e23",
}


def replacements(files):
    for name, pin in PINS.items():
        if hashlib.sha256(files[name]).hexdigest() != pin:
            raise ValueError(name)
    if files[ADAPTER].count(OLD) != 1 or files[ADAPTER].index(OLD) != 20330:
        raise ValueError("unexpected dependency")
    if files[RC].count(PRELOAD) != 1:
        raise ValueError("unexpected preload")
    return {ADAPTER: (OLD, LINK.encode().ljust(len(OLD), b"\0")),
            RC: (PRELOAD, b"\n" * len(PRELOAD))}


def patch(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size != 1241513984:
        raise ValueError("expected a raw candidate.2 filesystem work copy")
    with path.open("r+b") as stream, mmap.mmap(stream.fileno(), 0) as image:
        fs = PART["M"]["Ext4"](image)
        nodes = {name: inode for name, _, inode in PART["entries"](fs) if name in PINS}
        files = {name: fs.content(node) for name, node in nodes.items()}
        edits = []
        for name, (old, new) in replacements(files).items():
            offset = files[name].index(old)
            block, within = divmod(offset, 4096)
            physical, = (p + block - b for b, count, p in fs.extents(nodes[name][40:100])
                         if b <= block < b + count)
            pos = physical * 4096 + within
            if within + len(old) > 4096 or image[pos:pos+len(old)] != old:
                raise ValueError(name)
            edits.append((pos, new))
        for pos, data in edits:
            image[pos:pos+len(data)] = data
        image.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy", type=Path)
    patch(parser.parse_args().copy)
