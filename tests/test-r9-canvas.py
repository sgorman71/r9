"""Check the private serial preview reader independently of QEMU."""
from pathlib import Path
import runpy
import unittest
import zlib

reader = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/framework-guest/canvas-frame.py"))


def lines(pid, number):
    return [f"I/R9Frame ( {pid}): frame={number} row={y} ".encode() + b"123456" * 320 + b"\n"
            for y in range(180)]


class PreviewTests(unittest.TestCase):
    def test_interleaved(self):
        stream = [row for pair in zip(lines(1, 4), lines(2, 4)) for row in pair]
        decoded = list(reader["frames"](stream))
        self.assertEqual([key for key, _ in decoded], [(1, 4), (2, 4)])
        data = reader["png"](decoded[0][1])
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(zlib.decompress(data[41:]), (b"\0" + bytes.fromhex("123456") * 320) * 180)

    def test_repeated_rows(self):
        rows = lines(1, 5)
        self.assertEqual(len(list(reader["frames"](rows[:70] + rows[71:] + rows[1:]))), 1)
        self.assertEqual(len(list(reader["frames"](rows + rows))), 1)
        self.assertFalse(list(reader["frames"](rows + [rows[70].replace(b"123456", b"654321")])))

    def test_reject_partial(self):
        rows = lines(1, 5)
        for stream in (rows[1:], rows[:-1], rows[:70] + rows[71:],
                       rows[:70] + lines(1, 6)[70:], rows[:70] + lines(2, 5)[70:],
                       rows[:70] + [rows[70][:-8]] + rows[71:]):
            self.assertFalse(list(reader["frames"](stream)))


if __name__ == "__main__":
    unittest.main()
