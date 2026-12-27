"""External readelf discovery works with a private toolchain PATH on macOS/Linux."""
from pathlib import Path
import os
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / "scripts/r9-inventory.py"))


class Tools(unittest.TestCase):
    def test_private_readelf_and_stable_locale(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reader = root / "readelf"
            reader.write_text('#!/bin/sh\n[ "$LC_ALL" = C ] || exit 7\n'
                              'printf " (NEEDED) Shared library: [libc.so]\\n"\n')
            reader.chmod(0o700)
            data = bytearray(64)
            data[:5] = b"\x7fELF\x02"
            data[18:20] = (183).to_bytes(2, "little")
            with patch.dict(os.environ, PATH=str(root), LC_ALL="invalid-locale"):
                self.assertEqual(M["elf"](data, root / "input"), ("arm64", ["libc.so"]))
            self.assertEqual((root / "input").read_bytes(), data)


if __name__ == "__main__":
    unittest.main()
