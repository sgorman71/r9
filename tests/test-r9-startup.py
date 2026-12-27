"""Check M5 property dispatch, system server entry and guest-only audio selection."""
import hashlib
import mmap
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
guest = root / "scripts/framework-guest"
summarize = runpy.run_path(str(guest / "report.py"))["summarize"]
ext4 = runpy.run_path(str(root / "scripts/r9-partitions.py"))["M"]["Ext4"]
captures = [Path(name) for name in sys.argv[1:]]


def files(log):
    with log.with_name("lab.img").open("rb") as disk, mmap.mmap(disk.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        return {path: data for path, data, _, _ in ext4(mm).walk()}


class StartupTests(unittest.TestCase):
    def test_distinguish_fork_entry_and_death(self):
        data = b"""R9LAB profile=framework
R9 LAB enforcing=1
I/Zygote  (  399): System server process 636 has been created
I/SystemServer(  638): Entered the Android system server!
"""
        self.assertFalse(summarize(data)["observed"]["matched_system_server_entry"])
        result = summarize(data + b"""I/SystemServer(  636): Entered the Android system server!
E/Zygote  (  399): Exit zygote because system server (pid 636) has terminated
""")
        self.assertTrue(result["observed"]["matched_system_server_entry"])
        self.assertEqual(result["system_server_terminations"], ["636"])
        self.assertFalse(result["observed"]["boot_completed"])

    def test_negative_display_control(self):
        data = b"""R9LAB profile=nodisplay
R9 LAB enforcing=1
I/R9Display(  909): SurfaceFlinger registration 0
0 SurfaceFlinger: [android.ui.ISurfaceComposer]
I/AudioHwDevice(  300): openOutputStream(), HAL returned sampleRate 48000, status -19
"""
        result = summarize(data)
        self.assertTrue(result["display_control"])
        self.assertEqual(result["output_statuses"], {"-19": 1})
        self.assertFalse(result["observed"]["boot_completed"])

    def test_display_wait_is_not_boot(self):
        data = b"""R9LAB profile=composition
R9 LAB enforcing=1
D/SystemServerTiming( 1165): OnBootPhase_100
D/SystemServerTiming( 1165): OnBootPhase_100_com.android.server.lights.LightsService
I/R9Display( 533): headless metadata 34
I/R9Display( 533): unsupported transaction 2
E/AndroidRuntime( 1165): java.lang.RuntimeException: Failed to initialize display event receiver.  status=-19
"""
        report = summarize(data)
        self.assertEqual(report["boot_phases"], [100])
        self.assertEqual(report["display_event_errors"], {"-19": 1})
        self.assertEqual(report["display_metadata"], {"34": 1})
        self.assertEqual(report["unsupported_display_calls"], {"2": 1})
        self.assertFalse(report["observed"]["boot_completed"])

    def test_receiver_and_boot_are_independent(self):
        data = b"""R9LAB profile=virtual
R9 LAB enforcing=1
I/R9Display( 102): sent hotplug id=1
I/R9Display( 103): libgui receiver check status=0
[ 22.1] init: Service 'r9eventcheck' (pid 99) exited with status 0
I/Zygote( 400): System server process 601 has been created
I/SystemServer( 601): Entered the Android system server!
D/SystemServerTiming( 601): OnBootPhase_100
D/SystemServerTiming( 602): OnBootPhase_200
"""
        result = summarize(data)
        self.assertFalse(result["observed"]["libgui_receiver"])
        self.assertFalse(result["observed"]["past_phase_100"])
        result = summarize(data + b"""[ 24.0] init: Service 'r9eventcheck' (pid 103) exited with status 0
D/SystemServerTiming( 601): OnBootPhase_200
E/AndroidRuntime( 601): java.lang.RuntimeException: Couldn't addTunnelModeEnabledListener
""")
        self.assertTrue(result["observed"]["libgui_receiver"])
        self.assertTrue(result["observed"]["past_phase_100"])
        self.assertEqual(result["tunnel_listener_failure_pids"], ["601"])
        self.assertFalse(result["display_event_errors"])
        self.assertFalse(result["observed"]["boot_completed"])

    def test_tunnel_and_window_evidence(self):
        data = b"""R9LAB profile=virtual
R9 LAB enforcing=1
I/R9Display( 511): tunnel listener added enabled=0
I/R9Display( 511): tunnel listener removed
E/Zygote  ( 601): android.view.Surface$OutOfResourcesException: NO_INIT
I/R9Display( 624): libgui receiver check status=0
I/R9Display( 624): tunnel callback check status=0
[ 24.0] init: Service 'r9eventcheck' (pid 625) exited with status 0
I/Zygote( 400): System server process 601 has been created
I/SystemServer( 601): Entered the Android system server!
D/SystemServerTiming( 601): StartWindowManagerService
D/SystemServerTiming( 601): OnBootPhase_200
D/SystemServerTiming( 601): OnBootPhase_480_com.android.server.Test
D/SystemServerTiming( 602): OnBootPhase_480
"""
        result = summarize(data)
        self.assertEqual(result["surface_init_failure_pids"], ["601"])
        for key in ("window_service", "tunnel_callback", "past_phase_200"):
            self.assertFalse(result["observed"][key])
        result = summarize(data.replace(b"pid 625", b"pid 624") + b"""
I/R9Display( 511): created headless layer id=1
14 window: [android.view.IWindowManager]
D/SystemServerTiming( 601): SetWindowManagerService
D/SystemServerTiming( 601): WindowManagerServiceOnInitReady
D/SystemServerTiming( 601): MakeDisplayReady
D/SystemServerTiming( 601): OnBootPhase_480
""")
        for key in ("window_service", "tunnel_callback", "past_phase_200"):
            self.assertTrue(result["observed"][key])
        self.assertEqual(result["window_ready_pids"], ["601"])
        self.assertEqual(result["headless_layers"], 1)
        self.assertEqual(result["past_phase_200_pids"], ["601"])
        self.assertEqual((result["tunnel_adds"], result["tunnel_removes"]), (1, 1))
        self.assertFalse(result["observed"]["boot_completed"])

    def test_backlight_requires_framework_calls_and_separate_phase_evidence(self):
        data = b"""R9LAB profile=virtual
R9 LAB enforcing=1
I/Zygote( 400): System server process 601 has been created
I/SystemServer( 601): Entered the Android system server!
I/R9Display( 508): backlight support pid=601
I/SystemServiceManager( 601): Starting phase 500
I/R9Display( 508): backlight power pid=601 mode=2 requested=0.000000 effective=0.000000
I/R9Display( 508): backlight brightness pid=602 mode=2 requested=0.500000 effective=0.500000
D/SystemServerTiming( 601): OnBootPhase_500_com.android.server.testharness.TestHarnessModeService
D/SystemServerTiming( 601): MakeWindowManagerServiceReady
D/SystemServerTiming( 601): MakePackageManagerServiceReady
D/SystemServerTiming( 601): OnBootPhase_520_com.android.server.Test
D/SystemServerTiming( 602): OnBootPhase_520
"""
        result = summarize(data)
        self.assertFalse(result["observed"]["virtual_backlight"])
        self.assertFalse(result["observed"]["past_phase_500"])
        data = data.replace(b"pid=602", b"pid=601")
        result = summarize(data)
        self.assertEqual(result["after_phase_500_callback_pids"], ["601"])
        self.assertFalse(result["observed"]["past_phase_500"])
        result = summarize(data + b"""
D/SystemServerTiming( 601): OnBootPhase_520
E/AndroidRuntime( 601):   at android.hardware.light.ILights$Stub$Proxy.setLightState(ILights.java:148)
""")
        self.assertEqual(result["backlight_pids"], ["601"])
        self.assertEqual(result["past_phase_500_pids"], ["601"])
        self.assertEqual(result["backlight_modes"], [2])
        self.assertEqual(result["backlight_levels"], [0.5])
        self.assertEqual(result["lights_failure_pids"], ["601"])
        self.assertFalse(result["observed"]["boot_completed"])

    def test_permission_start_is_guarded_and_one_shot(self):
        # Use only mock dumps and a recorded command. Never invoke Android tools.
        component = "com.android.permissioncontroller/.permission.service.PermissionControllerServiceImpl"
        pending = "Pending ServiceRecord{a u0 " + component + "}"
        held = "OnHold Norm # 1: ProcessRecord{a 0:com.android.permissioncontroller/u0a92}"
        ready = "mProcessesReady=true mSystemReady=true mBooted=false"
        script = (guest / "permission-check.sh").read_text()
        joined = " ".join(line.strip() for line in script.splitlines() if line and not line.startswith("#"))
        mock = """
checked=
pidof() {
    if [ "$1" = com.android.systemui ]; then [ "$ui" = running ]; else echo "$child"; fi
}
timeout() {
    case "$2:$4" in
        dumpsys:|dumpsys:activities) return 0 ;;
        dumpsys:service) echo "SERVICE $5" ;;
        dumpsys:services) echo "$bind" ;;
        dumpsys:processes) echo "$hold"; echo "$flags" ;;
        cmd:list) echo "$listing" ;;
        cmd:--enable|cmd:--work-source-uid) echo "$*" ;;
        dumpsys:--work-source-uid) echo "getRuntimePermissionsVersion $5" ;;
        cmd:start-activity) echo "$*"; return 1 ;;
        *) exit 99 ;;
    esac
}
ui=$1; bind=$2; hold=$3; flags=$4; child=$5; listing=$6
""" + joined + "\n" + joined
        def run(ui="running", bind=pending, hold=held, flags=ready, child="", listing=""):
            return subprocess.check_output(["sh", "-c", mock, "check", ui, bind, hold, flags, child, listing], text=True)
        self.assertEqual(run().splitlines(), ["R9-PERMISSION held-ready",
                         "45 cmd activity start-activity --user 0 -a android.intent.action.MANAGE_PERMISSIONS -p com.android.permissioncontroller",
                         "R9-PERMISSION start-status=1"])
        sampled = run(child="713")
        self.assertEqual(sampled.count("R9-BIND begin=713"), 2)
        self.assertEqual(sampled.count("R9-BIND end=713"), 2)
        self.assertEqual(sampled.count("SERVICE " + component), 1)
        self.assertNotIn("R9-BIND", run(child="713 714"))
        listing = "package:com.android.permissioncontroller uid:10092"
        tracked = run(child="713", listing=listing)
        self.assertEqual(tracked.count("10 cmd binder_calls_stats --enable"), 1)
        self.assertEqual(tracked.count("10 cmd binder_calls_stats --work-source-uid 10092"), 1)
        self.assertLess(tracked.index("tracking=10092"), tracked.index("start-activity"))
        self.assertEqual(tracked.count("R9-CALLS begin=713 uid=10092"), 2)
        self.assertEqual(tracked.count("getRuntimePermissionsVersion 10092"), 2)
        self.assertEqual(tracked.count("R9-CALLS end=713"), 2)
        for invalid in [listing.replace("10092", "1000"), listing + "0", listing + "\n" + listing,
                        listing.replace("controller", "controller.extra")]:
            self.assertEqual(run(child="713", listing=invalid), sampled)
        self.assertEqual(run(ui="absent"), "")
        self.assertEqual(run(bind=pending.replace("u0 ", "u1 ")), "")
        self.assertEqual(run(bind=""), "")
        self.assertEqual(run(hold=held.replace("0:", "123:")), "")
        self.assertEqual(run(hold=held.replace("u0a", "u1a")), "")
        self.assertEqual(run(flags=ready.replace("true", "false")), "")
        self.assertEqual(run(flags=ready.replace("false", "true")), "")

    def test_permission_binding_and_callback_are_separate(self):
        startup = b"""R9LAB profile=virtual
R9 LAB enforcing=1
I/Zygote( 400): System server process 601 has been created
I/SystemServer( 601): Entered the Android system server!
D/SystemServerTiming( 601): Permission_callback_waiting-0
I/ActivityManager( 601): Start proc 713:com.android.permissioncontroller/u0a82 for activity
I/am_proc_bound( 601): [0,713,com.android.permissioncontroller]
"""
        sample = b"""R9-BIND begin=713
  * ServiceRecord{abc u0 com.android.permissioncontroller/.permission.service.PermissionControllerServiceImpl}
    app=ProcessRecord{def 713:com.android.permissioncontroller/u0a82}
    * IntentBindRecord{ee CREATE}:
      binder=null
      requested=true received=false hasBound=true doRebind=false
      * Client AppBindRecord{123 ProcessRecord{abc 601:system/1000}}
R9-BIND end=713
"""
        published = sample.replace(b"received=false", b"received=true")
        published = published.replace(b"binder=null", b"binder=android.os.BinderProxy@e31b4bb")
        result = summarize(startup + sample + published)
        self.assertEqual(result["permission_service_samples"], [
            dict(server="601", controller="713", requested=True, received=value, has_bound=True, binder_proxy=value)
            for value in (False, True)])
        for old, new in [(b"601:system", b"602:system"), (b"713:", b"714:"), (b"u0 ", b"u1 "),
                         (b"end=713", b"end=714"), (b"ServiceImpl", b"Other")]:
            self.assertFalse(summarize(startup + published.replace(old, new))["permission_service_samples"])
        interrupted = published.replace(b"@e31b4bb", b"@e31b4bbF/DEBUG")
        self.assertIsNone(summarize(startup + interrupted)["permission_service_samples"][0]["binder_proxy"])
        unrelated = published.replace(b"* Client", b"* IntentBindRecord{ff CREATE}:\n      * Client")
        self.assertFalse(summarize(startup + unrelated)["permission_service_samples"])
        sync = b"D/SystemServerTiming( 601): Permission_synchronize_permissions-0\n"
        self.assertFalse(result["permission_sync_after_wait_pids"])
        self.assertFalse(summarize(sync + startup + sync.replace(b"601", b"602"))["permission_sync_after_wait_pids"])
        self.assertEqual(summarize(startup + sync)["permission_sync_after_wait_pids"], ["601"])

    def test_permission_worker_attribution(self):
        trace = b"""R9LAB profile=virtual
R9 LAB enforcing=1
I/Zygote( 400): System server process 601 has been created
I/SystemServer( 601): Entered the Android system server!
I/am_proc_start( 601): [0,713,10092,com.android.permissioncontroller,top-activity,{}]
I/ActivityManager( 601): Start proc 713:com.android.permissioncontroller/u0a92 for activity
I/am_proc_bound( 601): [0,713,com.android.permissioncontroller]
I/RuntimePermissions( 713): observing UserPackageInfoLiveData for 0 in RuntimePermissionsUpgradeController
I/RuntimePermissions( 714): observing PreinstalledUserPackageInfoLiveData for 0 in RuntimePermissionsUpgradeController
"""
        sample = b"""R9-CALLS begin=713 uid=10092
    com.android.permissioncontroller/u0a92,com.android.permissioncontroller/u0a92,pm.Impl#getRuntimePermissionsVersion,false,55,55,100,100,0,92,8,1,1
R9-CALLS end=713
"""
        result = summarize(trace + sample + sample)
        self.assertEqual(result["permission_workers"], [dict(
            server="601", controller="713", uid="10092", observed_sources=["UserPackageInfoLiveData"],
            binder_samples=2, max_call_counts={"pm.Impl#getRuntimePermissionsVersion": 1})])
        self.assertFalse(result["permission_sync_after_wait_pids"])
        later = sample.replace(b",8,1,1", b",8,5,5")
        peak = summarize(trace + sample + later + sample)["permission_workers"][0]
        self.assertEqual(peak["max_call_counts"]["pm.Impl#getRuntimePermissionsVersion"], 5)
        self.assertFalse(summarize(trace.replace(b"bound( 601", b"bound( 602") + sample)["permission_workers"])
        for invalid in [sample.replace(b",8,1,1", b",8,1,1F/DEBUG"), sample.replace(b"end=713", b"end=714"),
                        sample.replace(b"uid=10092", b"uid=10093"),
                        sample.replace(b"u0a92", b"u0a91", 1), sample.replace(b"u0a92,pm", b"u0a91,pm"),
                        b"I/am_proc_died( 601): [0,713,com.android.permissioncontroller]\n" + sample]:
            self.assertFalse(summarize(trace + invalid)["permission_workers"][0]["max_call_counts"])

    def test_permission_worker_capture(self):
        for path in captures:
            config = files(path)["/init.environ.rc"]
            if b"service r9permission " not in config:
                continue
            result = summarize(path.read_bytes())
            with self.subTest(path=path):
                matched = [worker for worker in result["permission_workers"]
                    if worker["server"] in result["permission_wait_pids"]
                    and "UserPackageInfoLiveData" in worker["observed_sources"]
                    and any(call.endswith("#getRuntimePermissionsVersion") for call in worker["max_call_counts"])
                    and any(sample["server"] == worker["server"] and sample["controller"] == worker["controller"]
                            and sample["binder_proxy"] and sample["received"]
                            for sample in result["permission_service_samples"])]
                self.assertTrue(matched)
                if b"timeout_period 3150" in config or b"timeout_period 4600" in config:
                    self.assertTrue(any(
                        worker["server"] in result["permission_sync_after_wait_pids"]
                        and worker["server"] in result["past_phase_550_pids"]
                        and "PreinstalledUserPackageInfoLiveData" in worker["observed_sources"]
                        and any(call.endswith("#setRuntimePermissionsVersion") and count > 0
                                for call, count in worker["max_call_counts"].items())
                        for worker in matched))

    def test_software_keymint_needs_registration_and_consumer(self):
        trace = b"""R9LAB profile=virtual
R9 LAB enforcing=1
init: ... started service 'r9keymint' has pid 329
init: ... started service 'keystore2' has pid 326
I/R9KeyMint( 329): software registration status=0
I/keystore2( 326): Successfully registered Keystore 2.0 service.
I/keystore2( 326): In get_level_zero_key: security_level=r#SOFTWARE, deny_later_strategy=EarlyBootOnly
13 android.system.keystore2.IKeystoreService/default: [android.system.keystore2.IKeystoreService]
"""
        result = summarize(trace)
        self.assertTrue(result["observed"]["software_keymint"])
        self.assertTrue(result["observed"]["keystore_service"])
        self.assertFalse(result["observed"]["boot_completed"])
        for old, new in [(b"status=0", b"status=1"), (b"326): In", b"333): In"),
                         (b"SOFTWARE", b"TRUSTED_ENVIRONMENT"), (b"pid 329", b"pid 328")]:
            self.assertFalse(summarize(trace.replace(old, new))["observed"]["software_keymint"])
        empty = trace.replace(b"[android.system.keystore2.IKeystoreService]", b"[]")
        self.assertFalse(summarize(empty)["observed"]["keystore_service"])

    def test_locksettings_progress_is_ordered(self):
        start = b"""R9LAB profile=virtual
R9 LAB enforcing=1
I/Zygote( 400): System server process 601 has been created
I/SystemServer( 601): Entered the Android system server!
I/SystemServiceManager( 601): Starting phase 600
"""
        initialized = b"I/LockSettingsService( 601): Successfully initialized synthetic password for user 0\n"
        ui = b"D/SystemServerTiming( 601): StartSystemUI\n"
        result = summarize(start + initialized + ui)
        self.assertEqual(result["system_ui_after_locksettings_pids"], ["601"])
        self.assertFalse(result["observed"]["boot_completed"])
        for sample in (start + ui + initialized, start + initialized + ui.replace(b"601", b"602"),
                       start + initialized.replace(b"user 0", b"user 1") + ui, initialized + start + ui):
            self.assertFalse(summarize(sample)["system_ui_after_locksettings_pids"])

    def test_canvas_evidence(self):
        observe = runpy.run_path(str(guest / "report.py"))["canvas_observations"]
        trace = """I/am_proc_bound( 1040): [0,9185,com.android.launcher3]
I/wm_on_resume_called( 9185): [8875620,com.android.launcher3.uioverrides.QuickstepLauncher,RESUME_ACTIVITY,1]
I/R9Canvas( 9185): post app=com.android.launcher3 frame=1 size=1280x720 varied=320
"""
        result = observe(trace, {"1040"})
        self.assertEqual(result["launcher_draw_pids"], ["9185"])
        self.assertFalse(result["launcher_focus_seen"])
        focus = "mCurrentFocus=Window{a35 u0 com.android.launcher3/com.android.launcher3.uioverrides.QuickstepLauncher}"
        self.assertTrue(observe(focus, set())["launcher_focus_seen"])
        for old, new in (("1040", "1041"), ("[0,", "[1,"), ("320", "0"), ("1280", "64"),
                         ("( 9185): post", "( 9186): post"), ("QuickstepLauncher", "FallbackHome"),
                         ("I/R9Canvas", "I/am_proc_died( 1040): [0,9185,com.android.launcher3]\nI/R9Canvas")):
            self.assertFalse(observe(trace.replace(old, new), {"1040"})["launcher_draw_pids"])

    def test_canvas_overlay(self):
        adapt = runpy.run_path(str(guest / "software-graphics.py"))["software_framework"]
        with self.assertRaises(ValueError):
            adapt(b"unrecognized input")
        for path in captures:
            disk = files(path)
            if "/hw/r9canvas.so" not in disk:
                self.assertNotIn("/libjnigraphics.so", disk)
                self.assertNotIn("/framework.jar", disk)
                continue
            with self.subTest(path=path):
                self.assertIn(b"/system/lib64/hw/r9canvas.so\0", disk["/libjnigraphics.so"])
                self.assertIn(b"nativeUnlockCanvasAndPost", disk["/hw/r9canvas.so"])
                self.assertIn(b"service r9screen ", disk["/init.environ.rc"])
                self.assertEqual(hashlib.sha256(disk["/framework.jar"]).hexdigest(),
                                 "a63d777658b94377c38bc4a986f101318f789a597314718c39cca4579c651ba3")

    def test_egl_abort_attribution(self):
        data = b"""R9LAB profile=virtual
R9 LAB enforcing=1
F/DEBUG   ( 9692): Cmdline: com.android.settings[ 3135.822540] init: starting service
F/DEBUG   ( 9711): Cmdline: com.android.bluetooth
F/DEBUG   ( 9692): Abort message: 'Failed to create context, error = EGL_NOT_INITIALIZED'
F/DEBUG   ( 9711): Abort message: 'Cannot start stack'
"""
        result = summarize(data)
        self.assertTrue(result["egl_failure"])
        self.assertEqual(result["egl_context_crashes"], {"com.android.settings": 1})
        self.assertFalse(summarize(data.replace(b"9692): Abort", b"9742): Abort"))["egl_context_crashes"])

    def test_keymint_overlay(self):
        for path in captures:
            disk = files(path)
            if "/keymint.rc" not in disk:
                self.assertNotIn("/hw/r9keymint", disk)
                continue
            with self.subTest(path=path):
                result = summarize(path.read_bytes())
                self.assertIn(result["profile"], ("virtual", "music"))
                self.assertIn(b"service r9keymint /system/lib64/hw/r9keymint", disk["/keymint.rc"])
                self.assertIn(b"libkeymint.so", disk["/hw/r9keymint"])
                self.assertNotIn(b"android.hardware.keymaster", disk["/device.xml"])
                manifest = ET.fromstring(disk["/device.xml"])
                self.assertEqual([hal.findtext("fqname") for hal in manifest.findall("hal")
                                  if hal.findtext("name") == "android.hardware.security.keymint"],
                                 ["IKeyMintDevice/default"])
                self.assertTrue(result["observed"]["software_keymint"])
                self.assertTrue(result["observed"]["keystore_service"])
                self.assertFalse(result["keymaster_misses"])
                self.assertFalse(result["locksettings_keystore_failure_pids"])
                self.assertTrue(set(result["system_ui_after_locksettings_pids"]) &
                                set(result["permission_sync_after_wait_pids"]))

    def test_keystore_failure_requires_matching_server_and_locksettings(self):
        data = b"""R9LAB profile=virtual
R9 LAB enforcing=1
I/Zygote( 400): System server process 601 has been created
I/SystemServer( 601): Entered the Android system server!
E/AndroidRuntime( 601): java.lang.NullPointerException: Attempt to invoke interface method 'android.os.IBinder android.system.keystore2.IKeystoreService.asBinder()' on a null object reference
E/AndroidRuntime( 601):     at com.android.server.locksettings.LockSettingsService.initializeSyntheticPassword(Unknown)
"""
        self.assertEqual(summarize(data)["locksettings_keystore_failure_pids"], ["601"])
        for unrelated in [data.replace(b"601):     at", b"602):     at"),
                          data.replace(b"IKeystoreService", b"Other")]:
            self.assertFalse(summarize(unrelated)["locksettings_keystore_failure_pids"])

    def test_permission_callback_wait_is_not_phase_progress(self):
        data = b"""R9LAB profile=virtual
R9 LAB enforcing=1
I/Zygote( 400): System server process 601 has been created
I/SystemServer( 601): Entered the Android system server!
I/SystemServiceManager( 601): Starting phase 550
D/SystemServerTiming( 601): Permission_callback_waiting-0
I/ActivityManager( 601): Start proc 712:com.android.systemui/u0a81 for service
W/Watchdog( 602):     at com.android.server.policy.PermissionPolicyService.grantOrUpgradeDefaultRuntimePermissionsIfNeeded(Unknown)
D/SystemServerTiming( 602): OnBootPhase_600
"""
        result = summarize(data)
        self.assertEqual(result["permission_wait_pids"], ["601"])
        self.assertFalse(result["permission_controller_pids"])
        self.assertFalse(result["permission_watchdog_pids"])
        self.assertFalse(result["observed"]["past_phase_550"])
        stalled = summarize(data.replace(b"Watchdog( 602", b"Watchdog( 601"))
        self.assertEqual(stalled["permission_watchdog_pids"], ["601"])
        result = summarize(data + b"""
I/ActivityManager( 601): Start proc 713:com.android.permissioncontroller/u0a82 for service
I/am_proc_bound( 601): [0,713,com.android.permissioncontroller]
D/SystemServerTiming( 601): OnBootPhase_600
""")
        self.assertEqual(result["permission_controller_pids"], ["713"])
        self.assertEqual(result["controller_bound_server_pids"], ["601"])
        self.assertEqual(result["past_phase_550_pids"], ["601"])
        self.assertFalse(result["observed"]["boot_completed"])

    def test_persistent_block_requires_guest_disk_and_path(self):
        data = b"""R9LAB profile=virtual
R9 LAB enforcing=1
R9LAB disposable persistent block ready
[ 12.0] R9LAB ro.frp.pst=/dev/block/vda
E/AndroidRuntime( 1217): Caused by: java.lang.IllegalStateException: invalid checksum
"""
        result = summarize(data)
        self.assertTrue(result["observed"]["disposable_block"])
        self.assertEqual(result["block_checksum_failure_pids"], ["1217"])
        for marker in (b"/dev/block/vda", b"disposable persistent block ready"):
            self.assertFalse(summarize(data.replace(marker, b"other"))["observed"]["disposable_block"])

    def test_work_after_display_wait_is_not_a_numbered_phase(self):
        data = b"""R9LAB profile=virtual
R9 LAB enforcing=1
I/Zygote( 400): System server process 601 has been created
I/SystemServer( 601): Entered the Android system server!
D/SystemServerTiming( 601): WaitForDisplay
D/SystemServerTiming( 601): OnBootPhase_100
D/SystemServerTiming( 601): StartPackageManagerService
I/PackageManager( 601): /system/app/Settings changed; collecting certs
16 display: [android.hardware.display.IDisplayManager]
"""
        result = summarize(data)
        self.assertTrue(result["observed"]["display_service"])
        self.assertTrue(result["observed"]["package_scan_after_display_wait"])
        self.assertFalse(result["observed"]["past_phase_100"])
        self.assertFalse(result["observed"]["boot_completed"])
        for marker in (b"WaitForDisplay", b"StartPackageManagerService", b"collecting certs"):
            self.assertFalse(summarize(data.replace(marker, b"unrelated"))
                             ["observed"]["package_scan_after_display_wait"])

    def test_output_evidence_is_scoped(self):
        data = b"""R9LAB profile=direct
R9 LAB enforcing=1
[ 12.4] R9LAB ro.hardware.audio.primary=default
I/AudioFlinger( 526): loadHwModule() Loaded primary audio interface, handle 10
I/AudioFlinger( 526): openOutput() this 0x1, module 10 Device AUDIO_DEVICE_OUT_SPEAKER, @:, SamplingRate 48000, Format 0x000001, Channels 0x3, flags 0x6
I/AudioFlinger( 526): HAL output buffer size 480 frames, normal sink buffer size 960 frames
I/AudioFlinger( 526): AudioFlinger's thread 0x1 tid=686 ready to run
V/APM_AudioPolicyManager( 526): setOutputDevices() AF::createAudioPatch returned 0 patchHandle 12
"""
        self.assertTrue(summarize(data)["observed"]["software_primary_open"])
        for before, after in [(b"module 10", b"module 11"), (b"returned 0", b"returned -1"),
                              (b"526): HAL", b"527): HAL"), (b"=default", b"=sdm660"),
                              (b"ready to run", b"failed")]:
            self.assertFalse(summarize(data.replace(before, after))["observed"]["software_primary_open"])

    def test_pcm_requires_matching_stereo_samples(self):
        evidence = runpy.run_path(str(guest / "report.py"))["pcm_evidence"]
        header = ("I/R9Tap   ( 402): software primary opened\n"
                  "R9PCM stream rate=48000 channels=2 format=1 mmap=0 device=2\n"
                  "R9PCM closed written=48000 read=48000\n"
                  "D/AAudio ( 818): AAudioStream_requestStart(s#1) called\n"
                  "I/R9Tap   ( 402): accepted=1920 bits=16 pcm=")
        stop = "\nD/AudioTrack ( 818): stop(29): called with 48000 frames delivered\n"

        def encode(scale):
            return "".join(f"{(v*scale)&65535:04x}" for i in range(11, 43)
                           for v in ((13*i)%32-16, (7*i+5)%32-16))

        sample = header + encode(512) + stop
        self.assertEqual(evidence(sample), [dict(pid="402", client="818", phase=11, gain=0.5,
                                                bits=16, accepted_bytes=1920, exact=False)])
        self.assertTrue(evidence(header + encode(1024) + stop)[0]["exact"])
        wide = header.replace("1920 bits=16", "2880 bits=24") + re.sub("....", r"\g<0>00", encode(512)) + stop
        self.assertEqual(evidence(wide)[0]["gain"], 0.5)
        self.assertEqual(evidence(wide.replace(stop, "[ 1178.44] init: message" + stop)), evidence(wide))
        self.assertEqual(evidence(wide)[0]["bits"], 24)
        for bad in (wide.replace("bits=24", "bits=16"), sample.replace("402): accepted", "403): accepted"), header + encode(512)[:-1] + stop,
                    sample.replace("mmap=0", "mmap=1"), header + "0"*256 + stop,
                    header + encode(-512) + stop, header + encode(512)[:-4] + "7fff" + stop,
                    sample.replace("818): stop", "819): stop"), header + stop):
            self.assertFalse(evidence(bad))

    def test_extractor_failure_requires_matching_process(self):
        observe = runpy.run_path(str(guest / "report.py"))["music_evidence"]
        trace = ("F/DEBUG  ( 501): pid: 501, tid: 502 >>> media.extractor <<<\n"
                 "F/DEBUG  ( 501): #02 log_sigsys_handler+84\n"
                 "F/DEBUG  ( 501): #05 __has_memfd_support()+604\n")
        self.assertEqual(observe(trace)["extractor_memfd_sigsys_pids"], ["501"])
        self.assertFalse(observe(trace.replace("501): #05", "502): #05"))["extractor_memfd_sigsys_pids"])

    def test_music_separates_reference_and_volume(self):
        observe = runpy.run_path(str(guest / "report.py"))["music_evidence"]
        def packet(scale):
            raw = "".join(f"{(v*scale)&65535:04x}" for i in range(32)
                          for v in ((9*i)%32-16, (5*i+3)%32-16))
            return "I/R9Tap ( 422): accepted=1920 bits=16 pcm=" + raw + "\n"
        start = ("I/R9Tap ( 422): software primary opened\n"
                 "I/R9Music ( 10): volume-request=5\nI/R9Music ( 10): volume-rc=0\n"
                 "I/R9Music ( 10): view=content://media/external_primary/audio/media/1\n")
        high = "I/R9Music ( 10): volume-request=10\nI/R9Music ( 10): volume-rc=0\n"
        result = observe(start + packet(64) + high + packet(128))
        self.assertEqual([(x["volume_request"], x["gain"]) for x in result["samples"]],
                         [(5, 0.0625), (10, 0.125)])
        unchanged = observe(start + high + "I/R9Music ( 10): readback=5\n" + packet(64))
        self.assertEqual(unchanged["samples"][0]["readback"], 5)
        self.assertEqual(unchanged["samples"][0]["volume_request"], 10)
        low_sample = start + "I/R9Music ( 10): readback=5\n" + packet(64)
        higher = high + "I/R9Music ( 10): readback=10\n"
        self.assertTrue(observe(low_sample + higher + packet(128))["wav_gain_step"])
        self.assertFalse(observe(low_sample + higher + packet(64))["wav_gain_step"])
        self.assertFalse(observe(low_sample + higher.replace("readback=10", "readback=5") +
                                 packet(128))["wav_gain_step"])
        self.assertFalse(observe(low_sample + higher + "I/R9Tap ( 501): software primary opened\n" +
                                 packet(128).replace("422", "501"))["wav_gain_step"])
        rejected = observe("Failure [INSTALL_PARSE_FAILED_NO_CERTIFICATES: signed using APK Signature Scheme v2, "
                           "but no such signature was found.]\nR9MUSIC install-rc=1\n")
        self.assertTrue(rejected["missing_v2"])
        self.assertFalse(rejected["process_starts"])
        self.assertFalse(rejected["samples"])
        self.assertFalse(observe(start + "I/R9Music ( 10): reference\n" + packet(64))["samples"])
        self.assertFalse(observe(start + packet(128).replace("422", "999"))["samples"])
        failed = observe(start + high.replace("rc=0", "rc=1") + packet(64))
        self.assertIsNone(failed["samples"][0]["volume_request"])

    def test_guest_inventory(self):
        # Host-only fixtures. No device paths or property service are accessed.
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base / "fiio").mkdir()
            (base / "fiio/sn_num").write_text("fixture")
            (base / "fiio/bn_num").symlink_to("sn_num")
            probe = (guest / "inventory.sh").read_text()
            probe = probe.replace("/vendor/bin/setprop", "echo").replace("/mnt/vendor/persist", folder)
            result = subprocess.check_output(["sh", "-eu", "-c", probe], text=True)
            self.assertEqual(result.splitlines(), [
                "vendor.fiio.check.sn true", "vendor.fiio.check.wifi false",
                "vendor.fiio.check.bt false", "vendor.fiio.check.nb false"])
        script = (guest / "numservice.sh").read_text()
        for value in ("true", "false", "missing", ""):
            wrapper = 'getprop() { echo "$VALUE"; }\nsetprop() { echo "$@"; }\n'
            proc = subprocess.run(["sh", "-c", wrapper + script], env={"VALUE": value},
                                  text=True, capture_output=True)
            if value in ("true", "false"):
                self.assertEqual(proc.returncode, 0)
                self.assertEqual(proc.stdout.splitlines(), [
                    f"pensir.check.file.{key} {value}" for key in ("sn", "wifi", "bt", "nb")])
            else:
                self.assertNotEqual(proc.returncode, 0)
                self.assertFalse(proc.stdout)

    def test_configuration(self):
        if not captures:
            self.skipTest("Supply framework and corrected adapter captures")
        for path in captures:
            profile = summarize(path.read_bytes())["profile"]
            disk = files(path)
            self.assertIn(b"setprop dalvik.vm.usejit false", disk["/init.rc"])
            if profile == "music":
                if "/hw/FiiOMusic.apk" in disk:
                    self.assertEqual(hashlib.sha256(disk["/hw/FiiOMusic.apk"]).hexdigest(),
                                     "3145981e40181a32e4a5377bb4dd8465d329c474514f7286a95dc47ecbb031e3")
                self.assertIn(b"service r9gate /system/lib64/hw/r9gate", disk["/gate.rc"])
                self.assertIn(b"android.hardware.gatekeeper.IGatekeeper/default", disk["/hw/r9gate"])
                self.assertIn(b"IGatekeeper/default", disk["/device.xml"])
                self.assertNotIn(b"@1.0::IGatekeeper/default", disk["/device.xml"])
                self.assertEqual(disk["/hw/music.sh"], (guest / "music.sh").read_bytes())
                self.assertEqual(disk["/hw/r9.wav"][:4], b"RIFF")
                self.assertIn(b"start r9music", disk["/init.environ.rc"])
                self.assertNotIn(b"start r9pcm", disk["/init.environ.rc"])
            if profile in ("pcm", "music"):
                self.assertIn(b"ro.hardware.audio.primary=sdm660", disk["/build.prop"])
                self.assertIn(b"audio.primary.default.so", disk["/pcm-tap.so"])
                self.assertIn(b"AudioStreamTrack R9Tap", disk["/init.environ.rc"])
                self.assertIn((guest / "pcm.cil").read_bytes(), disk["/vendor_sepolicy.cil"])
                self.assertIn(b"AAudioStream_write", disk["/hw/r9pcm"])
            else:
                self.assertIn(b"ro.hardware.audio.primary=default", disk["/build.prop"])
            self.assertTrue(disk["/vendor_sepolicy.cil"].endswith((guest / "framework.cil").read_bytes()))
            plat = disk["/plat_property_contexts"]
            names = re.findall(rb"^([\w.]+) u:object_r:r9_trigger_prop:s0 exact string$", plat, re.M)
            self.assertEqual(len(set(names)), 15)
            self.assertEqual(plat.count(b":r9_check_prop:s0 exact bool"), 4)
            self.assertEqual(disk["/vendor_property_contexts"].count(b":r9_inventory_prop:s0 exact bool"), 4)
            self.assertNotIn(b"persist.sys.useradb", disk["/numservice.sh"])
            self.assertNotIn(b"usb.config", disk["/numservice.sh"])
            self.assertEqual("/display" in disk, profile == "nodisplay")
            self.assertEqual("/composition" in disk, profile == "composition")
            self.assertEqual("/virtual" in disk, profile in ("virtual", "pcm", "music"))
            if profile == "virtual":
                self.assertIn(b"R9_DISPLAY_PROBE", disk["/surfaceflinger.rc"])
                self.assertIn(b"android.gui.IDisplayEventConnection", disk["/virtual"])
            if profile == "composition":
                self.assertIn(b"dalvik.vm.extra-opts -Xint", disk["/init.environ.rc"])
                self.assertIn(b"headless metadata", disk["/composition"])
            if profile == "framework":
                self.assertNotIn("/libaudiohal@6.0.so", disk)
                continue
            self.assertNotIn(b"LD_PRELOAD", disk["/audioserver.rc"])
            self.assertIn("/hw/android.hidl.memory@1.0-impl.so", disk)
            self.assertEqual(hashlib.sha256(disk["/hw/r9.so"]).hexdigest(),
                             "5c9908fd2590b901b62eba6f4855f58a61877c3b1f487508b499c5e5ec166e23")
            with tempfile.TemporaryDirectory(dir=path.parent) as d:
                adapter = Path(d) / "adapter.so"
                adapter.write_bytes(disk["/libaudiohal@6.0.so"])
                dynamic = subprocess.check_output(["readelf", "-d", adapter])
                self.assertIn(b"[/system/lib64/hw/r9.so]", dynamic)
                self.assertNotIn(b"[android.hardware.audio@6.0.so]", dynamic)

    def test_framework(self):
        if not captures:
            self.skipTest("Supply guest captures")
        for path in captures:
            result = summarize(path.read_bytes())
            with self.subTest(profile=result["profile"]):
                for key in ("selinux_policy_loaded", "vndk31_mounted", "zygote_preload_end",
                            "matched_system_server_entry", "fiio_stop_dispatched", "numservice"):
                    self.assertTrue(result["observed"][key], key)
                self.assertFalse(result["rejected_fiio_triggers"])
                self.assertEqual(result["last_properties"]["dalvik.vm.usejit"], "false")
                if result["profile"] == "music":
                    music = result["music"]
                    self.assertIn(1000, result["boot_phases"])
                    self.assertTrue(music["gate_registered"])
                    self.assertFalse(result["gatekeeper_unavailable_pids"])
                    self.assertFalse(result["gatekeeper_misses"])
                    self.assertFalse(music["gatekeeper_setup_crash"])
                    self.assertFalse(music["create_track_timeout"])
                    self.assertTrue(music["reference_gain_step"])
                    if "/hw/FiiOMusic.apk" in files(path):
                        self.assertIn("0", music["install_results"])
                        self.assertTrue(music["process_starts"])
                        self.assertTrue(music["splash_displayed"])
                        self.assertTrue(any(domain.startswith("u:r:untrusted_app:s0")
                                            for domain in music["app_domains"]))
                if result["profile"] == "composition":
                    self.assertIn(100, result["boot_phases"])
                    self.assertGreater(result["display_metadata"]["34"], 0)
                    self.assertFalse(result["display_constructor_failure"])
                    self.assertGreaterEqual(len(result["socket_listeners"]), 2)
                if result["profile"] == "virtual":
                    disk = files(path)
                    binary = disk["/virtual"]
                    if b"backlight support pid=" in binary:
                        self.assertFalse(result["lights_failure_pids"])
                        self.assertIn(2, result["backlight_modes"])
                        self.assertTrue(any(0 < v <= 1 for v in result["backlight_levels"]))
                        self.assertTrue(set(result["backlight_pids"]) & set(result["window_ready_pids"]))
                    if b"android.intent.action.MANAGE_PERMISSIONS" in disk["/init.environ.rc"]:
                        self.assertTrue(result["permission_hold_observed"])
                        self.assertEqual(result["permission_start_statuses"], ["0"])
                        self.assertTrue(set(result["controller_bound_server_pids"]) &
                                        set(result["permission_wait_pids"]))
                    if b"R9-BIND begin=" in disk["/init.environ.rc"]:
                        self.assertTrue(any(sample["server"] in result["permission_wait_pids"]
                                            and sample["requested"] and sample["received"]
                                            and sample["has_bound"] and sample["binder_proxy"]
                                            for sample in result["permission_service_samples"]))
                    if "/boot.xml" in disk:
                        for xml in ("/device.xml", "/boot.xml"):
                            root_node = ET.fromstring(disk[xml])
                            self.assertEqual(root_node.get("type"), "device")
                            self.assertNotIn(b"android.hardware.boot", disk[xml])
                        self.assertIn(b"    disabled\n    class early_hal", disk["/boot.rc"])
                        self.assertNotIn("vendor.boot-hal-1-1", result["starts"])
                        self.assertNotIn(b"ctl.interface_start for 'android.hardware.boot@", path.read_bytes())
                        self.assertTrue(set(result["past_phase_500_pids"]) &
                                        set(result["after_phase_500_callback_pids"]))
                    if b"ro.frp.pst=/dev/block/vda" in disk["/build.prop"]:
                        self.assertIn(b"backlight support pid=", binary)
                        self.assertIn(b"/dev/block/vda u:object_r:frp_block_device:s0",
                                      disk["/vendor_file_contexts"])
                        self.assertIn(b"/dev/block/vda 0600 system system", disk["/ueventd.rc"])
                        self.assertIn(b"brw------- 1 system system u:object_r:frp_block_device:s0", path.read_bytes())
                        self.assertEqual(path.with_name("persistent.raw").read_bytes(), bytes(1048576))
                        self.assertTrue(result["observed"]["disposable_block"])
                        self.assertFalse(result["block_checksum_failure_pids"])
                        self.assertTrue(set(result["after_phase_500_callback_pids"]) &
                                        set(result["backlight_pids"]) &
                                        set(result["window_ready_pids"]))
                    if b"ro.hw_timeout_multiplier=" in disk["/build.prop"]:
                        multiplier = ("32" if b"timeout_period 4600" in disk["/init.environ.rc"] else
                                      "20" if b"timeout_period 3150" in disk["/init.environ.rc"] else "10")
                        self.assertIn(b"ro.hw_timeout_multiplier=" + multiplier.encode() + b"\n", disk["/build.prop"])
                        self.assertIn(b"android.gui.ITunnelModeEnabledListener", binary)
                        self.assertIn(b"android.gui.ISurfaceComposerClient", binary)
                        self.assertEqual(result["last_properties"]["ro.hw_timeout_multiplier"], multiplier)
                        self.assertEqual(result["last_properties"]["pm.dexopt.first-boot"], "verify")
                        self.assertTrue(set(result["past_phase_200_pids"]) &
                                        set(result["window_ready_pids"]) &
                                        set(result["package_manager_start_pids"]))
                    if b"android.gui.ITunnelModeEnabledListener" in binary:
                        self.assertTrue(result["observed"]["tunnel_callback"])
                        self.assertFalse(result["tunnel_listener_failure_pids"])
                        self.assertGreaterEqual(result["tunnel_adds"], 2)
                        self.assertGreaterEqual(result["tunnel_removes"], 1)
                    if b"android.gui.ISurfaceComposerClient" in binary:
                        self.assertTrue(result["observed"]["window_service"])
                        self.assertFalse(result["surface_init_failure_pids"])
                        self.assertGreater(result["headless_layers"], 0)
                        self.assertTrue(set(result["window_ready_pids"]) &
                                        set(result["package_manager_start_pids"]))
                    self.assertTrue(result["observed"]["libgui_receiver"])
                    self.assertGreaterEqual(result["received_events"]["hotplug"], 1)
                    self.assertGreaterEqual(result["received_events"]["vsync"], 3)
                    self.assertFalse(result["display_event_errors"])
                    self.assertFalse(result["display_constructor_failure"])
                    self.assertTrue(result["observed"]["display_service"])
                    self.assertTrue(result["observed"]["package_scan_after_display_wait"])
                    self.assertTrue(set(result["past_phase_100_pids"]) &
                                    set(result["package_manager_start_pids"]))
                    for request in ("2", "6", "7", "12", "13", "47"):
                        self.assertGreater(result["display_requests"][request], 0, request)
                if result["profile"] == "pcm":
                    self.assertFalse(result["observed"]["pcm_queue_error"])
                    self.assertTrue(result["observed"]["pcm_delivery"])
                    self.assertTrue(result["observed"]["pcm_client_closed"])
                if result["profile"] in ("direct", "nodisplay", "composition", "pcm", "virtual"):
                    self.assertEqual(result["audio_adapter_errors"], 0)
                    self.assertEqual(result["audio_rpc_errors"], 0)
                    self.assertTrue(result["observed"]["software_primary_open"])
                for key in ("sn", "wifi", "nb", "bt"):
                    self.assertEqual(result["last_properties"]["pensir.check.file." + key], "false")


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
