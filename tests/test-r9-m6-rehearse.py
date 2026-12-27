"""Fault injection on tiny host files. No firmware or device needed."""
import hashlib
import io
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

M = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-m6-rehearse.py"))
G = M["simulate"].__globals__


class Rehearsal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.candidate, self.stock, self.work = (self.root / n for n in ("candidate", "stock", "work"))
        self.table = {}
        self.work.mkdir()
        for slot, folder, start in (("a", self.candidate, 2), ("b", self.stock, 5)):
            folder.mkdir()
            data = slot.encode() * 512
            (folder / "system.img").write_bytes(data)
            self.table["system_" + slot] = dict(start=start, end=start + 1, bytes=len(data),
                                                sha256=hashlib.sha256(data).hexdigest())
        parts = patch.dict(M["L"], PARTS=("system",))
        parts.start()
        self.addCleanup(parts.stop)
        size = patch.dict(G, SUPER=8 * 512)
        size.start()
        self.addCleanup(size.stop)

    def simulate(self):
        M["simulate"](self.work, self.table, self.candidate, self.stock)

    def test_readback(self):
        self.simulate()
        self.assertEqual((self.work / "system.img").read_bytes(), b"a" * 512)

    def test_missing_or_renamed_target(self):
        self.table["vendor_b"] = self.table.pop("system_a")
        with self.assertRaisesRegex(ValueError, "incomplete slot a"):
            self.simulate()

    def test_missing_protected_entry(self):
        self.table.pop("system_b")
        with self.assertRaisesRegex(ValueError, "incomplete slot b"):
            self.simulate()

    def test_invalid_ranges(self):
        for lo, hi in ((-1, 0), (8, 9), (1, 3), (3, 3)):
            self.table["system_a"].update(start=lo, end=hi)
            with self.subTest(lo=lo), self.assertRaisesRegex(ValueError, "invalid span"):
                self.simulate()

    def test_protected_or_staged_corruption(self):
        for sector in (0, 1, 2, 3, 5, 7):
            def corrupt(disk, source, row):
                M["stage"](disk, source, row)
                if source.parent == self.candidate:
                    disk.seek(sector * 512)
                    disk.write(b"!")
            with self.subTest(sector=sector), patch.dict(G, stage=corrupt):
                with self.assertRaisesRegex(ValueError, "readback" if sector == 2 else "protected"):
                    self.simulate()
                (self.work / "system.img").unlink(missing_ok=True)

    def test_changed_input(self):
        for data in (b"a" * 511, b"x" * 512, b"a" * 513):
            (self.candidate / "system.img").write_bytes(data)
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                self.simulate()

    def test_partial_write(self):
        class Partial(io.BytesIO):
            def write(self, data):
                return super().write(data[:-1])
        with self.assertRaisesRegex(ValueError, "short write"):
            M["transfer"](io.BytesIO(b"abc"), 3, Partial())

    def test_interruption_cannot_reach_avb(self):
        with patch.dict(G, plan=lambda *args: {"simulated_linear_extents_end_exclusive": self.table}):
            with patch.dict(G, stage=Mock(side_effect=OSError("interrupted")),
                            replay=Mock()) as functions:
                with self.assertRaisesRegex(OSError, "interrupted"):
                    M["rehearse"](None, self.candidate, self.root, None)
                functions["replay"].assert_not_called()

    def test_unreviewed_receipt(self):
        (self.root / "review.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "changed review.json"):
            M["plan"](None, None, None, self.root)

    def test_ambiguous_update(self):
        text = """ro.build.version.release=12
ro.vndk.version=31
ro.boot.dynamic_partitions=true
ro.build.ab_update=true
ro.boot.vbmeta.device_state=unlocked
ro.boot.verifiedbootstate=orange
Updater UPDATE_STATUS_IDLE"""
        with patch.dict(M["L"], audit=lambda _: ([(1, 3, "system_a")] * 2, 4096)):
            self.assertEqual(M["baseline"](text), (1024, 4096))
            for bad in (text + " UPDATE_STATUS_DOWNLOADING", text.replace("31", "32")):
                with self.assertRaises(ValueError):
                    M["baseline"](bad)


if __name__ == "__main__":
    unittest.main()
