"""Create a small separate read-only guest configuration disk for QEMU virt."""
from pathlib import Path
import hashlib
import mmap
import re
import runpy
import sys
import struct
import tempfile
import subprocess

P = runpy.run_path(str(Path(__file__).resolve().parents[1] / "r9-partitions.py"))
parts, tools = map(Path, sys.argv[1:3])
music = sys.argv[3] == "music"
libc_path = Path(sys.argv[4]) / "apex/com.android.runtime/lib64/bionic/libc.so" if music else Path(sys.argv[4])
pcm = music or sys.argv[3] == "pcm"
virtual = pcm or sys.argv[3] == "virtual"
canvas_probe = music or virtual and sys.argv[5:] == ["--canvas-probe"]
keymint_probe = canvas_probe or (virtual and sys.argv[5:] == ["--keymint-probe"])
permission_probe = keymint_probe or (virtual and sys.argv[5:] == ["--permission-probe"])
composition = virtual or sys.argv[3] == "composition"
display = composition or sys.argv[3] == "nodisplay"
direct = display or sys.argv[3] == "direct"
framework = direct or sys.argv[3] == "framework"
profile = "virt" if framework else sys.argv[3]
events = ("servicemanager.ready", "hwservicemanager.ready", "apexd.status",
          "ro.crypto.state", "sys.use_memfd", "odsign.verification.done", "init.svc.zygote",
          "init.svc.zygote_secondary", "init.svc.surfaceflinger", "init.svc.audioserver",
          "init.svc.vendor.audio-hal", "init.svc.fiio_init_service", "init.svc.r9_factory_probe",
          "sys.boot_completed", "sys.bootanimation.exit")
