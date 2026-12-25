"""Offline resolution tests. Android binaries, device nodes and Binder stay unused."""
from pathlib import Path
import hashlib
import json
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
tool = runpy.run_path(str(ROOT / "scripts/r9-resolve.py"))
svc = tool["SVC"]
fixture = Path(sys.argv.pop(1)) if len(sys.argv) == 2 and not sys.argv[1].startswith("-") else None

# These shell functions are the only providers available to the reviewed templates.
MOCK = r"""
record() { printf '%s\n' "$*" >> trace; }
getprop() {
    case "$1" in
        vendor.fiio.factory.pending) echo "$PENDING";;
        sys.boot_completed) echo "$BOOT";;
        sys.fiio.cd.*) if [ -f "$1" ]; then read -r value < "$1"; echo "$value"; else echo idle; fi;;
        *) exit 97;;
    esac
}
setprop() { record set "$@"; echo "$2" > "$1"; }
broadcast() { record send "$@"; [ "$FAIL" = 0 ]; }
package() { record pm "$@"; }
dump() { echo "dump $*"; }
logcat() { echo "log $*"; }
sleep() { if [ "$REMOVE" = 1 ]; then : > removed; fi; }
present() { [ -f "${1##*/}" ] && [ ! -f removed ]; }
"""


class Services(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder / "trace").touch()

    def replay(self, name, status=0, **options):
        # Never execute text read from a firmware file or generated directory.
        text = svc["scripts"]()[name]
        text = text.replace("/mnt/vendor/persist/fiio_factory", "marker")
        text = text.replace("/data/misc/r9-logs", ".").replace("/dev/", "mock/")
        text = text.replace('[ -c "$node" ]', 'present "$node"').replace('[ ! -c "$node" ]', '! present "$node"')
        text = text.replace("exec /system/bin/", "/system/bin/")
        text = re.sub(r"/(?:system|vendor)/bin/(?:r9-)?", "", text)
        self.assertNotRegex(text, r"/(?:system|vendor|dev|mnt|data)/")
        env = dict(PATH="/dev/null", BOOT="0", PENDING="0", REMOVE="0", FAIL="0")
        proc = subprocess.run(["/bin/sh", "-c", MOCK + text], cwd=self.folder, env=env | options,
                              capture_output=True, text=True, timeout=3)
        self.assertEqual(proc.returncode, status, proc.stderr)
        trace = self.folder / "trace"
        events = trace.read_text().splitlines()
        trace.write_text("")
        return events

    def test_factory(self):
        probe = "r9_factory_probe"
        self.assertEqual(self.replay(probe), ["set vendor.fiio.factory.pending 0"])
        (self.folder / "marker").symlink_to("trace")
        self.assertEqual(self.replay(probe), ["set vendor.fiio.factory.pending 0"])
        (self.folder / "marker").unlink()
        (self.folder / "marker").touch()
        self.assertEqual(self.replay(probe), ["set vendor.fiio.factory.pending 1"])
        for boot, pending in [("0", "1"), ("1", "0"), ("1", "1; exit")]:
            self.assertEqual(self.replay(svc["FACTORY"], BOOT=boot, PENDING=pending), [])
        events = self.replay(svc["FACTORY"], BOOT="1", PENDING="1")
        self.assertEqual(events, [f"pm package {action} --user 0 {pkg}" for pkg in svc["PACKAGES"]
                                  for action in ("uninstall -k", "clear")])

    def test_radio(self):
        for name in svc["RADIO"]:
            expected = "send activity broadcast -a fiio.factory.restart." + name.split("_")[-1]
            self.assertEqual(self.replay(name), [expected])
            self.assertEqual(self.replay(name, status=1, FAIL="1"), [expected])

    def test_diagnostics(self):
        self.assertEqual(self.replay("output_logs"), [])
        for path, expected in [("flinger", "dump -t 5 media.audio_flinger"),
                               ("policy", "dump -t 5 media.audio_policy"),
                               ("audio", "log -d -t 256 -b main -s AudioFlinger AudioPolicyManager")]:
            target = self.folder / (path + ".txt")
            self.assertEqual(target.read_text().strip(), expected)
            self.assertEqual(target.stat().st_mode & 0o777, 0o600)

    def test_insert_remove(self):
        for name in ("sg0", "sg1", "sg3"):
            (self.folder / name).touch()
        events = self.replay("usbin_ctrl")
        self.assertEqual(sum("com.fiio.cd.insert " in line for line in events), 2)
        self.assertFalse(any("sg3" in line for line in events))
        self.assertEqual(self.replay("usbin_ctrl"), [])
        for index in range(2):
            (self.folder / f"sg{index}").unlink()
            events = self.replay("usbout_ctrl")
            self.assertEqual(sum("com.fiio.cd.eject " in line for line in events), 1)
            self.assertEqual((self.folder / "sys.fiio.cd.state").read_text().strip(), str(1 - index))
            self.assertEqual(self.replay("usbout_ctrl"), [])

    def test_cd_failure(self):
        (self.folder / "sg2").touch()
        self.replay("usbin_ctrl", status=1, FAIL="1")
        self.assertFalse((self.folder / "sys.fiio.cd.sg2.state").exists())
        events = self.replay("usbin_ctrl", REMOVE="1")
        self.assertTrue(any("STATE eject" in event for event in events))
        self.assertFalse(any("com.fiio.cd.insert " in event for event in events))


