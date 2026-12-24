"""Host-only checks. Supply a completed inventory directory for fixture assertions."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
tool = runpy.run_path(str(ROOT / "scripts/r9-inventory.py"))
fixture = Path(sys.argv.pop(1)) if len(sys.argv) == 2 and not sys.argv[1].startswith("-") else None


class InventoryTests(unittest.TestCase):
    def test_unknown_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            pins = json.loads((ROOT / "scripts/r9-inputs.json").read_text())
            for pin in pins.values():
                (folder / pin["archive"]).write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "unrecognized"):
                tool["extract"](folder, folder, pins)
            self.assertFalse((folder / "stock").exists())

    def test_operation_and_partition_hashes(self):
        data = b"abcd"
        digest = hashlib.sha256(data).digest()
        op = b"\x08\x00\x10\x00\x18\x04\x32\x04\x08\x00\x10\x01\x42\x20" + digest
        part = {7: [b"\x08\x04\x12\x20" + digest], 8: [op]}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tool["reconstruct"](io.BytesIO(data), 0, 4, part, folder / "ok")
            self.assertEqual((folder / "ok").read_bytes(), data)
            with self.assertRaisesRegex(ValueError, "operation digest"):
                tool["reconstruct"](io.BytesIO(b"bad!"), 0, 4, part, folder / "bad")
            part[7] = [b"\x08\x04\x12\x20" + bytes(32)]
            with self.assertRaisesRegex(ValueError, "OTA partition"):
                tool["reconstruct"](io.BytesIO(data), 0, 4, part, folder / "wrong")

    def test_wrong_abi(self):
        rows = [dict(source="stock", partition="vendor", kind="elf", architecture=arch,
                     path=path, dependencies=deps, evidence=[], feature="audio")
                for arch, path, deps in [("arm", "/vendor/bin/client", ["libx.so"]),
                                         ("arm64", "/vendor/lib64/libx.so", [])]]
        gaps = tool["analyze"](rows, {"stock": {}}, {"stock": {}})
        self.assertEqual({g["profile"] for g in gaps}, {"stock", "candidate"})
        self.assertEqual(rows[0]["provider"]["candidate"]["libx.so"], [])

    def test_manifest(self):
        xml = b"""<manifest><hal><name>example</name><version>1.0</version>
        <interface><name>IA</name><instance>default</instance></interface></hal>
        <hal format="aidl"><name>test</name><fqname>IB/default</fqname></hal></manifest>"""
        self.assertEqual(tool["instances"](xml), ["example@1.0::IA/default", "test.IB/default"])

    def test_init_alias_and_triggers(self):
        services, triggers = {}, {}
        tool["parse_rc"](b"""on boot
    start sample
service sample /system/system_ext/bin/sample
    class main
    # disabled
on property:test=1
    restart sample
""", "example.rc", services, triggers)
        self.assertEqual(services, {"/system_ext/bin/sample": [("sample", "example.rc")]})
        self.assertEqual(triggers["sample"], {"class main", "boot", "property:test=1"})

    def test_invalid_payload(self):
        with self.assertRaisesRegex(ValueError, "expected full"):
            tool["payload"](io.BytesIO(bytes(24)))
        for data in (b"\x80", b"\x0a\x03a", b"\x0b"):
            with self.assertRaises(ValueError):
                tool["fields"](data)


@unittest.skipUnless(fixture, "provide inventory directory for firmware checks")
class FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [json.loads(line) for line in (fixture / "components.jsonl").read_text().splitlines()]
        cls.gaps = [json.loads(line) for line in (fixture / "gaps.jsonl").read_text().splitlines()]
        cls.stock = {r["path"]: r for r in cls.rows if r["source"] == "stock" and r["kind"] != "image"}

    def test_partitions(self):
        pins = json.loads((ROOT / "scripts/r9-inputs.json").read_text())
        for source, pin in pins.items():
            for name, spec in pin["partitions"].items():
                image = fixture / source / (name + ".img")
                self.assertEqual(image.stat().st_size, spec["bytes"])
                self.assertEqual(tool["file_hash"](image), spec["sha256"])

    def test_inventory(self):
        keys = [(r["source"], r["partition"], r["path"]) for r in self.rows]
        self.assertEqual(keys, sorted(set(keys)))
        self.assertEqual(len(keys), 15381)
        self.assertEqual(sum(len(r.get("stock_audio_reference", [])) for r in self.rows), 213)
        for row in self.rows:
            if row["kind"] != "image":
                self.assertTrue(row["selinux"].startswith("u:object_r:"), row["path"])
            self.assertIn(row["action"], {"investigate", "retain", "rebuild", "replace", "omit"})
        self.assertEqual(self.stock["/system/app/FiiOMusic/FiiOMusic.apk"]["sha256"],
                         "2704b852a68bb081c9d9ded77a8167a6097c125ed6e35e7ece1962337a70d9f4")
        self.assertEqual(self.stock["/vendor/lib/hw/audio.primary.sdm660.so"]["sha256"],
                         "cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78")

    def test_guest_runtime(self):
        gsi = {row["path"]: row["sha256"] for row in self.rows if row["source"] == "gsi"}
        for line in (ROOT / "scripts/audio-guest/runtime.sha256").read_text().splitlines():
            expected, path = line.split()
            prefix = "/system/system_ext/" if path.startswith("apex/") else "/"
            self.assertEqual(gsi[prefix + path], expected, path)

    def test_integrations(self):
        missing = {g["missing"] for g in self.gaps if g["profile"] == "candidate"}
        for name, service, trigger in (("fiio_init", "fiio_init_service", "fiio.init.service=1"),
                                       ("fiio_stop_uac2.sh", "fiio_stop_uac", "fiio.stop.uac.user=0")):
            row = self.stock["/system/bin/" + name]
            self.assertIn(row["path"], missing)
            self.assertIn(service, row["init_service"])
            self.assertIn("property:" + trigger, row["trigger"])
            self.assertIn("/vendor/etc/init/hw/init.fiio.common.rc", row["evidence"])
        for path in ("/system_ext/bin/qccsyshalservice", "/system/bin/sigma_miracasthalservice"):
            self.assertIn(path, missing)
            self.assertIn(self.stock[path]["vintf"][0], missing)
        self.assertIn("android.hardware.audio@6.0::IDevicesFactory/default",
                      self.stock["/vendor/etc/vintf/manifest.xml"]["vintf"])

    def test_provider_review(self):
        def vendor(profile):
            return {(g["consumer"], g["missing"]) for g in self.gaps
                    if g["profile"] == profile and g["consumer"].startswith("/vendor/")}

        self.assertEqual(vendor("stock"), vendor("candidate"))
        self.assertEqual(len(vendor("stock")), 21)
        self.assertTrue(all(g["feature"] and g["next_test"] for g in self.gaps))


if __name__ == "__main__":
    unittest.main()