actions = """
import /vendor/etc/init/hw/init.fiio.common.rc

on fs
    mount_all /vendor/etc/fstab.default

on post-fs-data
    start r9watch
    start r9checks

service r9watch /system/bin/sh -c "exec /system/bin/logcat -v brief -b main -b system -b crash -s Zygote AndroidRuntime SystemServer ActivityManager ashmem libcutils FMQ libfmq AudioHAL PackageManager SurfaceFlinger AudioFlinger AudioPolicyManager AudioSystem netd Netd libcutils:E libprocessgroup:E linker:E libc:F DEBUG:F art:E zygote64:E zygote:E"
    user shell
    group shell log readproc
    seclabel u:r:shell:s0
    console console
    disabled
    oneshot

service r9checks /system/bin/sh -c "for delay in 20 30 30 30; do sleep $$delay; echo R9CHECK-START; getenforce; getprop ro.build.version.sdk; getprop ro.vndk.version; getprop init.svc.zygote; getprop sys.boot_completed; ps -A | grep -E 'system_server|zygote|surfaceflinger|audioserver'; timeout 12 service list | grep -E 'Found [0-9]+ services|[[:space:]](vold|SurfaceFlinger|media.audio_flinger|media.audio_policy|activity|package|window|display|power|sensorservice|android.security.maintenance):'; echo R9CHECK-END; done"
    user shell
    group shell log readproc
    seclabel u:r:shell:s0
    console console
    disabled
    oneshot
"""
if framework:
    events += ("dalvik.vm.usejit", "ro.hardware.audio.primary", "init.svc.numservice")
    events += tuple("pensir.check.file." + key for key in ("sn", "wifi", "bt", "nb"))
    if virtual:
        events += ("ro.hw_timeout_multiplier", "pm.dexopt.first-boot", "ro.frp.pst")
        actions = actions.replace("echo R9CHECK-START;", "echo R9CHECK-START; ls -lZ /dev/block/vda;")
        filters = " -s "
        if permission_probe:
            # Android init consumes one layer of quoting before passing -c to sh.
            check = Path(__file__).with_name("permission-check.sh").read_text()
            check = " ".join(line.strip() for line in check.splitlines() if line and not line.startswith("#"))
            if '"' in check or "\\" in check:
                raise ValueError("Unsupported init quoting in guest check")
            check = check.replace("$", "$$")
            # Keep service inventory timeouts out of the launch path.
            actions = actions.replace("    start r9checks", "    start r9checks\n    start r9permission")
            actions += f"""
service r9permission /system/bin/sh -c "while sleep 5; do {check}; if [ x$$checked = x1 ]; then sleep 30; fi; done"
    user shell
    group shell log readproc
    seclabel u:r:shell:s0
    console console
    disabled
    oneshot
    timeout_period 3150
"""
            actions = actions.replace("system_server|zygote", "permissioncontr|systemui|system_server|zygote")
            filters = (" -b events -s am_proc_start am_proc_bound am_proc_died am_kill am_crash "
                       "am_anr am_process_start_timeout PermissionControllerManager PermissionControllerService "
                       "PermissionControllerServiceImpl RuntimePermissions RuntimePermissionsUpgradeController "
                       "BinderCallsStats ServiceConnector ActivityThread ActivityTaskManager "
                       "PermissionController PackageManagerService AndroidFuture UserController ")
        if keymint_probe:
            filters += "R9KeyMint keystore2 Keystore2 KeyStore2 KeyMint LockSettingsService gatekeeperd "
            events += ("init.svc.keystore2", "init.svc.r9keymint", "init.svc.gatekeeperd")
            actions = actions.replace("android.security.maintenance", "android.security.maintenance|"
                                      "android.system.keystore2.IKeystoreService/default|"
                                      "android.hardware.security.keymint.IKeyMintDevice/default")
        if canvas_probe:
            actions = actions.replace("timeout_period 3150", "timeout_period 4600")
            actions += """
on property:sys.boot_completed=1
    start r9screen

service r9screen /system/bin/sh -c "cmd battery set ac 1 && svc power stayon true && echo R9-SCREEN stayon; settings put system screen_off_timeout 3600000 && echo R9-SCREEN timeout-set; input keyevent KEYCODE_WAKEUP; echo R9-SCREEN wake=$$?; sleep 220; input keyevent KEYCODE_WAKEUP; echo R9-SCREEN late-wake=$$?"
    user shell
    group shell
    seclabel u:r:shell:s0
    console console
    disabled
    oneshot
    timeout_period 480
"""
            filters += "PowerManagerService DisplayPowerController BatteryService R9Canvas R9Frame wm_activity_launch_time wm_boot_animation_done wm_on_resume_called "
            actions = actions.replace("echo R9CHECK-END;", (
                "if [ x$$(getprop sys.boot_completed) = x1 ]; then "
                "timeout 12 dumpsys power | grep -E 'mStayOn=|mIsPowered=|mWakefulness=|mScreenOffTimeoutSetting='; "
                "timeout 15 dumpsys window displays | grep -E 'mCurrentFocus=|mFocusedApp='; "
                "timeout 15 dumpsys activity activities | grep -E 'mResumedActivity|topResumedActivity'; "
                "timeout 15 dumpsys activity users | grep 'User #0:'; fi; echo R9CHECK-END;"))
        actions = actions.replace(" -s Zygote", filters +
                                  "vold Vold BootControlClient UserManagerService PermissionManager PermissionPolicyService "
                                  "DefaultPermGrantPolicy StorageManagerService PackageInstallerSession "
                                  "PersistentDataBlockService TestHarnessModeService artd ArtService dex2oat dex2oat64 Zygote")
    delays = "20" + " 30" * (175 if canvas_probe else 105 if permission_probe else 77 if virtual else 8)
    actions = actions.replace("20 30 30 30", delays)
    actions = actions.replace(" Zygote AndroidRuntime", " R9Display WindowManager Watchdog Zygote ZygoteProcess SystemServerTiming AndroidRuntime "
                              "DisplayManagerService SystemServiceManager SurfaceControl Process System.err "
                              "DeviceHAL DevicesFactoryHAL AudioHwDevice FactoryHal "
                              "APM_AudioPolicyManager AudioPolicyService StreamHAL StreamOutHAL "
                              "StreamHalHidl DeviceHalHidl AudioFlinger AudioHALDevice")
    if display:
        events += ("dalvik.vm.extra-opts",)
        actions = actions.replace("on fs\n", "on early-init\n    setprop dalvik.vm.extra-opts -Xint\n\non fs\n")
    # Exercise the original stop action without starting logging.
    actions += "\non post-fs-data\n    setprop fiio.output.logs 0\n"
