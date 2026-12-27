"""Synthetic checks for the offline audio binding and pin guards."""
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

api = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-m6-audio.py"))
adapter, rc, client, link = (api[k] for k in ("ADAPTER", "RC", "CLIENT", "LINK"))


class AudioTest(unittest.TestCase):
    def setUp(self):
        self.files = {adapter: bytes(20330) + api["OLD"], rc: api["PRELOAD"],
                      client: b"translated", link: b"translated"}

    def changes(self):
        pins = {k: api["hashlib"].sha256(v).hexdigest() for k, v in self.files.items()}
        with patch.dict(api["PINS"], pins):
            return api["replacements"](self.files)

    def test_scoped_binding(self):
        changes = self.changes()
        self.assertEqual(set(changes), {adapter, rc})
        for old, new in changes.values():
            self.assertEqual(len(old), len(new))
        self.assertEqual(changes[adapter][1].rstrip(bytes(1)), link.encode())
        self.assertFalse(changes[rc][1].strip())

    def test_wrong_image(self):
        with self.assertRaises(ValueError):
            api["replacements"](self.files)

    def test_duplicate_dependency(self):
        self.files[adapter] *= 2
        with self.assertRaises(ValueError):
            self.changes()

    def test_missing_preload(self):
        self.files[rc] = b""
        with self.assertRaises(ValueError):
            self.changes()


if __name__ == "__main__":
    unittest.main()
