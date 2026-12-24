"""Check the M2 offline policy harness and, optionally, its pinned results."""
import json
from pathlib import Path
import runpy
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
tool = runpy.run_path(str(ROOT / "scripts/r9-policy.py"))
fixture = Path(sys.argv.pop(1)) if len(sys.argv) == 2 and not sys.argv[1].startswith("-") else None


class HarnessTests(unittest.TestCase):
    def test_profiles(self):
        for profile in tool["PROFILES"]:
            paths = tool["inputs"](profile)
            self.assertEqual(len(paths), len(set(paths)))
            self.assertEqual(paths[-1], "stock/vendor/etc/selinux/vendor_sepolicy.cil")
            self.assertEqual(any("compat.cil" in p for p in paths), profile != "stock")
            self.assertEqual(any("system_ext/" in p for p in paths), profile != "gsi")
            self.assertEqual(any("product/" in p for p in paths), profile in ("stock", "gsi-ext-product"))
        self.assertNotIn("-N", tool["FLAGS"])

    def test_diagnostics(self):
        log = ("neverallow check failed at a.cil:12 from public/domain.te:23\n"
               "    allow at b.cil:20\nneverallow check failed at b.cil:42\n")
        self.assertEqual(tool["diagnostics"](log), {"a.cil": 1, "b.cil": 1})
        with self.assertRaisesRegex(ValueError, "diagnostic format"):
            tool["diagnostics"]("neverallow check failed somewhere")


@unittest.skipUnless(fixture, "provide the policy report directory for pinned regression checks")
class PinnedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((fixture / "report.json").read_text())
        cls.results = cls.report["profiles"]

    def test_evidence(self):
        for name, digest in self.report["input_sha256"].items():
            self.assertEqual(tool["file_hash"](fixture / name), digest)
        for profile, record in self.results.items():
            self.assertNotIn("-N", record["arguments"])
            for name in tool["inputs"](profile):
                self.assertIn(name, record["arguments"])
                self.assertIn(name, self.report["input_sha256"])
            self.assertEqual(record["neverallow_diagnostics"],
                             tool["diagnostics"]((fixture / (profile + ".log")).read_text()))

    def test_control_and_blockers(self):
        stock = self.results["stock"]
        self.assertEqual(stock["exit_code"], 0)
        self.assertEqual(stock["policy_sha256"], tool["file_hash"](fixture / "stock.policy"))
        self.assertEqual(stock["missing_domain_names"], [])
        self.assertEqual(self.results["gsi"]["neverallow_diagnostics"], {
            "gsi/system/etc/selinux/plat_sepolicy.cil": 127,
            "stock/vendor/etc/selinux/plat_pub_versioned.cil": 34,
        })
        for name in ("gsi", "gsi-ext", "gsi-ext-product"):
            self.assertGreater(self.results[name]["exit_code"], 0)
            self.assertFalse((fixture / (name + ".policy")).exists())
        for name in ("gsi-ext", "gsi-ext-product"):
            self.assertIn("Failed to resolve typeattributeset", self.results[name]["first_diagnostic"][0])
            self.assertEqual(self.results[name]["missing_domain_names"],
                             ["mediaserverwrapper", "remote_prov_app", "virtmanager"])

    def test_service_labels(self):
        records = self.report["services"]
        self.assertEqual(len(records), 13)
        self.assertEqual(sum(row["candidate_label"] == "absent" for row in records), 9)
        init = next(row for row in records if row["service"] == "fiio_init_service")
        self.assertEqual(init["stock_label"], "u:object_r:system_file:s0")
        self.assertEqual(init["direct_vendor_entrypoints"], ["fiio_init_service_exec"])
        self.assertFalse(init["disabled"])
        for name, profile in self.results.items():
            labels = profile["hwservice_labels"]
            self.assertEqual(labels["android.hardware.audio::IDevicesFactory"],
                             ["u:object_r:hal_audio_hwservice:s0"])
            for iface in ("vendor.qti.hardware.qccsyshal::IQccsyshal",
                          "vendor.qti.hardware.sigma_miracast::Isigma_miracast"):
                self.assertEqual(bool(labels[iface]), name != "gsi")
            self.assertFalse(labels["android.hardware.quectelat::IQuectelat"])


if __name__ == "__main__":
    unittest.main()