if pcm:
    if actions.count(" R9Display WindowManager") != 1:
        raise ValueError("Cannot attach playback log filters")
    actions = actions.replace(" R9Display WindowManager",
                              " AAudio AudioTrack AudioStreamTrack R9Tap R9Display WindowManager")
    if music:
        actions = actions.replace(" AAudio AudioTrack", " R9Gate R9Music MediaProvider MediaPlayerService AudioService AAudio AudioTrack")
        actions += """
on property:sys.boot_completed=1
    start r9music

service r9music /system/bin/sh /system/lib64/hw/music.sh
    user shell
    group shell log readproc audio sdcard_rw
    seclabel u:r:shell:s0
    console console
    disabled
    oneshot
"""
    else:
        actions += """
on property:init.svc.audioserver=running
    start r9pcm

service r9pcm /system/bin/sh -c "until service check media.audio_policy | grep -q '^Service media.audio_policy: found'; do sleep 20; done; /system/lib64/hw/r9pcm; until service check audio | grep -q '^Service audio: found'; do sleep 20; done; sleep 15; exec /system/lib64/hw/r9pcm"
    user shell
    group shell audio
    seclabel u:r:shell:s0
    console console
    disabled
    oneshot
    timeout_period 1750
"""
for name in events:
    actions += f'\non property:{name}=*\n    write /dev/kmsg "R9LAB {name}=${{{name}}}"\n'


def source(part, name):
    with (parts / (part + ".img")).open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        fs = P["M"]["Ext4"](mm)
        for key, meta, inode in P["entries"](fs):
            if key == name:
                return meta, fs.content(inode)
    raise ValueError(name)


def display_control(add):
    here = Path(__file__).parent
    with tempfile.TemporaryDirectory(dir=".") as directory:
        root = Path(directory)
        libs = []
        for name in ("libbinder_ndk.so", "liblog.so"):
            library = root / name
            library.write_bytes(source("system", "/system/lib64/" + name)[1])
            libs.append(library)
        flags = []
        if composition:
            gui = source("system", "/system/lib64/libgui.so")[1]
            if hashlib.sha256(gui).hexdigest() != "5082485c81332d057f6c445fd932715e7278b8290843c721f8eaae982688843d":
                raise ValueError("Unexpected display interface")
            flags.append("-DR9_COMPOSITION")
        if virtual:
            flags.append("-DR9_VIRTUAL")
            if canvas_probe:
                flags.append("-DR9_CANVAS")
            binder = root / "libbinder.so"
            binder.write_bytes(source("system", "/system/lib64/libbinder.so")[1])
            libc = Path(sys.argv[4])
            if pcm:
                libc = libc / "apex/com.android.runtime/lib64/bionic/libc.so"
            if hashlib.sha256(libc.read_bytes()).hexdigest() != "711c6ebf1330f991d45eccd2c5b44b02eaa04ea5b2590bec08c7ed97c0ab3785":
                raise ValueError("Unexpected Android 14 libc")
            libgui = root / "libgui.so"
            libgui.write_bytes(gui)
            libs.extend([binder, libgui, libc])
        binary = root / "display"
        subprocess.run([tools / "usr/bin/clang-19", "--target=aarch64-linux-android34",
                        "-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-nostdlib",
                        "-fuse-ld=lld-19", "-fPIE", "-pie",
                        "-Wl,--dynamic-linker=/apex/com.android.runtime/bin/linker64",
                        *flags, here / "display.c", *libs, "-o", binary], check=True)
        name = "/virtual" if virtual else "/composition" if composition else "/display"
        add(name, source("system", "/system/bin/surfaceflinger")[0], binary.read_bytes())


