"""Verify the M4 images against M1 inventory and M3 policy and ownership."""
import hashlib
import json
import mmap
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

M = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-image.py"))
P = M["P"]
images, stage, out, compiler, avb = (Path(p).resolve() for p in sys.argv[1:])
report = json.loads((out / "build.json").read_text())


class ImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P["check"](stage)
        cls.files, cls.meta, cls.content = {}, {}, {}
        cls.policy = json.loads((stage / "resolution.json").read_text())
        cls.labels, cls.edits = M["contexts"](stage)
        wanted = set(cls.edits) | {"/" + f for f in cls.policy["arguments"][10:]} | {M["RC"]}
        for part in M["SIZES"]:
            with (out / (part + ".img")).open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                fs = P["M"]["Ext4"](mm)
                for name, meta, inode in P["entries"](fs):
                    path = name if part == "system" else "/" + part + name
                    if path in cls.meta and path not in ("/product", "/system_ext", "/vendor"):
                        raise ValueError("Duplicate path " + path)
                    cls.meta[path] = meta
                    if meta[0] >> 12 == 4:
                        continue
                    data = fs.content(inode)
                    cls.files[path] = hashlib.sha256(data).hexdigest()
                    if path in wanted or path in ("/system/product", "/system/system_ext"):
                        cls.content[path] = data

    def test_group(self):
        sizes = report["partitions"]
        self.assertEqual(set(sizes), {"system", "vendor", "system_ext", "product"})
        total = sum(r["expanded_bytes"] for r in sizes.values())
        self.assertEqual(report["remaining_bytes"], 5314772992 - total)
        self.assertGreater(report["remaining_bytes"], 0)
        self.assertFalse(report["signed"] or report["flashable"])

    def test_replay_and_verity(self):
        M["verify"](avb, M["AVB"])
        for part, row in report["partitions"].items():
            self.assertEqual(row, json.loads((out / (part + ".first.json")).read_text()))
            img = M["verify"](out / (part + ".img"), row["sha256"])
            self.assertEqual(img.stat().st_size, row["expanded_bytes"])
            self.assertGreater(row["free_bytes"], 0)
            self.assertEqual(row["ext4_bytes"], M["SIZES"][part] << 20)
            info = M["verify"](out / (part + ".avb.txt"), row["avb_info_sha256"]).read_text()
            self.assertRegex(info, "Partition Name: +"+part+"\n")
            self.assertRegex(info, r"Algorithm: +NONE\n")
            subprocess.run([sys.executable, "-B", avb, "verify_image", "--image", img], check=True)

    def test_ownership(self):
        owners = json.loads((stage / "owners.json").read_text())
        self.assertEqual(len(owners), 3388)
        for path, row in owners.items():
            self.assertEqual(self.files[path], row["sha256"], path)
        self.assertTrue(self.files.keys().isdisjoint(json.loads((stage / "excluded-stock.json").read_text())))
        for mount in ("/product", "/system_ext"):
            self.assertEqual(self.content["/system" + mount], mount.encode())
            self.assertFalse(any(p.startswith("/system" + mount + "/") for p in self.meta))
        vndk = "/system_ext/apex/com.android.vndk.v31"
        self.assertIn(vndk + ".apex", self.files)
        for abi in ("lib", "lib64"):
            self.assertEqual(sum(p.startswith(vndk + "/" + abi + "/") and p.endswith(".so")
                                 for p in self.files), 134)

    def test_inventory_and_audio(self):
        path = M["verify"](images / "components.jsonl", M["G"]["LOCK"]["components.jsonl"])
        expected = {}
        for r in map(json.loads, path.read_text().splitlines()):
            p = r["path"]
            if r["source"] == "gsi":
                if p in M["MOUNTS"] or p.startswith(("/system/product/", "/system/system_ext/")):
                    continue
            elif r["partition"] != "vendor" or p.startswith("/vendor/etc/selinux/precompiled_sepolicy"):
                continue
            expected[p] = r["sha256"]
        for p in (stage / "overlay").rglob("*"):
            if p.is_file():
                expected["/" + str(p.relative_to(stage / "overlay"))] = M["digest"](p)
        for p, sha in expected.items():
            if p not in self.edits and p != M["RC"]:
                self.assertEqual(self.files.get(p), sha, p)
        self.assertEqual(self.files[M["PRIVATE"]], M["G"]["LOCK"]["test_binding"])
        self.assertEqual(self.meta[M["PRIVATE"]], self.meta[M["AUDIO"]])
        rc = self.content[M["RC"]]
        self.assertEqual(rc.count(b"LD_PRELOAD"), 1)
        self.assertEqual(hashlib.sha256(rc.replace(M["PRELOAD"], b"")).hexdigest(), expected[M["RC"]])
        self.assertFalse(any("precompiled_sepolicy" in p for p in self.files))

    def test_policy(self):
        for path, lines in self.edits.items():
            actual = self.content[path].decode().splitlines()
            for line in lines:
                self.assertEqual(actual.count(line), 1)
        for path, label in self.labels.items():
            if path.startswith("/data/"):
                continue
            mode, _, _, attrs = self.meta[path]
            self.assertEqual(attrs["selinux"].rstrip(b"\0").decode(), label)
            self.assertTrue(mode & 0o111)
        M["verify"](compiler, self.policy["compiler"])
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            root = Path(tmp) / "files"
            for name in self.policy["arguments"][10:]:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(self.content["/" + name])
            subprocess.run([compiler, *self.policy["arguments"]], cwd=root, check=True)
            self.assertEqual((Path(tmp) / "resolved.policy").read_bytes(), (stage / "resolved.policy").read_bytes())


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
