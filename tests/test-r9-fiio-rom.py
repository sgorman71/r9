"""Check opt-in ROM population, compiled policy, private Music payload and guest evidence."""
import hashlib
import json
import mmap
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

scripts = Path(__file__).resolve().parents[1] / "scripts"
rom = runpy.run_path(str(scripts / "fiio/rom.py"))
image = runpy.run_path(str(scripts / "r9-image.py"))
P = rom["P"]
inventory, stage, package, compiler, guest = (Path(p).resolve() for p in sys.argv[1:])
tree = package / "rom"


def content(path):
    return (tree / path[1:]).read_bytes()


class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P["check"](stage)
        cls.manifest = json.loads((package / "stage.json").read_text())

    def test_m52(self):
        self.assertEqual(self.manifest["vndk"], 31)
        self.assertFalse(self.manifest["flashable"])
        P["verified"](package / "FiiOMusic.apk", rom["APK_HASH"])
        self.assertFalse(list(tree.rglob("*.apk")))
        self.assertEqual(self.manifest["apk"], rom["APK_HASH"])
        self.assertEqual(set(self.manifest["files"]), rom["EDITS"] | {rom["DAEMON"]})

    def test_population(self):
        # Stream original inputs through the same callback as the image builder.
        # No new partition files or writable mounts are needed.
        pins = json.loads((scripts / "r9-inputs.json").read_text())
        seen = set()
        for part, src in (("vendor", "stock"), ("system", "gsi")):
            path = P["verified"](inventory / src / (part + ".img"), pins[src]["partitions"][part]["sha256"])
            with path.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm, \
                    tempfile.TemporaryDirectory() as tmp:
                fs = P["M"]["Ext4"](mm)

                def check(name, meta, data=None):
                    key = name if part == "system" else "/vendor" + name
                    if key in self.manifest["files"]:
                        self.assertNotIn(key, seen)
                        seen.add(key)
                        self.assertEqual(data, content(key), key)
                        row = self.manifest["files"][key]
                        self.assertEqual(hashlib.sha256(data).hexdigest(), row["sha256"])
                        self.assertEqual(meta[:3], (int(row["mode"], 8), row["uid"], row["gid"]))
                        self.assertEqual(meta[3]["selinux"].rstrip(b"\0").decode(), row["label"])

                rom["apply"](part, check, lambda add: image["populate"](fs, part, stage, Path(tmp), add),
                             (guest / "root/fiio/events").read_bytes())
        self.assertEqual(seen, set(self.manifest["files"]))

    def test_triggers(self):
        init = content(rom["RC"]).decode()
        self.assertNotIn("mmcblk0p1", init)
        self.assertNotIn("fiio.sys.ctrl=", init)
        self.assertIn("service numservice /system/bin/numservice.sh\n    disabled", init)
        self.assertIn("on property:vendor.fiio.check.ready=1\n    start numservice", init)
        self.assertIn("on property:sys.boot_completed=1\n    start r9_cd_events", init)
        self.assertIn("on property:vendor.fiio.cd.mask=* && property:sys.boot_completed=1\n"
                      "    start usbout_ctrl\n    start usbin_ctrl", init)
        self.assertEqual(re.findall(r"^on property:((?:fiio\.|persist\.(?:gesture|fiio)\.)[^=]+)=", init, re.M),
                         ["fiio.output.logs"] * 2)
        self.assertNotIn(b"r9_trigger_prop", content(rom["PLAT"]))
        self.assertIn(b"fiio.output.logs u:object_r:r9_log_switch_prop:s0 exact enum 0 1\n", content(rom["PLAT"]))
        self.assertIn(b"vendor.fiio.cd.mask u:object_r:r9_cd_mask_prop:s0 exact enum 0 1 2 3 4 5 6 7\n",
                      content(rom["VENDOR"]))
        self.assertNotIn(b"persist.sys.useradb", content(rom["NUM"]))

    def test_inventory_invalid_last_flag(self):
        # Run only our own consumer against mock shell functions.
        mock = """getprop() {
            case "$1" in *.ready) echo 1;; *.nb) echo invalid;; *) echo true;; esac
        }
        setprop() { echo unexpected; }
        """
        process = subprocess.run(["/bin/sh", "-c", mock + (scripts / "fiio/inventory.sh").read_text()],
                                 capture_output=True, text=True, env={"PATH": "/dev/null"})
        self.assertEqual((process.returncode, process.stdout), (1, ""))

    def test_recorder(self):
        log = (guest / "log").read_text()
        for marker in ("Mounted both images and verified VNDK 31", "PASS ordered presence-only inventory",
                       "PASS filtered optical attach and detach", "R9 SERVICE GUEST PASS"):
            self.assertIn(marker, log.splitlines())
        for path, fixture in {**rom["CD"], rom["PROBE"]: "probe", rom["NUM"]: "inventory"}.items():
            self.assertEqual(content(path), (guest / "root/fiio" / fixture).read_bytes())
        self.assertEqual([line for line in log.splitlines() if line.startswith("activity broadcast ")], [
            "activity broadcast -a com.fiio.cd." + action + " --es DEV_NAME /dev/sg1" + state
            for action, state in (("change_state", " --es STATE Initializing"),
                                  ("change_state", " --es STATE insert"), ("insert", ""), ("eject", ""))])

    def test_policy(self):
        info = json.loads((stage / "resolution.json").read_text())
        args = info["arguments"]
        P["verified"](compiler, info["compiler"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "policy"
            for entry in args[10:]:
                dest = root / entry
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(content("/" + entry) if "/" + entry == rom["POLICY"]
                                 else (stage / "overlay" / entry).read_bytes())
            subprocess.run([compiler, *args], cwd=root, check=True)
            access = runpy.run_path(str(scripts / "r9-access.py"))["Access"](root.parent / "resolved.policy")
            svc = rom["SVC"]
            self.assertEqual(svc["verify"](access, svc["scripts"]()), json.loads((stage / "access.json").read_text()))
            for target in ("r9_inventory_prop", "r9_cd_mask_prop", "r9_log_switch_prop"):
                self.assertTrue(access.allows("vendor_init", target, "file", "read"))
                for domain in ("vendor_init", "system_server", "untrusted_app_32", "untrusted_app", "platform_app"):
                    self.assertFalse(access.allows(domain, target, "property_service", "set"))
            for domain in svc["CD"]:
                self.assertTrue(access.allows(domain, "r9_cd_mask_prop", "file", "read"))
                self.assertFalse(access.allows(domain, "r9_cd_mask_prop", "property_service", "set"))
            for domain, target in (("r9_cd_events", "r9_cd_mask_prop"), ("numservice", "r9_check_prop"),
                                   ("r9_factory_probe", "r9_inventory_prop")):
                self.assertTrue(access.allows(domain, target, "property_service", "set"))
            self.assertTrue(access.allows("r9_cd_events", "device", "dir", "watch"))
            self.assertTrue(access.allows("init", "r9_cd_events", "process", "transition"))
            self.assertTrue(access.allows("numservice", "r9_inventory_prop", "file", "read"))
            for target in ("r9_cd_prop", "r9_inventory_prop", "default_prop", "vendor_usb_prop"):
                self.assertFalse(access.allows("r9_cd_events", target, "property_service", "set"))
            for permission in ("open", "read", "write", "setattr"):
                self.assertFalse(access.allows("r9_cd_events", "sg_device", "chr_file", permission))
            self.assertFalse(access.allows("numservice", "persist_file", "file", "read"))
            self.assertFalse(access.allows("numservice", "vendor_usb_prop", "property_service", "set"))


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1], verbosity=2)