def audio_adapter(add):
    # Direct path in the GSI adapter's single DT_NEEDED string. Keep the
    # platform-wide client, libbinder and the R9 transaction map unchanged.
    meta, adapter = source("system", "/system/lib64/libaudiohal@6.0.so")
    old = b"android.hardware.audio@6.0.so\0"
    path = b"/system/lib64/hw/r9.so\0"
    if (hashlib.sha256(adapter).hexdigest() != "c7be8a4becd1270098c327525220cb2be5e61aaa12d6f51340f2e9afb379250e"
            or adapter.count(old) != 1 or adapter.index(old) != 20330):
        raise ValueError("Unexpected Android 14 audio adapter")
    add("/libaudiohal@6.0.so", meta, adapter.replace(old, path.ljust(len(old), b"\0")))
    meta, client = source("system", "/system/lib64/r9/android.hardware.audio@6.0.so")
    if hashlib.sha256(client).hexdigest() != "5c9908fd2590b901b62eba6f4855f58a61877c3b1f487508b499c5e5ec166e23":
        raise ValueError("Unexpected M4 client")
    # Reproduce the pinned GSI hw directory and its sole existing module.
    add("/hw", source("system", "/system/lib64/hw")[0])
    module = "/hw/android.hidl.memory@1.0-impl.so"
    add(module, *source("system", "/system/lib64" + module))
    add("/hw/r9.so", meta, client)
    meta, rc = source("system", "/system/etc/init/audioserver.rc")
    preload = b"    setenv LD_PRELOAD /system/lib64/r9/android.hardware.audio@6.0.so\n"
    if rc.count(preload) != 1:
        raise ValueError("Unexpected audioserver configuration")
    add("/audioserver.rc", meta, rc.replace(preload, b""))


def pcm_control(add):
    runtime = Path(sys.argv[4])
    manifest = Path(__file__).resolve().parents[1] / "audio-guest/runtime.sha256"
    hashes = {line.split()[1]: line.split()[0] for line in manifest.read_text().splitlines()}

    def pinned(name):
        path = runtime / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != hashes[name]:
            raise ValueError(name)
        return path

    meta, stub = source("vendor", "/lib/hw/audio.primary.default.so")
    if hashlib.sha256(stub).hexdigest() != "ab62e3a370ae2b2e5c2d46a9eb9fc06fc1b933569c62a7be2b7b694283fa58e5":
        raise ValueError("Unexpected software audio HAL")
    _, aaudio = source("system", "/system/lib64/libaaudio.so")
    if hashlib.sha256(aaudio).hexdigest() != "92418837c8f2b72be87c37b95628138d3aca66d5d1a468058d1989b53d0b291c":
        raise ValueError("Unexpected AAudio runtime")
    with tempfile.TemporaryDirectory(dir=".") as temp:
        root = Path(temp)
        lib = root / "libaaudio.so"
        lib.write_bytes(aaudio)
        cc = [tools / "usr/bin/clang-19", "-Wall", "-Wextra", "-Werror", "-O2",
              "-ffreestanding", "-nostdlib", "-fuse-ld=lld-19"]
        subprocess.run([*cc, "--target=armv7a-linux-android31", "-shared", "-fPIC", "-Wl,-z,defs",
                        *(["-DR9_MUSIC"] if music else []),
                        Path(__file__).with_name("pcm-tap.c"), pinned("system/lib/liblog.so"),
                        pinned("apex/com.android.runtime/lib/bionic/libdl.so"), "-o", root / "tap"], check=True)
        add("/pcm-tap.so", meta, (root / "tap").read_bytes())
        subprocess.run([*cc, "--target=aarch64-linux-android34", "-fPIE", "-pie",
                        "-Wl,--dynamic-linker=/apex/com.android.runtime/bin/linker64",
                        Path(__file__).with_name("pcm-client.c"), lib,
                        pinned("apex/com.android.runtime/lib64/bionic/libc.so"), "-o", root / "client"], check=True)
        add("/hw/r9pcm", source("system", "/system/bin/toybox")[0], (root / "client").read_bytes())