@unittest.skipUnless(fixture, "supply an offline resolution directory")
class Resolution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = fixture / "overlay"
        cls.info = json.loads((fixture / "resolution.json").read_text())
        cls.owners = json.loads((fixture / "owners.json").read_text())

    def test_checksums(self):
        files = set()
        for line in (fixture / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split(" *")
            files.add(name)
            self.assertEqual(tool["GSI"]["file_hash"](fixture / name), digest)
        self.assertEqual(files, {str(p.relative_to(fixture)) for p in fixture.rglob("*")
                                 if p.is_file() and p.name != "SHA256SUMS"})
        for key in ("physical_testing", "image_built", "integrated_guest_ready"):
            self.assertFalse(self.info[key])

    def test_partition_ownership(self):
        conflicts = json.loads((fixture / "conflicts.json").read_text())
        links = json.loads((fixture / "links.json").read_text())
        self.assertEqual(len(self.owners), 3388)
        self.assertEqual(len(conflicts), 76)
        self.assertEqual(sum(p.startswith("/product/") for p in conflicts), 49)
        for part in tool["PARTS"]:
            self.assertEqual(links["/system" + part], part)
            self.assertNotIn(part, links)
        for path, decision in conflicts.items():
            self.assertEqual(decision["source"], "/system" + path)
            self.assertNotEqual(decision["selected"], decision["rejected"])
            self.assertEqual(self.owners[path]["sha256"], decision["selected"])
            if path in links:
                self.assertIn(links[path].removeprefix("/system"), self.owners)
                digest = hashlib.sha256(links[path].encode()).hexdigest()
            else:
                digest = tool["GSI"]["file_hash"](self.root / path[1:])
            self.assertEqual(digest, decision["selected"])

    def test_vndk_and_vintf(self):
        pins = runpy.run_path(str(ROOT / "scripts/audio-guest/vintf.py"))["TREES"]
        self.assertEqual(set(self.info["vintf"]), {"gsi/system", "gsi/system/system_ext", "vendor"})
        for name, pair in self.info["vintf"].items():
            self.assertEqual(tuple(pair), pins[name])
        prefix = tool["VNDK"] + "/"
        damaged = {path: dict(row) for path, row in self.owners.items()}
        for path, row in damaged.items():
            if not path.startswith(prefix):
                continue
            row["architecture"] = "unknown"
            if path.endswith(".so"):
                with (self.root / path[1:]).open("rb") as stream:
                    header = stream.read(20)
                self.assertEqual(header[:4], b"\x7fELF")
                arch = {40: "arm", 183: "arm64"}[int.from_bytes(header[18:20], "little")]
                self.assertEqual(arch, "arm64" if "/lib64/" in path else "arm")
                row["architecture"] = arch
        tool["validate_vndk"](damaged, self.root)
        del damaged[next(p for p in damaged if p.startswith(prefix + "lib/"))]
        with self.assertRaisesRegex(ValueError, "incomplete VNDK"):
            tool["validate_vndk"](damaged, self.root)

    def test_six_replacements_and_probe(self):
        bindings = json.loads((fixture / "bindings.json").read_text())
        self.assertEqual(set(bindings), set(svc["SERVICES"]) | {"r9_factory_probe"})
        for name, template in svc["scripts"]().items():
            record = bindings[name]
            path = self.root / record["executable"][1:]
            self.assertEqual(path.read_text(), template)
            self.assertFalse(path.stat().st_mode & 0o111)
            self.assertTrue(record["triggers"])
            for command, spec in record["commands"].items():
                if command.startswith("/system/bin/r9-"):
                    self.assertEqual(tool["GSI"]["file_hash"](self.root / command[1:]), spec["sha256"])
        vendor = (self.root / "vendor/bin/fiio_system_ctrl.sh").read_text()
        self.assertNotIn("chmod", vendor)
        self.assertIn("bw_hwmon", vendor)
        self.assertIn("performance", vendor)

    def test_binary_access(self):
        self.assertNotIn("-N", self.info["arguments"])
        access = runpy.run_path(str(ROOT / "scripts/r9-access.py"))["Access"](fixture / "resolved.policy")
        actual = svc["verify"](access, svc["scripts"]())
        self.assertEqual(actual, json.loads((fixture / "access.json").read_text()))
        self.assertEqual(len(actual), self.info["access_checks"])
        for name in svc["SERVICES"]:
            self.assertFalse(access.allows(name, "system_file", "file", "execute_no_trans"))
        for d in svc["CD"]:
            self.assertFalse(access.allows(d, "sg_device", "chr_file", "setattr"))
            self.assertFalse(access.allows(d, "fiio_ctrl_exec", "file", "entrypoint"))
        self.assertFalse(access.allows("atfwd", "default_prop", "property_service", "set"))


if __name__ == "__main__":
    unittest.main()
