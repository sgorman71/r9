"""Generate the six offline service replacements and their SELinux rules."""
import re

CD = ("usbin_ctrl", "usbout_ctrl")
RADIO = ("fiio_restart_wifi", "fiio_restart_bt")
FACTORY = "fiio_init_service"
LOG = "output_logs"
SERVICES = (FACTORY, LOG, *RADIO, *CD)
PACKAGES = ("com.alex.debugtool_player", "com.example.fiiotestappliction",
            "com.kk.xx.analyzer", "com.nextdoordeveloper.miperf.miperf",
            "hcfactory.test", "com.opda.checkoutdevice")
HELPERS = {
    "r9-package": ("cmd", "r9_package_exec"),
    "r9-broadcast": ("cmd", "r9_broadcast_exec"),
    "r9-dump": ("dumpsys", "r9_dump_exec"),
}
PROPERTIES = ("sg0.state", "sg1.state", "sg2.state", "state", "run.state")
CD_PATHS = {name: "/system/bin/r9-" + name.replace("_", "-") for name in CD}


def policy(vendor):
    # The two CD branches move to system. Leave the performance branches on vendor.
    lines = []
    for line in vendor.splitlines():
        if line.startswith("(typeattributeset vendor_file_type "):
            for domain in CD:
                line = re.sub(rf" {domain}_exec(?=[ )])", "", line)
        if any(line.startswith(f"(allow {d} {t} ") for d in CD
               for t in ("fiio_ctrl_exec", "vendor_shell_exec")):
            continue
        lines.append(line)

    def declare(name, attrs):
        lines.extend([f"(type {name})", f"(roletype object_r {name})"])
        for attr in attrs.split():
            lines.append(f"(typeattributeset {attr} ({name}))")

    def grant(domain, target, kind, permissions):
        lines.append(f"(allow {domain} {target} ({kind} ({permissions})))")

    execute = "read open getattr map execute execute_no_trans"
    for _, target in HELPERS.values():
        declare(target, "file_type exec_type system_file_type")
    declare("r9_log_data", "file_type data_file_type core_data_file_type")
    declare("r9_cd_prop", "property_type system_property_type system_internal_property_type")
    # A core domain cannot inspect the vendor persist mount. Publish one boolean.
    probe = "r9_factory_probe"
    declare(probe, "domain")
    declare(probe + "_exec", "file_type exec_type vendor_file_type")
    declare("r9_factory_prop", "property_type vendor_property_type vendor_restricted_property_type")
    grant("init", probe, "process", "transition siginh rlimitinh")
    grant("init", probe + "_exec", "file", "read getattr map execute open")
    grant(probe, probe + "_exec", "file", "read getattr map execute open entrypoint")
    grant(probe, "vendor_shell_exec", "file", execute)
    grant(probe, "vendor_toolbox_exec", "file", execute)
    grant(probe, "r9_factory_prop", "property_service", "set")
    grant(probe, "property_socket", "sock_file", "write")
    grant(probe, "init", "unix_stream_socket", "connectto")
    for target in ("persist_file", "mnt_vendor_file"):
        grant(probe, target, "dir", "search")
        grant(probe, target, "file", "getattr")
    for d in SERVICES:
        if d in CD:
            lines.extend([f"(typeattributeset coredomain ({d}))",
                          f"(typeattributeset system_file_type ({d}_exec))"])
            for t in ("shell_exec", "toolbox_exec"):
                grant(d, t, "file", execute)
            grant(d, "sg_device", "chr_file", "getattr")
            grant(d, "r9_cd_prop", "property_service", "set")
            grant(d, "r9_cd_prop", "file", "getattr open read map")
            grant(d, "property_socket", "sock_file", "write")
            grant(d, "init", "unix_stream_socket", "connectto")
        if d == FACTORY:
            grant(d, "r9_factory_prop", "file", "getattr open read map")
            grant(d, "boot_status_prop", "file", "getattr open read map")
            command, service, server = "r9-package", "package_service", "system_server"
        elif d == LOG:
            grant(d, "r9_log_data", "dir", "search write add_name getattr")
            grant(d, "r9_log_data", "file", "create write open getattr append setattr")
            grant(d, "logcat_exec", "file", execute)
            grant("audioserver", d, "fifo_file", "getattr write")
            grant(d, "logdr_socket", "sock_file", "write")
            grant(d, "logd", "unix_stream_socket", "connectto")
            command, service, server = "r9-dump", "audioserver_service", "audioserver"
        else:
            command, service, server = "r9-broadcast", "activity_service", "system_server"
        grant(d, HELPERS[command][1], "file", execute)
        grant(d, service, "service_manager", "find")
        for peer in ("servicemanager", server):
            grant(d, peer, "binder", "call transfer")
            grant(peer, d, "binder", "call transfer")
        grant(server, d, "fd", "use")
        grant(d, server, "fd", "use")
    return "\n".join(lines) + "\n"


