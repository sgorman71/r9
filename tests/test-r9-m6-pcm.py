"""Offline status, sample identity and binding checks. No playback."""
from pathlib import Path
import runpy
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
compare = runpy.run_path(str(ROOT / "scripts/r9-m6-pcm.py"))["compare"]
elf = runpy.run_path(str(ROOT / "scripts/r9-m6-audio-link.py"))


def write(path, data, rate, width):
    with wave.open(str(path), "wb") as out:
        out.setparams((2, width, rate, 0, "NONE", "not compressed"))
        out.writeframes(data)


class Pcm(unittest.TestCase):
    def test_pcm(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.wav", Path(tmp) / "b.wav"
            for rate in (44100, 48000, 88200, 96000, 176400, 192000):
                for width in (2, 3, 4):
                    data = bytes((i * 29 + 1) % 256 for i in range(width * 2 * 4100))
                    write(a, data, rate, width)
                    write(b, data, rate, width)
                    self.assertEqual(compare(a, b), (rate, width * 8, 4100))
                    changed = bytearray(data)
                    changed[-width] ^= 1
                    write(b, changed, rate, width)
                    with self.assertRaisesRegex(ValueError, "4099, channel 1"):
                        compare(a, b)
                    write(b, data, rate + 1, width)
                    with self.assertRaisesRegex(ValueError, "rate"):
                        compare(a, b)
                    write(b, data[width * 2:], rate, width)
                    with self.assertRaisesRegex(ValueError, "frame count"):
                        compare(a, b)

    def test_reject_ambiguous_link(self):
        header = b"\x7fELF\x02\x01".ljust(16, b"\0") + b"\x03\0\xb7\0"
        old = b"\0" + elf["UPSTREAM"] + b"\0"
        for bad in (header, header + old * 2, header + old + elf["LOCAL"], old):
            with self.assertRaises(ValueError):
                elf["redirect"](bad)


if __name__ == "__main__":
    unittest.main()
