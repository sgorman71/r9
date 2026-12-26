"""Recover a complete guest launcher RGB preview. Never invent missing rows."""
from pathlib import Path
import re
import struct
import sys
import zlib

WIDTH, HEIGHT = 320, 180
ROW = re.compile(rb"I/R9Frame\s*\(\s*(\d+)\): frame=(\d+) row=(\d+) ([0-9a-f]{1920})\b")


def frames(lines):
    # The guest sends each preview twice. Combine identical samples from the
    # same process and frame only. Reject conflicts, even across the two passes.
    pending = {}
    conflicts = set()
    for line in lines:
        match = ROW.search(line)
        if not match:
            continue
        pid, number, row = map(int, match.groups()[:3])
        if row >= HEIGHT:
            continue
        key = pid, number
        pixels = bytes.fromhex(match[4].decode())
        if pending.setdefault(key, {}).setdefault(row, pixels) != pixels:
            conflicts.add(key)
    for key, rows in pending.items():
        if key not in conflicts and len(rows) == HEIGHT:
            yield key, [rows[i] for i in range(HEIGHT)]


def png(rows):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    if len(rows) != HEIGHT or any(len(row) != WIDTH * 3 for row in rows):
        raise ValueError("Incomplete guest frame")
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"".join(b"\0" + row for row in rows))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: canvas-frame.py GUEST_LOG PRIVATE_OUTPUT_DIRECTORY")
    dest = Path(sys.argv[2])
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    count = 0
    with Path(sys.argv[1]).open("rb") as log:
        for (pid, number), rows in frames(log):
            path = dest / f"launcher-{pid}-{number}.png"
            with path.open("xb") as output:
                output.write(png(rows))
            print(path)
            count += 1
    if not count:
        raise SystemExit("No complete launcher frame")
