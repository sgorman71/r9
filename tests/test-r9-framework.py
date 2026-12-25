"""Check guest evidence and the distinction between startup and boot completion."""
from pathlib import Path
import mmap
import runpy
import sys
import unittest

summarize = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                             "scripts/framework-guest/report.py"))["summarize"]
logs = [Path(name) for name in sys.argv[1:]]
HEADER = b"R9LAB profile=single\nR9 LAB enforcing=1\n"


class ReportTests(unittest.TestCase):
    def test_invalid_capture(self):
        for raw in (b"", HEADER * 2, HEADER + b"Kernel panic", HEADER + b"permissive=1"):
            with self.assertRaises(ValueError):
                summarize(raw)

    def test_no_false_boot(self):
        report = summarize(HEADER + b"""[  9.4] init: ... started service 'zygote' has pid 7
[  9.5] init: Command 'write /dev/kmsg R9LAB sys.boot_completed=1'
[  9.6] logd: Ignored bug_map definition in system_server
[ 10.0] init: Service 'zygote' (pid 7) received signal 9
""")
        self.assertEqual(report["starts"]["zygote"], 1)
        self.assertEqual(report["failures"]["zygote received signal 9"], 1)
        self.assertFalse(any(report["observed"].values()))

    def test_independent_milestones(self):
        report = summarize(HEADER + b"""I/SystemServer(  827): Entered the Android system server!
12  activity: [android.app.IActivityManager]
""")
        self.assertEqual(report["binder_services_seen"], ["activity"])
        self.assertTrue(report["observed"]["system_server"])
        self.assertFalse(report["observed"]["boot_completed"])
        self.assertTrue(summarize(HEADER + b"[ 12.5] R9LAB sys.boot_completed=1\n")
                        ["observed"]["boot_completed"])

    def test_module_loading_is_not_service_discovery(self):
        report = summarize(HEADER + b"""I/AudioFlinger( 508): loadHwModule() Loaded usb audio interface, handle 10
E/AudioFlinger( 508): loadHwModule() error -19 loading module primary
Found 30 services:
28  vold: []
""")
        self.assertEqual(report["audio_loaded"], ["usb"])
        self.assertEqual(report["audio_errors"], {"-19 loading module primary": 1})
        self.assertEqual(report["binder_counts"], [30])
        self.assertEqual(report["binder_services_seen"], ["vold"])
        self.assertFalse(report["observed"]["boot_completed"])

    def test_real_captures(self):
        if not logs:
            self.skipTest("Provide serial logs for all seven profiles")
        results = {}
        for path in logs:
            report = summarize(path.read_bytes())
            profile = report["profile"]
            results[profile] = report
            for milestone in ("selinux_policy_loaded", "vndk31_mounted", "linker_config",
                              "device_manifest", "framework_manifest", "factory_probe", "art_boot"):
                self.assertTrue(report["observed"][milestone], (profile, milestone))
            for name in ("servicemanager", "hwservicemanager", "vold"):
                self.assertGreater(report["starts"][name], 0, (profile, name))
            self.assertTrue(report["rejected_fiio_triggers"] or report["observed"]["boot_completed"])
        self.assertEqual(set(results), {"ab", "single", "headless", "memfd", "netfilter", "audio", "virt"})
        self.assertGreater(results["ab"]["starts"]["update_verifier_nonencrypted"], 0)
        self.assertTrue(results["ab"]["boot_control_waits"] or results["ab"]["observed"]["boot_completed"])
        for name in ("single", "headless", "memfd", "netfilter", "audio", "virt"):
            self.assertTrue(results[name]["observed"]["zygote_runtime"])
            self.assertNotIn("update_verifier_nonencrypted", results[name]["starts"])
        self.assertIn("surfaceflinger", results["single"]["starts"])
        for name in ("headless", "memfd", "netfilter", "audio", "virt"):
            for svc in ("surfaceflinger", "vendor.hwcomposer-2-1", "vendor.qti.hardware.display.allocator"):
                self.assertNotIn(svc, results[name]["starts"])

    def test_kernel_module_sets(self):
        if not logs:
            self.skipTest("Provide serial logs with adjacent initramfs staging directories")
        source = Path(__file__).resolve().parents[1] / "scripts/framework-guest"
        for log in logs:
            name = summarize(log.read_bytes())["profile"]
            root = log.parent / "root"
            groups = ["runtime"]
            if name in ("netfilter", "audio", "virt"):
                groups.append("netfilter")
            if name == "virt":
                groups.append("netlink")
            expected = []
            extras = []
            for group in groups:
                entries = (source / (group + ".sha256")).read_text().splitlines()
                modules = [Path(row.split()[1]).stem for row in entries if row.endswith(".ko.xz")]
                expected.extend(modules)
                if group != "runtime":
                    extras.extend(modules)
            self.assertCountEqual([path.name for path in root.glob("*.ko")], expected, name)
            if len(groups) > 1:
                self.assertEqual((root / "modules").read_text().splitlines(),
                                 ["/" + module for module in extras], name)
            else:
                self.assertFalse((root / "modules").exists())

    def test_guest_disks(self):
        if not logs:
            self.skipTest("Provide serial logs with adjacent lab images")
        parts = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-partitions.py"))
        for log in logs:
            name = summarize(log.read_bytes())["profile"]
            with log.with_name("lab.img").open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                files = {p: data for p, data, _, _ in parts["M"]["Ext4"](mm).walk()}
            self.assertEqual(files["/fstab.default"], b"tmpfs /data tmpfs nosuid,nodev,mode=0771 defaults\n")
            self.assertIn(b"import /vendor/etc/init/hw/init.fiio.common.rc", files["/init.environ.rc"])
            self.assertEqual("/init.rc" in files, name != "ab")
            if name != "ab":
                self.assertIn(b"ro.build.ab_update=false", files["/build.prop"])
                self.assertNotIn(b"exec_start update_verifier_nonencrypted", files["/init.rc"])
                self.assertEqual(b"setprop sys.use_memfd true" in files["/init.rc"],
                                 name in ("memfd", "netfilter", "audio", "virt"))
            self.assertEqual("/vendor_sepolicy.cil" in files, name in ("audio", "virt"))
            if name in ("audio", "virt"):
                frag = Path(__file__).resolve().parents[1] / "scripts/framework-guest/audio.cil"
                self.assertTrue(files["/vendor_sepolicy.cil"].endswith(frag.read_bytes()))
            self.assertEqual("/surfaceflinger.rc" in files, name not in ("ab", "single"))


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
