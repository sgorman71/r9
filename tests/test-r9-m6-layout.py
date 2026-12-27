"""Offline layout rejection cases. Optional local collector evidence."""
import hashlib
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
import unittest.mock

M = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-m6-layout.py"))
log = Path(sys.argv.pop()) if len(sys.argv) == 2 and not sys.argv[1].startswith("-") else None


class Layout(unittest.TestCase):
    sizes = dict.fromkeys(M["PARTS"], 4096)
    occupied = [(2048, 2056, "system_a"), (11000, 14000, "system_b")]

    def test_alignment_and_boundary(self):
        rows = self.occupied + [(10248, 13000, "system_b")]
        result = M["project"](rows, 16384, self.sizes)
        self.assertEqual(result["decision"], "NO-GO")
        self.assertEqual(result["tail_before_b_bytes"], 0)
        self.assertEqual(result["proposed"]["system_a"], [4096, 4104])
        self.assertTrue(all(k.endswith("_a") for k in result["proposed"]))

    def test_reject_conflicts(self):
        for extra, limit, sizes in [
                ([(10247, 13000, "system_b")], 16384, self.sizes),
                ([(6145, 6150, "reserved")], 16384, self.sizes),
                ([], 16383, self.sizes), ([], 16384, dict(self.sizes, vendor=512)),
                ([], 16384, dict(self.sizes, system_ext=0)),
                ([], 32768, dict(self.sizes, vendor_b=4096))]:
            with self.subTest(extra=extra, limit=limit, sizes=sizes), self.assertRaises(ValueError):
                M["project"](self.occupied + extra, limit, sizes)

    def test_mixed_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "candidate.json").write_bytes(b"one")
            (root / "verification.json").write_bytes(b"other")
            with unittest.mock.patch.dict(M["REVIEWED"], {
                    hashlib.sha256(b"one").hexdigest(): hashlib.sha256(b"first").hexdigest(),
                    hashlib.sha256(b"two").hexdigest(): hashlib.sha256(b"other").hexdigest()}):
                with self.assertRaisesRegex(ValueError, "changed verification.json"):
                    M["reviewed_pair"](root)
                (root / "candidate.json").write_bytes(b"two")
                self.assertEqual(M["reviewed_pair"](root), hashlib.sha256(b"two").hexdigest())

    def test_same_length_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "image"
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed image"):
                M["verify"](path, hashlib.sha256(b"initial").hexdigest(), 7)

    @unittest.skipUnless(log, "supply saved m6-audit.log")
    def test_saved_metadata(self):
        text = log.read_text()
        rows, limit = M["audit"](text)
        self.assertEqual((len(rows), limit), (13, 5314772992))
        for old, new in [("12583936", "12583935"), ("slot_suffix=_b", "slot_suffix=_a"),
                         ("UPDATE_STATUS_IDLE", "UPDATE_STATUS_DOWNLOADING"),
                         (">>> lpdump --slot=1", "missing")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                M["audit"](text.replace(old, new, 1))


if __name__ == "__main__":
    unittest.main()
