"""Read back the serialized candidate and compile its actual CIL with assertions enabled."""
import hashlib
import json
import mmap
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / "scripts/r9-image.py"))
I = runpy.run_path(str(ROOT / "scripts/fiio/integrated.py"))
R = runpy.run_path(str(ROOT / "scripts/fiio/rom.py"))
stage, out, compiler, avb = (Path(p).resolve() for p in sys.argv[1:])
sys.argv[1:] = []
report = json.loads((out / "candidate.json").read_text())
resolution = json.loads((stage / "resolution.json").read_text())


class Images(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content, cls.labels, cls.hashes = {}, {}, {}
        wanted = set(I["EDITS"]) | {I["APK"], I["MARKER"], M["RC"], M["PRIVATE"], R["DAEMON"]}
        wanted |= {"/" + p for p in resolution["arguments"][10:]}
        for part in M["SIZES"]:
            image = out / (part + ".img")
            with image.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                fs = M["P"]["M"]["Ext4"](mm)
                for name, meta, inode in M["P"]["entries"](fs):
                    path = name if part == "system" else "/" + part + name
                    cls.labels[path] = meta
                    if meta[0] >> 12 == 4:
                        continue
                    data = fs.content(inode)
                    cls.hashes[path] = hashlib.sha256(data).hexdigest()
                    if path in wanted:
                        cls.content[path] = data

    def test_evidence_and_integrity(self):
        self.assertFalse(report["flashable"] or report["signed"] or report["boot_runtime_enforcement_verified"])
        self.assertEqual(report["id"], I["IDENTITY"])
        self.assertEqual(report["implementation"], I["implementation"]())
        self.assertEqual(report["vndk"], 31)
        total = 0
        M["verify"](avb, M["AVB"])
        for part, row in report["partitions"].items():
            path = M["verify"](out / (part + ".img"), row["sha256"])
            self.assertEqual(path.stat().st_size, row["expanded_bytes"])
            self.assertEqual(row, json.loads((out / (part + ".first.json")).read_text()))
            total += row["expanded_bytes"]
            subprocess.run([sys.executable, "-B", avb, "verify_image", "--image", path], check=True)
        self.assertEqual(report["remaining_bytes"], 5314772992 - total)
        self.assertGreater(report["remaining_bytes"], 0)
        if "component_reuse" in report:
            reuse = report["component_reuse"]
            source = out / "component-source.json"
            self.assertEqual(M["digest"](source), reuse["sha256"])
            previous = json.loads(source.read_text())
            for part in reuse["partitions"]:
                self.assertEqual(previous["partitions"][part], report["partitions"][part])
        for line in (out / "SHA256SUMS").read_text().splitlines():
            sha, name = line.split()
            self.assertEqual(M["digest"](out / name), sha)

    def test_build_identity(self):
        lines = self.content["/system/build.prop"].decode().splitlines()
        expected = dict(I["PROPERTIES"], **{"ro.debuggable": "0", "ro.build.version.sdk": "34",
                                            "ro.build.version.security_patch": "2023-12-05"})
        for key, value in expected.items():
            self.assertEqual([line for line in lines if line.startswith(key + "=")], [key + "=" + value])
        self.assertEqual(report["id"], "r9-a14-candidate.2")
        self.assertEqual(I["FINGERPRINT"], "fiio/r9/r9:14/R9A14.2/r9-a14-candidate.2:user/dev-keys")
        self.assertEqual(report["files"]["boot.img"]["sha256"],
                         "0b43bf572058e66a8efec1b3aedfa52979864316c73965e16bbcfcdeb0087968")

    def test_app_and_fiio_files(self):
        self.assertEqual(self.hashes[I["APK"]], report["files"]["rgb-lab.apk"]["sha256"])
        self.assertEqual(self.content[I["MARKER"]], (I["IDENTITY"] + "\n").encode())
        self.assertEqual(self.labels[I["APK"]][:3], (0o100644, 0, 0))
        self.assertIn(I["SEAPP"].encode(), self.content["/system/etc/selinux/plat_seapp_contexts"])
        certificate = (out / "rgb-cert.der").read_bytes().hex()
        mac = ET.fromstring(self.content["/system/etc/selinux/plat_mac_permissions.xml"])
        signers = [s for s in mac.findall("signer") if s.get("signature") == certificate]
        self.assertEqual(len(signers), 1)
        self.assertIsNone(signers[0].find("seinfo"))
        package = signers[0].find("package")
        self.assertEqual(package.get("name"), I["PACKAGE"])
        self.assertEqual(package.find("seinfo").get("value"), "r9_rgb")
        self.assertIn(I["STOP_CONTEXT"].encode(), self.content["/system/etc/selinux/plat_property_contexts"])
        self.assertIn(b"on property:fiio.stop.uac.user=0\n    start fiio_stop_uac\n",
                      self.content["/vendor/etc/init/hw/init.fiio.common.rc"])
        self.assertIn(b"service r9_cd_events /vendor/bin/r9-cd-events",
                      self.content["/vendor/etc/init/hw/init.fiio.common.rc"])
        self.assertEqual(self.labels[R["DAEMON"]], R["DAEMON_META"])
        daemon = self.content[R["DAEMON"]]
        self.assertEqual(daemon[:5], b"\x7fELF\x02")
        self.assertEqual(int.from_bytes(daemon[18:20], "little"), 183)
        self.assertEqual(self.hashes[M["PRIVATE"]], M["G"]["LOCK"]["test_binding"])
        self.assertIn(M["PRELOAD"], self.content[M["RC"]])
        self.assertEqual(self.content[M["RC"]].count(M["PRELOAD"]), 1)
        runtime = dict(reversed(line.split()) for line in
                       (ROOT / "scripts/audio-guest/runtime.sha256").read_text().splitlines())
        for path in ("system/lib64/android.hardware.audio@6.0.so",
                     "system/lib64/libhidlbase.so", "system/lib/libhidlbase.so"):
            self.assertEqual(self.hashes["/" + path], runtime[path])

    def test_vndk_ownership_and_no_guest_content(self):
        for path, row in json.loads((stage / "owners.json").read_text()).items():
            self.assertEqual(self.hashes[path], row["sha256"], path)
        for abi in ("lib", "lib64"):
            prefix = "/system_ext/apex/com.android.vndk.v31/" + abi + "/"
            self.assertEqual(sum(p.startswith(prefix) and p.endswith(".so") for p in self.hashes), 134)
        # These fixed guest-only files must never enter a physical candidate.
        for path in self.hashes:
            self.assertFalse(path.startswith(("/system/bin/r9-lab", "/system/etc/init/r9-lab")), path)
        self.assertNotIn("/vendor/bin/r9-display", self.hashes)

    def test_actual_serialized_policy(self):
        M["verify"](compiler, resolution["compiler"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "policy"
            root.mkdir()
            paths = resolution["arguments"][10:]
            for name in paths:
                data = self.content["/" + name]
                self.assertNotIn(b"(typepermissive ", data)
                intended = (stage / "overlay" / name).read_bytes()
                if "/" + name == R["POLICY"]:
                    intended = I["edit"]("/" + name, R["edit"]("/" + name, intended), b"")
                self.assertEqual(data, intended, "serialized CIL differs from prechecked policy: " + name)
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            subprocess.run([compiler, "-m", "-M", "true", "-G", "-c", "30",
                            "-o", "candidate.policy", "-f", "/dev/null", *paths], cwd=root, check=True)
            access = runpy.run_path(str(ROOT / "scripts/r9-access.py"))["Access"](root / "candidate.policy")
            self.assertEqual(R["SVC"]["verify"](access, R["SVC"]["scripts"]()),
                             json.loads((stage / "access.json").read_text()))
            decisions = I["access_checks"](access)
            self.assertEqual(len(decisions), 36)
            for level in ("s0:c0,c256,c512,c768", "s0:c42,c256,c522,c768"):
                self.assertIn(["r9_rgb_app", "r9_rgb_led", "file", "write", True, level], decisions)
                self.assertIn(["r9_rgb_app", "sysfs", "file", "write", False, level], decisions)
            type(self).access_count = len(decisions)
            self.assertEqual(len(I["label_checks"](access)), 9)
            type(self).policy_sha256 = hashlib.sha256((root / "candidate.policy").read_bytes()).hexdigest()


if __name__ == "__main__":
    program = unittest.main(exit=False)
    if not program.result.wasSuccessful():
        raise SystemExit(1)
    proof = dict(schema=1, candidate_manifest_sha256=M["digest"](out / "candidate.json"),
                 verifier_sha256=M["digest"](Path(__file__)), policy_sha256=Images.policy_sha256,
                 compiler_sha256=resolution["compiler"], avbtool_sha256=M["AVB"],
                 tests=program.result.testsRun, existing_service_checks=299,
                 candidate_access_checks=Images.access_count, compiled_label_checks=9, neverallow_checks=True,
                 runtime_enforcement_verified=False, hardware_tested=False,
                 images={part: row["sha256"] for part, row in report["partitions"].items()})
    M["G"]["write_json"](out / "verification.json", proof)
    lines = [line for line in (out / "SHA256SUMS").read_text().splitlines()
             if line.split()[1] != "verification.json"]
    lines.append(M["digest"](out / "verification.json") + "  verification.json")
    (out / "SHA256SUMS").write_text("\n".join(lines) + "\n")
    print("Saved successful offline image/policy verification; hardware and runtime remain unverified")
