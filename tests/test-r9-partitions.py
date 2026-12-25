"""Read-only acceptance tests against the local M3 image pair and guest log."""
import hashlib
import json
import mmap
from pathlib import Path
import runpy
import sys
import unittest

P = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-partitions.py"))
stage, parts, guest = map(Path, sys.argv[1:])
owners = json.loads((stage / "owners.json").read_text())
review = json.loads((parts / "review.json").read_text())
log = (guest / "log").read_text().splitlines()


class Acceptance(unittest.TestCase):
    def test_filesystems(self):
        P["check"](stage)
        seen = set()
        for part, size in P["SIZES"].items():
            img = parts / (part + ".img")
            self.assertEqual(img.stat().st_size, size << 20)
            with img.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                fs = P["M"]["Ext4"](mm)
                for name, data, label, link in fs.walk():
                    path = "/" + part + name
                    self.assertNotIn(path, seen)
                    seen.add(path)
                    if path in owners:
                        record = owners[path]
                        self.assertEqual(hashlib.sha256(data).hexdigest(), record["sha256"])
                        self.assertEqual(label, record["selinux"])
                        self.assertEqual(link, record["kind"] == "link")
                    else:
                        self.assertEqual(data, (stage / "overlay" / path[1:]).read_bytes())
                        self.assertEqual(label, "u:object_r:system_file:s0")
        self.assertEqual(seen - owners.keys(), {
            f"/{p}/etc/selinux/{suffix}" for p in P["SIZES"]
            for suffix in ("mapping/31.0.cil", p + "_sepolicy.cil")})
        self.assertTrue(seen.isdisjoint(review))
        self.assertEqual(len(seen), 3392)

    def test_review(self):
        self.assertEqual(set(review), set(json.loads((stage / "excluded-stock.json").read_text())))
        self.assertEqual(len(review), 974)
        self.assertTrue(all(row["disposition"] for row in review.values()))
        consumers = [r for r in review.values() if r["consumers"]]
        self.assertEqual(len(consumers), 215)
        self.assertTrue(all(r["alternatives"] for r in consumers))
        self.assertEqual(sum(r["service"] != "unknown" for r in review.values()), 4)

    def test_guest(self):
        self.assertIn("Mounted both images and verified VNDK 31", log)
        self.assertIn("R9 SERVICE GUEST PASS", log)
        self.assertIn("PASS output_logs", log)
        for call, count in [("1 5f434d44", 6), ("2 5f434d44", 12), ("3 5f444d50", 1), ("4 5f444d50", 1)]:
            self.assertEqual(log.count("request " + call), count)
        actual = [s for s in log if s.startswith(("activity ", "package "))]
        expected = ["activity broadcast -a fiio.factory.restart." + radio for radio in ("wifi", "bt")]
        for name in ("com.alex.debugtool_player", "com.example.fiiotestappliction", "com.kk.xx.analyzer",
                     "com.nextdoordeveloper.miperf.miperf", "hcfactory.test", "com.opda.checkoutdevice"):
            expected.extend(["package " + action + " --user 0 " + name for action in ("uninstall -k", "clear")])
        cd = "activity broadcast -a com.fiio.cd."
        expected.extend([cd + "change_state --es DEV_NAME /dev/sg1 --es STATE " + state
                         for state in ("Initializing", "insert")])
        expected.extend([cd + action + " --es DEV_NAME /dev/sg1" for action in ("insert", "eject")])
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
