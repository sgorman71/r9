"""Offline Android 10 lighting tests. Run this file with stock and candidate image paths."""
from pathlib import Path
import unittest

from simulator import DriverChecks, Layout, load_builder, run

ROOT = Path(__file__).resolve().parents[1]


class Tests(DriverChecks, unittest.TestCase):
    builder = load_builder(ROOT / "kernel" / "android-10" / "build.py")
    stock_path = ROOT / "inbox" / "stock-boot.img"
    image_path = ROOT / "inbox" / "rgb-test.img"
    layout = Layout(
        entry=0xd7a964, block=0xd7aa64, blue=0xd7aae4, end=0xd7ab0c,
        send=0xd7ab54, wait=0x1056074, error=0xd7ab10, table=0x16b9228,
        command_reg=20,
        reference="29130624f8d666de8632bc0a8bae2d4a97814dd1f24c9f9372f71e88f56c7a7f",
    )


if __name__ == "__main__":
    run(Tests)
