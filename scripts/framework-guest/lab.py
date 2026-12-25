"""Create a small separate read-only guest configuration disk for QEMU virt."""
from pathlib import Path
import mmap
import runpy
import sys
import tempfile

P = runpy.run_path(str(Path(__file__).resolve().parents[1] / "r9-partitions.py"))
parts, tools = map(Path, sys.argv[1:3])
profile = sys.argv[3]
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
for name in events:
    actions += f'\non property:{name}=*\n    write /dev/kmsg "R9LAB {name}=${{{name}}}"\n'


def source(part, name):
    with (parts / (part + ".img")).open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        fs = P["M"]["Ext4"](mm)
        for key, meta, inode in P["entries"](fs):
            if key == name:
                return meta, fs.content(inode)
    raise ValueError(name)


def populate(add, _):
    meta, data = source("system", "/init.environ.rc")
    add("", (0o40755, 0, 0, meta[3]))
    add("/init.environ.rc", meta, data + actions.encode())
    if profile in ("single", "headless", "memfd", "netfilter", "audio", "virt"):
        # QEMU has one immutable system and no A/B slots or update payload.
        meta, prop = source("vendor", "/build.prop")
        assert prop.count(b"ro.build.ab_update=true") == 1
        add("/build.prop", meta, prop.replace(b"ro.build.ab_update=true", b"ro.build.ab_update=false"))
        meta, rc = source("system", "/system/etc/init/hw/init.rc")
        ab = b"    exec_start update_verifier_nonencrypted\n"
        assert rc.count(ab) == 3
        if profile in ("memfd", "netfilter", "audio", "virt"):
            assert rc.count(b"setprop sys.use_memfd false") == 1
            rc = rc.replace(b"setprop sys.use_memfd false", b"setprop sys.use_memfd true")
        add("/init.rc", meta, rc.replace(ab, b""))
    if profile in ("headless", "memfd", "netfilter", "audio", "virt"):
        # Keep unavailable display devices from repeatedly restarting Zygote.
        for part, path in [("system", "/system/etc/init/surfaceflinger.rc"),
                           ("vendor", "/etc/init/android.hardware.graphics.composer@2.1-service.rc"),
                           ("vendor", "/etc/init/vendor.qti.hardware.display.allocator-service.rc")]:
            meta, rc = source(part, path)
            assert rc.startswith(b"service ") and rc.count(b"    class ") == 1
            add("/" + Path(path).name, meta, rc.replace(b"    class ", b"    disabled\n    class "))
    if profile in ("audio", "virt"):
        meta, policy = source("vendor", "/etc/selinux/vendor_sepolicy.cil")
        extra = Path(__file__).with_name("audio.cil").read_bytes()
        add("/vendor_sepolicy.cil", meta, policy + b"\n" + extra)
    meta, _ = source("vendor", "/etc/fstab.default")
    add("/fstab.default", meta, b"tmpfs /data tmpfs nosuid,nodev,mode=0771 defaults\n")


with tempfile.TemporaryDirectory(dir=".") as temp:
    P["write_ext4"]("lab", Path.cwd(), Path(temp).resolve(), tools, 8, populate)
