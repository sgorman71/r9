"""Check the exact offline R9 A inputs and run the native volume tests. No device I/O."""
import argparse
import hashlib
import json
import mmap
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PART = runpy.run_path(str(HERE / "r9-partitions.py"))
XMOS = runpy.run_path(str(HERE / "r9-m6-xmos.py"))
MANIFEST = "ec49a1746d43bf513fab90886b2bcdd5c581bfa20b19617efa21768f35881fac"
PRIMARY = "/lib/hw/audio.primary.sdm660.so"
LIBRARIES = {
    "vendor": {
        PRIMARY: "cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78",
        "/lib/android.hardware.audio@6.0.so":
            "f47cb04a799d6bd4d39e3535b59ed15b49417b1fe0477065dafdb1a7048bffa8",
        "/lib/hw/android.hardware.audio@6.0-impl.so":
            "ae93a74175603e31aa1e44452ec5943ac159f25605476e1ffe4cfee3d9156e73",
    },
    "system": {
        "/system/lib64/r9/android.hardware.audio@6.0.so":
            "5c9908fd2590b901b62eba6f4855f58a61877c3b1f487508b499c5e5ec166e23",
        "/system/lib64/libaudiohal@6.0.so":
            "05ca6d5244737de08960b214297ffae9ad765a281e74ed33ae1df64f4e059702",
    },
}


def check(condition, name):
    if not condition:
        raise ValueError(name)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_image(file, part, pin):
    with file.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as image:
        check(len(image) == pin["bytes"] and digest(image) == pin["sha256"], part)
        if part == "boot":
            kernel = XMOS["RGB"]["unpack"](image[:])
            check(digest(kernel) == XMOS["FIXED"], "unexpected kernel")
            for gain in range(5):
                table = struct.unpack_from("<121i", kernel, 0x15FDB3C + gain * 484)
                check(table[0] == 255 and table[-1] >= 0 and
                      all(a > b for a, b in zip(table, table[1:])), "DAC table")
            return
        fs = PART["M"]["Ext4"](image)
        pins = LIBRARIES[part]
        files = {name: fs.content(node) for name, _, node in PART["entries"](fs) if name in pins}
        check({name: digest(data) for name, data in files.items()} == pins, part + " audio ABI")
        if part == "vendor":
            hal = files[PRIMARY]
            for selector, label in ((2, b"DAC PO Gain"), (4, b"DAC Playback Volume")):
                offset, = struct.unpack_from("<I", hal, 0xAC498 + 4 * selector)
                check(hal.startswith(label + b"\0", offset), "mixer selector")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    trial = parser.parse_args().trial
    data = (trial / "verified-inputs.json").read_bytes()
    check(digest(data) == MANIFEST, "unexpected fourth-trial manifest")
    pins = json.loads(data)
    for part in ("boot", "vendor", "system"):
        check_image(trial / (part + ".img"), part, pins[part])
    print("Pinned boot, five gain tables, audio binding, vendor ABI and mixer labels OK", flush=True)
    with tempfile.TemporaryDirectory() as scratch:
        binary = Path(scratch) / "volume-test"
        subprocess.run(["clang", "-std=c11", "-pedantic", "-Wall", "-Wextra", "-Werror",
                        "-I", HERE / "audio-guest", HERE.parent / "tests/test-r9-m6-volume.c",
                        "-o", binary], check=True)
        subprocess.run([binary], check=True)


if __name__ == "__main__":
    main()