def music_files(add):
    import io
    import wave
    apk = Path(sys.argv[5]).read_bytes() if len(sys.argv) > 5 else None
    # Official M/R/S 3.3.6. Leave signature verification to Android at install.
    if apk is not None and hashlib.sha256(apk).hexdigest() != "3145981e40181a32e4a5377bb4dd8465d329c474514f7286a95dc47ecbb031e3":
        raise ValueError("Unexpected FiiO Music package")
    meta = (0o100644, 0, 0, {"selinux": b"u:object_r:system_file:s0\0"})
    if apk is not None:
        add("/hw/FiiOMusic.apk", meta, apk)
    add("/hw/music.sh", meta, Path(__file__).with_name("music.sh").read_bytes())
    # Independent left/right counters, distinct from the native control.
    period = b"".join(struct.pack("<hh", (i*9 % 32 - 16)*1024, ((i*5+3) % 32 - 16)*1024)
                      for i in range(32))
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((2, 2, 48000, 0, "NONE", ""))
        wav.writeframes(period * (48000*120//32))
    add("/hw/r9.wav", meta, data.getvalue())


def fiio(add):
    here = Path(__file__).parent
    _, rc = source("vendor", "/etc/init/hw/init.fiio.common.rc")
    names = re.findall(rb"^on property:((?:fiio[.]|persist[.](?:gesture|fiio)[.])[\w.]+)=", rc, re.M)
    if len(names) != 21 or len(set(names)) != 15:
        raise ValueError("Unexpected FiiO triggers")
    meta, plat = source("system", "/system/etc/selinux/plat_property_contexts")
    plat += b"\n" + b"".join(n + b" u:object_r:r9_trigger_prop:s0 exact string\n" for n in sorted(set(names)))
    vmeta, vendor = source("vendor", "/etc/selinux/vendor_property_contexts")
    vendor += b"\n"
    for key in (b"sn", b"wifi", b"bt", b"nb"):
        plat += b"pensir.check.file." + key + b" u:object_r:r9_check_prop:s0 exact bool\n"
        vendor += b"vendor.fiio.check." + key + b" u:object_r:r9_inventory_prop:s0 exact bool\n"
    add("/plat_property_contexts", meta, plat)
    add("/vendor_property_contexts", vmeta, vendor)
    meta, probe = source("vendor", "/bin/r9-factory-probe")
    add("/r9-factory-probe", meta, probe + b"\n" + (here / "inventory.sh").read_bytes())
    meta, _ = source("system", "/system/bin/numservice.sh")
    add("/numservice.sh", meta, (here / "numservice.sh").read_bytes())


def software_keymint(add):
    # Use only the reference software device from the read-only M4 GSI.
    with tempfile.TemporaryDirectory(dir=".") as directory:
        root = Path(directory)
        libs = []
        for name in ("libkeymint.so", "libbinder_ndk.so", "liblog.so"):
            library = root / name
            library.write_bytes(source("system", "/system/lib64/" + name)[1])
            libs.append(library)
        if hashlib.sha256(libs[0].read_bytes()).hexdigest() != "a55ade7ffacb4db96f015fe7cd2266ff1ae679dfad1cba049796da14c132c8fc":
            raise ValueError("Unexpected software KeyMint ABI")
        binary = root / "keymint"
        subprocess.run([tools / "usr/bin/clang-19", "--target=aarch64-linux-android34",
                        "-std=c++17", "-fno-exceptions", "-fno-rtti", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-ffreestanding", "-nostdlib", "-fuse-ld=lld-19", "-fPIE", "-pie",
                        "-Wl,--dynamic-linker=/apex/com.android.runtime/bin/linker64",
                        Path(__file__).with_name("keymint.cpp"), *libs, libc_path, "-o", binary], check=True)
        add("/hw/r9keymint", (0o100755, 0, 0, {"selinux": b"u:object_r:hal_keymint_default_exec:s0\0"}),
            binary.read_bytes())
    meta, _ = source("vendor", "/etc/init/android.hardware.keymaster@4.0-service-qti.rc")
    add("/keymint.rc", meta, b"""service r9keymint /system/lib64/hw/r9keymint
    class early_hal
    user system
    group system
    oneshot
""")


def gatekeeper_endpoint(add):
    # The QTI service waits for absent hardware. Keep the GSI framework daemon.
    with tempfile.TemporaryDirectory(dir=".") as temp:
        root = Path(temp)
        libs = []
        for name in ("libbinder_ndk.so", "liblog.so"):
            library = root / name
            library.write_bytes(source("system", "/system/lib64/" + name)[1])
            libs.append(library)
        binary = root / "gate"
        subprocess.run([tools / "usr/bin/clang-19", "--target=aarch64-linux-android34",
                        "-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-nostdlib",
                        "-fuse-ld=lld-19", "-fPIE", "-pie",
                        "-Wl,--dynamic-linker=/apex/com.android.runtime/bin/linker64",
                        Path(__file__).with_name("gatekeeper.c"), *libs, libc_path, "-o", binary], check=True)
        add("/hw/r9gate", (0o100755, 0, 0, {"selinux": b"u:object_r:hal_gatekeeper_default_exec:s0\0"}),
            binary.read_bytes())
    meta, rc = source("vendor", "/etc/init/android.hardware.gatekeeper@1.0-service-qti.rc")
    if rc.count(b"service gatekeeper-1-0 ") != 1:
        raise ValueError("Unexpected GateKeeper service")
    add("/gate.rc", meta, b"""service r9gate /system/lib64/hw/r9gate
    class early_hal
    user system
    group system
    oneshot
""")


def software_canvas(add):
    meta, framework_jar = source("system", "/system/framework/framework.jar")
    adapt = runpy.run_path(str(Path(__file__).with_name("software-graphics.py")))["software_framework"]
    add("/framework.jar", meta, adapt(framework_jar))
    # The pinned JNI graphics DSO is loaded by ZygoteInit.preloadSharedLibraries.
    # Preserve its public interface and put the CPU adapter ahead of libm
    # (which is now a dependency of the adapter) in this guest only.
    meta, original = source("system", "/system/lib64/libjnigraphics.so")
    if hashlib.sha256(original).hexdigest() != "0f754969ad5d5b86616029fbbce047e1dd2165ed9f96167794815d06164c8f14":
        raise ValueError("Unexpected graphics JNI library")
    data = bytearray(original)
    strings = original[0xea8:0xea8 + 3482]
    path = b"/system/lib64/hw/r9canvas.so\0"
    extended = strings + path
    end = 0x2f80 + len(extended)
    if any(data[0x2f80:end]) or strings[0xd89:0xd91] != b"libm.so\0":
        raise ValueError("Unexpected graphics string table")
    data[0x2f80:end] = extended
    struct.pack_into("<QQ", data, 64 + 56 + 32, end, end)
    # Bionic reads .dynstr via the section headers before mapping PT_LOAD.
    shoff, = struct.unpack_from("<Q", data, 40)
    struct.pack_into("<QQQ", data, shoff + 8 * 64 + 16, 0x2f80, 0x2f80, len(extended))
    for pos in range(0x200b0, 0x202b0, 16):
        tag, value = struct.unpack_from("<QQ", data, pos)
        if tag == 5:  # DT_STRTAB
            struct.pack_into("<Q", data, pos+8, 0x2f80)
        elif tag == 10:  # DT_STRSZ
            struct.pack_into("<Q", data, pos+8, len(extended))
        elif tag == 1 and value == 0xd89:
            struct.pack_into("<Q", data, pos+8, len(strings))
    add("/libjnigraphics.so", meta, bytes(data))
    with tempfile.TemporaryDirectory(dir=".") as directory:
        root = Path(directory)
        libs = []
        for name in ("libhwui.so", "libnativewindow.so", "liblog.so"):
            lib = root / name
            lib.write_bytes(source("system", "/system/lib64/" + name)[1])
            libs.append(lib)
        libc = libc_path
        libm = libc.with_name("libm.so")
        if hashlib.sha256(libm.read_bytes()).hexdigest() != "a01413bf699c7deaa50cf8b8ca7ff1dc5640286851efc63e4ae8a0b70e748eec":
            raise ValueError("Unexpected Android 14 libm")
        binary = root / "r9canvas.so"
        subprocess.run([tools / "usr/bin/clang-19", "--target=aarch64-linux-android34",
                        "-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-nostdlib",
                        "-fuse-ld=lld-19", "-fPIC", "-shared", "-Wl,-z,defs",
                        Path(__file__).with_name("canvas.c"), *libs, libc, libm, "-o", binary], check=True)
        add("/hw/r9canvas.so", meta, binary.read_bytes())


def single_slot_manifest(add):
    # The QEMU disks have no boot slots. Do not advertise a HAL that waits
    # for slot metadata while vold holds its storage lock.
    for path, target, version in (
            ("/etc/vintf/manifest.xml", "/device.xml", b"1.0"),
            ("/etc/vintf/manifest/android.hardware.boot@1.1.xml", "/boot.xml", b"1.1")):
        meta, xml = source("vendor", path)
        blocks = [m for m in re.findall(rb'<hal format="hidl">.*?</hal>', xml, re.S)
                  if b"<name>android.hardware.boot</name>" in m]
        if len(blocks) != 1 or b"@" + version + b"::IBootControl/default" not in blocks[0]:
            raise ValueError("Unexpected boot control manifest")
        xml = xml.replace(blocks[0], b"")
        if keymint_probe and target == "/device.xml":
            masters = [m for m in re.findall(rb'<hal format="hidl">.*?</hal>', xml, re.S)
                       if b"<name>android.hardware.keymaster</name>" in m]
            if len(masters) != 1 or b"@4.0::IKeymasterDevice/default" not in masters[0]:
                raise ValueError("Unexpected Keymaster manifest")
            xml = xml.replace(masters[0], b"""<hal format="aidl">
        <name>android.hardware.security.keymint</name>
        <version>3</version>
        <fqname>IKeyMintDevice/default</fqname>
    </hal>""")
        if music and target == "/device.xml":
            gates = [m for m in re.findall(rb'<hal format="hidl">.*?</hal>', xml, re.S)
                     if b"<name>android.hardware.gatekeeper</name>" in m]
            if len(gates) != 1 or b"@1.0::IGatekeeper/default" not in gates[0]:
                raise ValueError("Unexpected GateKeeper manifest")
            xml = xml.replace(gates[0], b"""<hal format="aidl">
        <name>android.hardware.gatekeeper</name>
        <version>1</version>
        <fqname>IGatekeeper/default</fqname>
    </hal>""")
        add(target, meta, xml)
    meta, rc = source("vendor", "/etc/init/android.hardware.boot@1.1-service.rc")
    if rc.count(b"service vendor.boot-hal-1-1 ") != 1 or rc.count(b"    class early_hal") != 1:
        raise ValueError("Unexpected boot control service")
    add("/boot.rc", meta, rc.replace(b"    class early_hal", b"    disabled\n    class early_hal"))


def populate(add, _):
    meta, data = source("system", "/init.environ.rc")
    add("", (0o40755, 0, 0, meta[3]))
    add("/init.environ.rc", meta, data + actions.encode())
    if profile in ("single", "headless", "memfd", "netfilter", "audio", "virt"):
        # QEMU has one immutable system and no A/B slots or update payload.
        meta, prop = source("vendor", "/build.prop")
        assert prop.count(b"ro.build.ab_update=true") == 1
        if framework:
            prop = prop.replace(b"ro.sf.lcd_density=xhdpi", b"ro.sf.lcd_density=320")
            prop += b"\nro.hardware.audio.primary=sdm660\n" if pcm else b"\nro.hardware.audio.primary=default\n"
        if virtual:
            single_slot_manifest(add)
            original = b"ro.frp.pst=/dev/block/bootdevice/by-name/frp"
            assert prop.count(original) == 1
            prop = prop.replace(original, b"ro.frp.pst=/dev/block/vda")
            attrs, contexts = source("vendor", "/etc/selinux/vendor_file_contexts")
            add("/vendor_file_contexts", attrs, contexts +
                b"\n/dev/block/vda u:object_r:frp_block_device:s0\n")
            attrs, rules = source("system", "/system/etc/ueventd.rc")
            add("/ueventd.rc", attrs, rules + b"\n/dev/block/vda 0600 system system\n")
            # Watchdog.run uses Build.HW_TIMEOUT_MULTIPLIER. Keep the watchdog
            # and first-boot package verification active under software emulation.
            prop += b"\nro.hw_timeout_multiplier=" + (b"32" if canvas_probe else b"20" if permission_probe else b"10") + b"\n"
        add("/build.prop", meta, prop.replace(b"ro.build.ab_update=true", b"ro.build.ab_update=false"))
        meta, rc = source("system", "/system/etc/init/hw/init.rc")
        ab = b"    exec_start update_verifier_nonencrypted\n"
        assert rc.count(ab) == 3
        if profile in ("memfd", "netfilter", "audio", "virt"):
            assert rc.count(b"setprop sys.use_memfd false") == 1
            rc = rc.replace(b"setprop sys.use_memfd false", b"setprop sys.use_memfd true")
        if framework:
            rc = rc.replace(b"setprop sys.use_memfd true",
                            b"setprop sys.use_memfd true\n    setprop dalvik.vm.usejit false")
        add("/init.rc", meta, rc.replace(ab, b""))
    if profile in ("headless", "memfd", "netfilter", "audio", "virt"):
        # Keep unavailable display devices from repeatedly restarting Zygote.
        for part, path in [("system", "/system/etc/init/surfaceflinger.rc"),
                           ("vendor", "/etc/init/android.hardware.graphics.composer@2.1-service.rc"),
                           ("vendor", "/etc/init/vendor.qti.hardware.display.allocator-service.rc")]:
            meta, rc = source(part, path)
            assert rc.startswith(b"service ") and rc.count(b"    class ") == 1
            if display and part == "system":
                rc = b"service r9display /system/bin/surfaceflinger\n    class core\n    user system\n    oneshot\n"
                if virtual:
                    rc += (b"\nservice r9eventcheck /system/bin/surfaceflinger\n    class main\n"
                           b"    user system\n    setenv R9_DISPLAY_PROBE 1\n    oneshot\n    timeout_period 35\n")
            else:
                rc = rc.replace(b"    class ", b"    disabled\n    class ")
            add("/" + Path(path).name, meta, rc)
    if profile in ("audio", "virt"):
        meta, policy = source("vendor", "/etc/selinux/vendor_sepolicy.cil")
        extra = Path(__file__).with_name("audio.cil").read_bytes()
        if framework:
            fiio(add)
            if direct:
                audio_adapter(add)
                if pcm:
                    pcm_control(add)
                    if music:
                        gatekeeper_endpoint(add)
                        music_files(add)
                    extra += Path(__file__).with_name("pcm.cil").read_bytes()
            if display:
                display_control(add)
            if keymint_probe:
                software_keymint(add)
            if canvas_probe:
                software_canvas(add)
            extra += Path(__file__).with_name("framework.cil").read_bytes()
        add("/vendor_sepolicy.cil", meta, policy + b"\n" + extra)
    meta, _ = source("vendor", "/etc/fstab.default")
    add("/fstab.default", meta, b"tmpfs /data tmpfs nosuid,nodev,mode=0771 defaults\n")


with tempfile.TemporaryDirectory(dir=".") as temp:
    P["write_ext4"]("lab", Path.cwd(), Path(temp).resolve(), tools, 264 if music and len(sys.argv) > 5 else 96 if music else 56 if canvas_probe else 8, populate)