PROBE = """#!/vendor/bin/sh
set -eu
flag=0
if [ -f /mnt/vendor/persist/fiio_factory ] && [ ! -L /mnt/vendor/persist/fiio_factory ]; then
    flag=1
fi
/vendor/bin/setprop vendor.fiio.factory.pending "$flag"
"""

DIAGNOSTICS = """#!/system/bin/sh
set -eu
umask 077
dir=/data/misc/r9-logs
/system/bin/r9-dump -t 5 media.audio_flinger > "$dir/flinger.txt"
/system/bin/r9-dump -t 5 media.audio_policy > "$dir/policy.txt"
/system/bin/logcat -d -t 256 -b main -s AudioFlinger AudioPolicyManager > "$dir/audio.txt"
"""

# Preserve the fixed device names and action keys. No ownership or mode changes.
DISC = """#!/system/bin/sh
set -eu
get() { /system/bin/getprop "sys.fiio.cd.$1" idle; }
put() { /system/bin/setprop "sys.fiio.cd.$1" "$2"; }
notify() { /system/bin/r9-broadcast activity broadcast -a "com.fiio.cd.$1" --es DEV_NAME "$node"; }
for id in sg0 sg1 sg2; do
    node=/dev/$id
    state=$(get "$id.state")
    if [ "@MODE@" = in ]; then
        [ "$state" = idle ] && [ -c "$node" ] || continue
        /system/bin/r9-broadcast activity broadcast -a com.fiio.cd.change_state --es DEV_NAME "$node" --es STATE Initializing
        /system/bin/sleep 9
        if [ ! -c "$node" ]; then
            /system/bin/r9-broadcast activity broadcast -a com.fiio.cd.change_state --es DEV_NAME "$node" --es STATE eject
            continue
        fi
        /system/bin/r9-broadcast activity broadcast -a com.fiio.cd.change_state --es DEV_NAME "$node" --es STATE insert
        notify insert
        put "$id.state" running
        put run.state insert
    elif [ "$state" = running ] && [ ! -c "$node" ]; then
        notify eject
        put "$id.state" idle
        put run.state eject
    fi
done
active=0
for id in sg0 sg1 sg2; do
    state=$(get "$id.state")
    if [ "$state" = running ]; then active=1; fi
done
if [ "$(get state)" != "$active" ]; then put state "$active"; fi
"""


def scripts():
    factory = """#!/system/bin/sh
set -eu
[ "$(/system/bin/getprop sys.boot_completed)" = 1 ] || exit 0
[ "$(/system/bin/getprop vendor.fiio.factory.pending)" = 1 ] || exit 0
for package in @PACKAGES@; do
    /system/bin/r9-package package uninstall -k --user 0 "$package" || continue
    /system/bin/r9-package package clear --user 0 "$package"
done
"""
    result = {FACTORY: factory.replace("@PACKAGES@", " ".join(PACKAGES)),
              LOG: DIAGNOSTICS, "r9_factory_probe": PROBE}
    for d in RADIO:
        action = "fiio.factory.restart." + d.split("_")[-1]
        result[d] = f"#!/system/bin/sh\nexec /system/bin/r9-broadcast activity broadcast -a {action}\n"
    for d, mode in zip(CD, ("in", "out")):
        result[d] = DISC.replace("@MODE@", mode)
    return result


def patch_init(text):
    for name, mode in zip(CD, ("in", "out")):
        old = f"service {name} /vendor/bin/fiio_system_ctrl.sh usb_{mode}"
        if text.count(old) != 1:
            raise ValueError(f"unexpected init service {name}")
        text = text.replace(old, f"service {name} {CD_PATHS[name]}")
    return text + """
service r9_factory_probe /vendor/bin/r9-factory-probe
    class main
    seclabel u:r:r9_factory_probe:s0
    disabled
    oneshot

on post-fs-data
    start r9_factory_probe

on property:sys.boot_completed=1 && property:vendor.fiio.factory.pending=1
    start fiio_init_service
"""


