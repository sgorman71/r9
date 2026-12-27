"""Host regression checks for the private R9 staging helper."""
import runpy
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

M = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-m6-google.py"))


class GoogleStage(unittest.TestCase):
    def test_grants_and_explicit_denials(self):
        files = M["changes"](*map(Path, sys.argv[1:4]))
        policies = {}
        for part, items in files.items():
            self.assertEqual(len(items), 3 if part == "system" else 5)
            for path, data in items.items():
                if path.endswith(".xml"):
                    for node in ET.fromstring(data):
                        pkg = node.get("package")
                        self.assertEqual(part, "system" if pkg == "com.google.android.gms" else "system_ext")
                        policies[pkg] = {p.get("name"): p.tag for p in node}
                elif data is not None:
                    self.assertIn("/priv-app/", path)
                    self.assertTrue(data.startswith(b"PK"))
        self.assertEqual(len(policies), 3)
        decisions = [v for policy in policies.values() for v in policy.values()]
        self.assertEqual(decisions.count("permission"), 21)
        self.assertEqual(decisions.count("deny-permission"), 130)
        store = policies["com.android.vending"]
        self.assertEqual(store["com.android.permission.USE_INSTALLER_V2"], "permission")
        self.assertEqual(store["android.permission.INSTALL_PACKAGES"], "permission")
        self.assertEqual(store["android.permission.MANAGE_USERS"], "permission")
        observer = "android.permission.OBSERVE_GRANT_REVOKE_PERMISSIONS"
        self.assertEqual(policies["com.google.android.gms"][observer], "permission")
        for name in ("MANAGE_USERS", "READ_PRIVILEGED_PHONE_STATE", "LOCATION_HARDWARE"):
            self.assertEqual(policies["com.google.android.gms"]["android.permission." + name], "permission")
        for policy in policies.values():
            if policy is policies["com.google.android.gsf"]:
                self.assertEqual(policy["android.permission.MANAGE_USERS"], "deny-permission")
            for name in ("MASTER_CLEAR", "RECOVERY", "REBOOT", "CAPTURE_AUDIO_OUTPUT"):
                self.assertNotEqual(policy.get("android.permission." + name), "permission")

    def test_unlisted_and_missing(self):
        for requests in (set(), {str(i) for i in range(35)}):
            with self.assertRaises(ValueError):
                M["policy"]("Phonesky", requests, set())

    def test_collisions_and_changed_files(self):
        base = {"/priv-app": None}
        for path in ("/priv-app", "/missing/file.apk"):
            with self.assertRaises(ValueError):
                M["expected"](base, {path: b"apk"})
        dest = "/priv-app/file.apk"
        wanted = M["expected"](base, {dest: b"apk"})
        self.assertEqual(wanted[dest][0], (0o100644, 0, 0, {"selinux": b"u:object_r:system_file:s0\0"}))
        self.assertNotEqual(wanted, M["expected"](base, {dest: b"changed"}))
        with self.assertRaises(ValueError):
            M["pin"](Path(__file__), "0" * 64)


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
