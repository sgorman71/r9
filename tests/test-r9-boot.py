"""Read-only boot candidate checks, optionally against separately supplied images."""
from pathlib import Path
import runpy
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
B = runpy.run_path(str(ROOT / "scripts/r9-boot.py"))
inputs = sys.argv[1:]
sys.argv[1:] = []


class Boot(unittest.TestCase):
    def test_reject_ambiguous_enforcement(self):
        for line in (b"", b"androidboot.selinux=enforcing", b"enforcing=0",
                     b"androidboot.selinux=permissive enforcing=1",
                     b"androidboot.selinux=permissive androidboot.selinux=permissive"):
            with self.subTest(line=line), self.assertRaises(ValueError):
                B["enforcing_line"](line)
        self.assertEqual(B["enforcing_line"](b"console=x androidboot.selinux=permissive foo=bar"),
                         b"console=x androidboot.selinux=enforcing foo=bar")

    def test_reject_unknown_images(self):
        with self.assertRaises(ValueError):
            B["build"](b"unknown", b"unknown")

    @unittest.skipUnless(len(inputs) == 2, "supply the pinned stock and RGB boot images")
    def test_real_boot(self):
        stock, rgb = (Path(p).read_bytes() for p in inputs)
        image, report = B["build"](stock, rgb)
        self.assertEqual((image, report), B["build"](stock, rgb))
        self.assertEqual(len(image), 67108864)
        self.assertIn(b"androidboot.selinux=enforcing", B["command_line"](image))
        self.assertNotIn(b"permissive", B["command_line"](image))
        self.assertEqual(B["RGB"]["unpack"](image), B["RGB"]["unpack"](rgb))
        # Ramdisk, DTB, boot sections, image padding and footer remain byte-identical.
        normalized = bytearray(image)
        for start, end in report["changed_regions"]:
            normalized[start:end] = rgb[start:end]
        self.assertEqual(bytes(normalized), rgb)
        self.assertFalse(report["signed"] or report["flashable"] or report["runtime_enforcement_verified"])
        damaged = bytearray(rgb)
        damaged[-1] ^= 1
        with self.assertRaises(ValueError):
            B["build"](stock, damaged)


if __name__ == "__main__":
    unittest.main()
