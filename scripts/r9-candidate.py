"""Build the offline M2 policy and a non-runnable FiiO service staging tree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

POLICY = runpy.run_path(str(Path(__file__).with_name("r9-policy.py")))
require = POLICY["require"]
file_hash = POLICY["file_hash"]
VENDOR = "stock/vendor/etc/selinux/"
BINS = ("fiio_init fiio_uninit handle_files.sh fiio_stop_uac2.sh logsystem "
        "output_logs.sh numservice.sh fiio_restart_wifi.sh fiio_restart_bt.sh "
        "tinymix fiio_set_uac2_params.sh fiio_start_uac2.sh fiio_uac2.sh").split()
TOOLS = {
    "fiio_init": "cat getprop pm cmd",
    "fiio_uninit": "",
    "handle_files.sh": "log cp",
    "fiio_stop_uac2.sh": "tinymix",
    "output_logs.sh": "date mkdir cp log getprop ls rm dmesg dumpsys logcat",
    "numservice.sh": "setprop date cat getprop",
    "fiio_restart_wifi.sh": "am cmd",
    "fiio_restart_bt.sh": "am cmd",
    "fiio_system_ctrl.sh": "am cmd chmod chown getprop setprop sleep",
    "fiio_set_uac2_params.sh": "tinymix",
    "fiio_start_uac2.sh": "tinymix",
    "fiio_uac2.sh": "tinymix",
}


def inherited(text, parent):
    """Subtract only inherited members of positive lists. Keep all set expressions."""
    pattern = re.compile(r"^\(typeattributeset (\w+) \(([^()\n]+)\)\)$", re.M)
    before = {name: set(values.split()) for name, values in pattern.findall(parent)}

    def local(match):
        name, values = match.groups()
        if name not in before:
            return match[0]
        extra = [v for v in values.split() if v not in before[name]]
        return f"(typeattributeset {name} ({' '.join(extra)}))" if extra else ""

    return pattern.sub(local, text)


def extensions(out):
    parent = (out / "stock/system/etc/selinux/plat_sepolicy.cil").read_text()
    for part in ("system_ext", "product"):
        name = f"stock/{part}/etc/selinux/{part}_sepolicy.cil"
        original = (out / name).read_text()
        local = inherited(original, parent)
        # The extension refers to one private Android 12 generated set by number.
        if part == "system_ext":
            definition = re.findall(r"^\(typeattributeset base_typeattr_279 .+$", parent, re.M)
            require(len(definition) == 1 and "system_server" in definition[0], "unexpected set 279")
            local += "(typeattribute base_typeattr_279)\n" + definition[0] + "\n"
        local = re.sub(r"\bbase_typeattr_(\d+)\b", r"r9_attr_\1", local)
        yield name, local
        parent = original


def public_api(public, vendor):
    """Use Android 14 as platform owner. Supply API 31 declarations, not a second platform."""
    refs = set(re.findall(r"\bbase_typeattr_\d+_31_0\b", vendor))
    lines = []
    for line in public.splitlines():
        if line.startswith("(typeattribute ") and "base_typeattr_" not in line:
            lines.append(line)
        elif line.startswith(("(typeattribute ", "(typeattributeset ")) and line.split()[1].rstrip(")") in refs:
            lines.append(line)
    for domain in ("vendor_hal_quectelat_default", "mango_lwm2m"):
        lines.extend([f"(type {domain})", f"(roletype object_r {domain})",
                      f"(typeattributeset domain ({domain}))",
                      f"(typeattributeset {domain}_31_0 ({domain}))",
                      f"(expandtypeattribute ({domain}_31_0) true)"])
    lines.extend(["(typeattributeset coredomain (mango_lwm2m))",
                  "(typeattributeset netdomain (mango_lwm2m))"])
    return "\n".join(lines) + "\n"


def file_type(name, partition):
    return (f"(type {name})\n(roletype object_r {name})\n"
            f"(typeattributeset file_type ({name}))\n(typeattributeset exec_type ({name}))\n"
            f"(typeattributeset {partition}_file_type ({name}))\n")


def vendor_policy(text, services):
    system = [s["domain"] for s in services if s["executable"].startswith("/system/")]
    controls = [s["domain"] for s in services if s["executable"].startswith("/vendor/")]
    require(len(system) == 9 and len(controls) == 4, "review init service changes")
    result = []
    dropped = []
    for line in text.splitlines():
        if line.startswith(("(allow atfwd default_prop_31_0 ", "(allow atfwd system_data_file_31_0 ",
                            "(allow atfwd mango_lwm2m_31_0 ")):
            dropped.append(line)
            continue
        # Android 14 maps these old names to additional protected types.
        if line.startswith("(allow bluetooth_31_0 media_rw_data_file_31_0 "):
            line = line.replace("media_rw_data_file_31_0", "media_rw_data_file")
        if re.match(r"^\(allow \w+ proc(_net)?_31_0 \(file .*write", line):
            line = line.replace("proc_net_31_0", "proc_net").replace("proc_31_0", "proc")
        if line.startswith("(typeattributeset vendor_file_type "):
            for domain in system:
                line = re.sub(rf" {domain}_exec(?=[ )])", "", line)
        line = line.replace("vendor_hal_quectelat_default_31_0 default_android_hwservice_31_0",
                            "vendor_hal_quectelat_default_31_0 vendor_hal_quectelat_hwservice")
        result.append(line)
    require(len(dropped) == 4, "unexpected atfwd grants")
    result.extend(["(type vendor_hal_quectelat_hwservice)", "(roletype object_r vendor_hal_quectelat_hwservice)",
                   "(typeattributeset hwservice_manager_type (vendor_hal_quectelat_hwservice))",
                   "(typeattributeset protected_hwservice (vendor_hal_quectelat_hwservice))",
                   "(typeattributeset bpfdomain (hal_health_default))"])
    for domain in system:
        result.extend([f"(typeattributeset coredomain ({domain}))",
                       f"(typeattributeset system_file_type ({domain}_exec))"])
        if domain != "logdumpd":
            for target in ("shell_exec", "toolbox_exec"):
                result.append(f"(allow {domain} {target} (file (read getattr map execute open execute_no_trans)))")
    result.extend([file_type("fiio_mixer_exec", "system"), file_type("fiio_ctrl_exec", "vendor"),
                   "(allow init fiio_ctrl_exec (file (read getattr map execute open)))"])
    for domain in controls:
        result.append(f"(allow {domain} fiio_ctrl_exec (file (read getattr map execute open entrypoint)))")
        result.append(f"(allow {domain} vendor_shell_exec (file (read getattr map execute open execute_no_trans)))")
    result.extend(["(allow fiio_stop_uac fiio_mixer_exec (file (read getattr map execute open execute_no_trans)))",
                   "(allow fiio_stop_uac audio_device (dir (search)))",
                   "(allow fiio_stop_uac audio_device (chr_file (read write open getattr ioctl)))"])
    return "\n".join(result) + "\n", dropped


def build_policy(out, services):
    overrides = dict(extensions(out))
    public = (out / VENDOR / "plat_pub_versioned.cil").read_text()
    vendor = (out / VENDOR / "vendor_sepolicy.cil").read_text()
    overrides[VENDOR + "plat_pub_versioned.cil"] = public_api(public, vendor)
    overrides[VENDOR + "vendor_sepolicy.cil"], dropped = vendor_policy(inherited(vendor, public), services)
    files = []
    for name in POLICY["inputs"]("gsi-ext-product"):
        if name in overrides:
            target = "candidate/" + name.split("/", 1)[1]
            (out / target).parent.mkdir(parents=True, exist_ok=True)
            (out / target).write_text(overrides[name])
            name = target
        files.append(name)
    return files, dropped


def guard_usb(name, data):
    """Reject malformed input before the legacy script can request mixer enable."""
    counts = {"fiio_uac2.sh": 3, "fiio_set_uac2_params.sh": 1}
    if name not in counts:
        return data
    header, body = data.split(b"\n", 1)
    require(header == b"#!/bin/sh", "review USB script interpreter")
    checks = [f'[ "$#" -eq {counts[name]} ] || exit 2',
              'case "$1" in 32000|44100|48000|88200|96000|176400|192000|352800|384000|705600|768000) ;; *) exit 2 ;; esac']
    if counts[name] == 3:
        checks += ['case "$2" in 0|1|2|3|4|5) ;; *) exit 2 ;; esac',
                   'case "$3" in ""|*[!0-9]*) exit 2 ;; esac',
                   '[ "$3" -le 31 ] || exit 2']
    return header + b"\n" + "\n".join(checks).encode() + b"\n" + body


def stage(root, out):
    tree = out / "overlay"
    system_paths = {"/system/bin/" + name for name in BINS}
    originals = {}
    links = {}
    providers = {}
    helper_paths = {"/system/bin/" + cmd for cmds in TOOLS.values() for cmd in cmds.split()}
    helper_paths.update(("/system/bin/sh", "/system/bin/linker64", "/vendor/bin/sh"))
    helpers = set()

    def collect(source, path, data, link):
        if source == "stock" and (path == "/vendor/bin/fiio_system_ctrl.sh" or
                                  path in system_paths):
            require(not link, f"unexpected service link {path}")
            originals[path] = hashlib.sha256(data).hexdigest()
            if path.endswith("/fiio_uninit"):
                require(data.startswith(b"#! /vendor/bin/sh\n"), "unexpected uninit interpreter")
                data = data.replace(b"#! /vendor/bin/sh\n", b"#!/system/bin/sh\n", 1)
            dest = tree / path[1:]
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(guard_usb(dest.name, data))
        if source != ("stock" if path.startswith("/vendor/") else "gsi"):
            return
        if link:
            links[path] = data.decode()
        if path in helper_paths and not link:
            helpers.add(path)
        if path.startswith(("/system/lib64/", "/system/system_ext/apex/com.android.runtime/lib64/bionic/")):
            if Path(path).name in ("libc++.so", "libcutils.so", "libtinyalsa.so", "libc.so", "libdl.so", "libm.so"):
                if not link and data.startswith(b"\x7fELF"):
                    providers[path] = data

    labels = POLICY["extract"](root, out, collect)
    services = POLICY["services"](out, labels)
    require(len(originals) == len(BINS) + 1, "missing required stock file")
    triggers = {}
    rc = POLICY["RC"]
    POLICY["M1"]["parse_rc"]((out / rc).read_bytes(), rc, {}, triggers)
    contexts = {}
    for row in services:
        path = row["executable"]
        require(path in originals, f"unstaged {path}")
        domain = row["domain"]
        target = domain + "_exec" if path.startswith("/system/") else "fiio_ctrl_exec"
        require(domain + "_exec" in row["direct_vendor_entrypoints"], f"review {domain}")
        contexts[path] = target
        row["staged_type"] = target
        row["triggers"] = sorted(triggers[row["service"]])
    contexts["/system/bin/tinymix"] = "fiio_mixer_exec"
    (out / "file_contexts.fragment").write_text("".join(
        f"{re.escape(path)} u:object_r:{target}:s0\n" for path, target in sorted(contexts.items())))
    (out / "hwservice_contexts.fragment").write_text(
        "android.hardware.quectelat::IQuectelat u:object_r:vendor_hal_quectelat_hwservice:s0\n")
    resolved = {}
    command_types = {}
    for path in sorted(helper_paths):
        target = resolve(path, links)
        if path != "/system/bin/tinymix":
            require(("stock" if target.startswith("/vendor/") else "gsi") + target in labels,
                    f"missing command {path} -> {target}")
        resolved[path] = target
        source = "stock" if target.startswith("/vendor/") else "gsi"
        command_types[Path(path).name] = (contexts[target] if target in contexts
                                          else labels[source + target].split(":")[2])
    for row in services:
        # The performance and normal branches of the shared script only use echo.
        commands = TOOLS.get(Path(row["executable"]).name, "")
        if row["domain"] in ("perf_ctrl", "normal_ctrl"):
            commands = ""
        row["commands"] = {cmd: command_types[cmd] for cmd in commands.split()}
    require(links.get("/bin") == "/system/bin", "review /bin/sh symlink")
    for path in sorted(originals):
        data = (tree / path[1:]).read_bytes()
        if data.startswith(b"#!"):
            interpreter = data.splitlines()[0][2:].strip().decode()
            if interpreter == "/bin/sh":
                interpreter = "/system/bin/sh"
            require(interpreter in helpers, f"missing interpreter {interpreter}")
            require(Path(path).name in TOOLS, f"review commands for {path}")
    native = {}
    for name in ("logsystem", "tinymix"):
        native[name] = imports(tree / "system/bin" / name, links, providers)
    return dict(services=services, stock_sha256=originals, commands=resolved,
                staged_sha256={p: file_hash(tree / p[1:]) for p in originals}, native=native)


def resolve(path, links):
    seen = set()
    while path in links:
        require(path not in seen, f"link loop {path}")
        seen.add(path)
        path = str(Path(path).parent / links[path])
        if path.startswith("/apex/"):
            path = "/system/system_ext" + path
    return path


def symbols(path, imports_only):
    output = subprocess.check_output(["readelf", "-W", "--dyn-syms", path],
                                     env=dict(os.environ, LC_ALL="C"), text=True)
    result = set()
    for line in output.splitlines():
        fields = line.replace("<OS specific>: 10", "IFUNC").split()
        if len(fields) < 8 or not fields[0][:-1].isdigit():
            continue
        if imports_only:
            if fields[6] == "UND" and fields[4] == "GLOBAL":
                result.add(fields[7])
        elif fields[6] != "UND" and fields[4] in ("GLOBAL", "WEAK") and fields[5] in ("DEFAULT", "PROTECTED"):
            name = fields[7]
            result.add(name.replace("@@", "@"))
            if "@@" in name:
                result.add(name.split("@@")[0])
    return result


def imports(binary, links, providers):
    scratch = binary.parents[3] / "readelf.tmp"
    arch, needed = POLICY["M1"]["elf"](binary.read_bytes(), scratch)
    require(arch == "arm64" and needed, "unexpected binary")
    required = symbols(binary, True)
    exports = set()
    hashes = {}
    for name in needed:
        path = resolve("/system/lib64/" + name, links)
        data = providers[path]
        require(data[4] == 2 and data[18:20] == b"\xb7\x00", "wrong ELF ABI")
        hashes[path] = hashlib.sha256(data).hexdigest()
        scratch.write_bytes(data)
        exports.update(symbols(scratch, False))
    scratch.unlink()
    require(required and not required - exports, f"{binary.name} missing {sorted(required - exports)}")
    return dict(strong_imports=len(required), direct_providers=hashes)


def verify_access(out, services):
    access = runpy.run_path(str(Path(__file__).with_name("r9-access.py")))["Access"](out / "candidate.policy")
    checks = []

    def expect(domain, target, kind, perms, allowed=True):
        for perm in perms.split():
            require(access.allows(domain, target, kind, perm) == allowed,
                    f"unexpected decision for {domain} {target} {kind} {perm}")
            checks.append([domain, target, kind, perm, allowed])

    for row in services:
        domain = row["domain"]
        target = row["staged_type"]
        expect("init", domain, "process", "transition")
        expect("init", target, "file", "read open execute")
        expect(domain, target, "file", "entrypoint read open execute")
        if domain != "logdumpd":
            shell = "vendor_shell_exec" if target == "fiio_ctrl_exec" else "shell_exec"
            expect(domain, shell, "file", "read execute execute_no_trans")
        row["blocked_commands"] = sorted(
            cmd for cmd, label in row["commands"].items()
            if not all(access.allows(domain, label, "file", perm)
                       for perm in ("read", "open", "execute", "execute_no_trans")))
        if domain == "fiio_stop_uac":
            require(not row["blocked_commands"], "USB stop command unavailable")
        expect(domain, "default_prop", "property_service", "set", False)
    expect("fiio_stop_uac", "fiio_mixer_exec", "file", "read open execute execute_no_trans")
    expect("fiio_stop_uac", "audio_device", "chr_file", "read write ioctl open")
    expect("numservice", "system_prop", "property_service", "set", False)
    expect("numservice", "vendor_usb_prop", "property_service", "set", False)
    expect("atfwd", "default_prop", "property_service", "set", False)
    expect("hal_perf_default", "proc_bpf", "file", "write", False)
    expect("fiio_init_service", "system_file", "file", "execute_no_trans", False)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    require(file_hash(compiler) == POLICY["COMPILER"], "wrong secilc")
    require(not args.output.exists(), "use a fresh output directory")
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        out = Path(tmp)
        report = stage(args.images, out)
        files, dropped = build_policy(out, report["services"])
        argv = POLICY["FLAGS"] + ["-o", "candidate.policy", "-f", "/dev/null"] + files
        subprocess.run([compiler, *argv], cwd=out, check=True, env={"LC_ALL": "C"})
        checks = verify_access(out, report["services"])
        report.update(arguments=argv, compiler_sha256=POLICY["COMPILER"], removed_atfwd=dropped,
                      sha256={str(p.relative_to(out)): file_hash(p) for p in out.rglob("*") if p.is_file()},
                      access=checks, integrated_guest_ready=False)
        (out / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
        out.rename(args.output)
    print("Offline candidate compiled.", len(report["access"]), "access checks passed.")
    print("Integrated guest testing remains on hold.")


if __name__ == "__main__":
    main()
