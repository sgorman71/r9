"""Generate native expectations from R9-04 typed fixtures, without firmware."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from open_stream import Address, Config, Open
from dataclasses import replace

full = Config(
    96000,
    3,
    5,
    44100,
    0x80000003,
    0x81000001,
    -1,
    320000,
    12345678901,
    True,
    False,
    24,
    8192,
    1,
    2,
    17,
    -7,
    4294967312,
)
fix = Open(-23, Address.alsa(0x4000, 3, 5), full, 9, ((1, 2, 0.5), (4, 1, 0.75)))
strings = replace(fix, device=Address(0x1000000, b"12345678", "β-test", "remote/1"))
for m in [
    Open(),
    fix,
    strings,
    Open(device=Address(bus="bus")),
    Open(device=Address(submix="0"), tracks=((1, 2, 1.0),)),
]:
    b = dict(m.operations())

    def arr(k):
        return "{" + ",".join(map(str, b[k])) + "}"

    print(
        "{"
        + ",".join(
            map(
                str,
                [
                    m.handle,
                    m.flags,
                    arr("device"),
                    arr("bus"),
                    arr("submix"),
                    arr("config"),
                    len(m.tracks),
                    arr("tracks"),
                ],
            )
        )
        + "},"
    )
