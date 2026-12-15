"""Offline Android 12 lighting tests. Run this file with stock and candidate image paths."""
from pathlib import Path
import unittest

from simulator import DriverChecks, Layout, load_builder, run

ROOT = Path(__file__).resolve().parents[1]


class Tests(DriverChecks, unittest.TestCase):
    builder = load_builder(ROOT / "kernel" / "android-12" / "build.py")
    stock_path = ROOT / "inbox" / "a12-stock-boot.img"
    image_path = ROOT / "inbox" / "a12-rgb-test.img"
    layout = Layout(
        entry=0xdab934, block=0xdaba28, blue=0xdabaa8, end=0xdabab8,
        send=0xdabb0c, wait=0x1094c1c, error=0xdabaec, table=0x1a4d7b0,
        command_reg=1,
        reference="980b74e08bbb486b889b4d83f027fd591f9485b6cdec71130975ebb06ffa176d",
    )

    def test_metadata_corruption(self):
        for position, reason in [(576, "header hash"), (-64, "AVB footer"),
                                 (17178624 + 388, "descriptor"),
                                 (17178624 + 424, "boot digest")]:
            with self.subTest(position=position):
                damaged = bytearray(self.image)
                damaged[position] ^= 1
                with self.assertRaisesRegex(ValueError, reason):
                    self.builder.unpack(damaged)


if __name__ == "__main__":
    run(Tests)
