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
        "/system/framework/services.jar":
            "d41080524ff81b8693a453f4d5cfe8a119be433f3e375a0780683acc71f20d6e",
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


SOURCE = {
    "AudioService.java": "cc15613584efc9a623575997b573574dcbf9dd1112f0b42aa9c93c9e47971e5e",
    "PhoneWindowManager.java": "8b802bccd305422b916a901d0e455ada3a0116819acf5adb37ecc75fec28e263",
}


def overlay(source, output):
    """Stage only the Android 14 r29 source changes. Never rewrite the prebuilt JAR."""
    inputs = {}
    for name, pin in SOURCE.items():
        data = (source / name).read_bytes()
        check(digest(data) == pin, name)
        inputs[name] = data.decode()
    audio = inputs["AudioService.java"]
    policy = inputs["PhoneWindowManager.java"]

    def after(text, marker, addition):
        check(text.count(marker) == 1, marker)
        return text.replace(marker, marker + "\n" + addition)

    audio = after(audio, "    public void onSystemReady() {\n        mSystemReady = true;", """
        R9AudioBridge.start(mAudioHandler, () ->
                getDeviceSetForStreamDirect(AudioSystem.STREAM_MUSIC).equals(
                        java.util.Collections.singleton(AudioSystem.DEVICE_OUT_SPEAKER)));""")
    audio = after(audio, "                case AudioSystem.AUDIO_STATUS_SERVER_DIED:",
                  "                    R9AudioBridge.serverDied();")
    policy = after(policy,
                   "        final boolean isInjected = (policyFlags & WindowManagerPolicy.FLAG_INJECTED) != 0;",
                   """        if (com.android.server.audio.R9AudioBridge.consume(event, isInjected)) {
            return 0;
        }""")
    output.mkdir(mode=0o700)
    root = output / "services/core/java/com/android/server"
    (root / "audio").mkdir(parents=True)
    (root / "policy").mkdir()
    (root / "audio/AudioService.java").write_text(audio)
    (root / "policy/PhoneWindowManager.java").write_text(policy)
    src = HERE / "framework-guest/volume"
    for name in ("R9AudioBridge.java", "R9Primary.java", "R9VolumeSession.java"):
        (root / "audio" / name).write_bytes((src / name).read_bytes())
    native = output / "services/r9volume"
    native.mkdir()
    (native / "volume.h").write_bytes((HERE / "audio-guest/volume.h").read_bytes())
    (native / "volume-jni.c").write_bytes((src / "volume-jni.c").read_bytes())
    (native / "Android.bp").write_text("""cc_library_shared {
    name: "libr9volume",
    srcs: ["volume-jni.c"],
    header_libs: ["jni_headers"],
    cflags: ["-Wall", "-Wextra", "-Werror"],
}
""")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path)
    parser.add_argument("--overlay", nargs=2, type=Path, metavar=("SOURCE", "NEW_OUTPUT"))
    args = parser.parse_args()
    trial = args.trial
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
    if args.overlay:
        overlay(*args.overlay)


if __name__ == "__main__":
    main()