def configure(tree, scripts_by_name, services, original_rc, tools):
    def put(path, data):
        target = tree / path.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data if isinstance(data, bytes) else data.encode())

    put("/vendor/etc/init/hw/init.fiio.common.rc", patch_init(original_rc))
    put("/system/etc/init/r9-logs.rc", "on post-fs-data\n    mkdir /data/misc/r9-logs 0700 root root\n")
    # Only the performance selector remains on vendor. Remove the alternate
    # legacy CD entry points so they cannot change raw device permissions.
    put("/vendor/bin/fiio_system_ctrl.sh", """#!/vendor/bin/sh
case "$1" in
    perf) value=performance ;;
    normal) value=bw_hwmon ;;
    *) exit 2 ;;
esac
echo "$value" > /sys/class/devfreq/soc:qcom,cpu-cpu-ddr-bw/governor
""")
    paths = {s["service"]: s["executable"] for s in services}
    paths.update(CD_PATHS)
    paths["r9_factory_probe"] = "/vendor/bin/r9-factory-probe"
    contexts = {}
    for name, script in scripts_by_name.items():
        put(paths[name], script)
        if name in CD or name == "r9_factory_probe":
            contexts[paths[name]] = name + "_exec"
    for name, (source, label) in HELPERS.items():
        path = "/system/bin/" + name
        put(path, tools["/system/bin/" + source])
        contexts[path] = label
    return paths, contexts


def verify(access, scripts_by_name):
    """Evaluate service-specific decisions on the compiled binary, including denials."""
    decisions = []

    def expect(domain, target, kind, perms, allowed=True):
        for permission in perms.split():
            args = (domain, target, kind, permission)
            if access.allows(*args) != allowed:
                raise ValueError(f"unexpected access decision {args}")
            decisions.append([*args, allowed])

    exec_perms = "read open getattr execute execute_no_trans"
    command_types = {"getprop": "toolbox_exec", "setprop": "toolbox_exec",
                     "sleep": "toolbox_exec", "logcat": "logcat_exec",
                     **{name: label for name, (_, label) in HELPERS.items()}}
    for d, script in scripts_by_name.items():
        probe = d == "r9_factory_probe"
        expect("init", d, "process", "transition")
        expect("init", d + "_exec", "file", "read open execute")
        expect(d, d + "_exec", "file", "read open execute entrypoint")
        expect(d, "vendor_shell_exec" if probe else "shell_exec", "file", exec_perms)
        expect(d, "system_file", "file", "execute_no_trans", False)
        expect(d, "default_prop", "property_service", "set", False)
        helpers = set(re.findall(r"/(?:system|vendor)/bin/([\w-]+)", script)) - {"sh"}
        for name in sorted(helpers):
            label = "vendor_toolbox_exec" if probe else command_types[name]
            expect(d, label, "file", exec_perms)
        if probe:
            for t in ("mnt_vendor_file", "persist_file"):
                expect(d, t, "dir", "search")
                expect(d, t, "file", "getattr")
                expect(d, t, "file", "read write", False)
        else:
            server = "audioserver" if d == LOG else "system_server"
            service = "audioserver_service" if d == LOG else "package_service" if d == FACTORY else "activity_service"
            expect(d, "binder_device", "chr_file", "read write open ioctl")
            expect(d, "servicemanager", "binder", "call transfer")
            expect(d, server, "binder", "call transfer")
            expect(d, service, "service_manager", "find")
            if d != FACTORY:
                expect(d, "r9_package_exec", "file", "execute_no_trans", False)
        if d == FACTORY:
            expect(d, "persist_file", "file", "getattr", False)
            expect(d, "r9_factory_prop", "file", "read open map")
            expect(d, "boot_status_prop", "file", "read open map")
        if d in CD or probe:
            prop = "r9_factory_prop" if probe else "r9_cd_prop"
            expect(d, prop, "property_service", "set")
            expect(d, "property_socket", "sock_file", "write")
            expect(d, "init", "unix_stream_socket", "connectto")
        if d in CD:
            expect(d, "r9_cd_prop", "file", "read open map")
            expect(d, "sg_device", "chr_file", "getattr")
            expect(d, "sg_device", "chr_file", "open read write setattr", False)
            expect(d, "vendor_shell_exec", "file", "execute_no_trans", False)
        if not probe:
            expect(d, "r9_factory_prop", "property_service", "set", False)
    expect("init", "r9_log_data", "dir", "create search setattr")
    expect(LOG, "r9_log_data", "dir", "write add_name search")
    expect(LOG, "r9_log_data", "file", "create open write")
    expect(LOG, "logdr_socket", "sock_file", "write")
    expect(LOG, "logd", "unix_stream_socket", "connectto")
    expect("audioserver", LOG, "fifo_file", "write")
    return decisions
