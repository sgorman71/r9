"""Resolve the pinned M3 staging inputs offline without assembling images."""
import argparse
from collections import Counter
import hashlib
import json
import mmap
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
GSI = runpy.run_path(str(HERE / "r9-gsi.py"))
POLICY = runpy.run_path(str(HERE / "r9-policy.py"))
SVC = runpy.run_path(str(HERE / "r9-services.py"))
require, verified, write_json = GSI["require"], GSI["verified"], GSI["write_json"]
M3 = "0a8583bfa157a2fe819bf40509cd395821ea82ace464a45c067667323fa84a7a"
PARTS = ("/product", "/system_ext")
VNDK = "/system_ext/apex/com.android.vndk.v31"
XML = "/system_ext/etc/vintf/manifest.xml"
RC = "/vendor/etc/init/hw/init.fiio.common.rc"
VENDOR = "vendor/etc/selinux/vendor_sepolicy.cil"


def inputs(images, stage, reference):
    index = verified(reference / "SHA256SUMS", M3)
    listed = set()
    for line in index.read_text().splitlines():
        digest, name = line.split(" *")
        listed.add(name)
        verified(reference / name, digest)
    for path in reference.rglob("*"):
        require(not path.is_symlink(), f"unexpected M3 link {path}")
        if path.is_file() and path != index:
            require(str(path.relative_to(reference)) in listed, f"unexpected M3 input {path}")
    m2 = json.loads(verified(stage / "report.json", GSI["LOCK"]["report.json"]).read_text())
    for path, digest in m2["sha256"].items():
        verified(stage / path, digest)
    inventory = verified(images / "components.jsonl", GSI["LOCK"]["components.jsonl"])
    with inventory.open() as stream:
        rows = list(map(json.loads, stream))
    device = reference / "device/fiio/r9"
    require(GSI["layout"](rows) == json.loads((device / "layout.json").read_text()), "M3 layout drift")
    return rows, m2, device


def ownership(rows):
    stock = {r["path"]: r for r in rows if r["source"] == "stock" and
             r["path"].startswith(tuple(p + "/" for p in PARTS))}
    selected, decisions = {}, {}
    for row in rows:
        if row["source"] != "gsi" or not row["path"].startswith(("/system/product/", "/system/system_ext/")):
            continue
        path = row["path"].removeprefix("/system")
        require(path not in selected, f"duplicate owner {path}")
        selected[path] = row
        if path in stock and row["sha256"] != stock[path]["sha256"]:
            decisions[path] = dict(selected=row["sha256"], rejected=stock[path]["sha256"],
                                   source=row["path"], reason="VNDK declaration" if path == XML
                                   else "Android 14 framework and matching package files")
    require(Counter(p.split("/")[1] for p in decisions) == {"product": 49, "system_ext": 27},
            "unexpected conflict count")
    return selected, decisions, sorted(stock.keys() - selected.keys())


def validate_vndk(selected, root):
    entries = {p: r for p, r in selected.items() if p.startswith(VNDK + "/")}
    require(Counter(r["architecture"] for r in entries.values()) ==
            {"arm": 134, "arm64": 134, "unknown": 7}, "incomplete VNDK 31")
    for path in [*entries, VNDK + ".apex", XML]:
        verified(root / path[1:], selected[path]["sha256"])
    manifest = ET.parse(root / XML[1:])
    require("31" in [v.text for v in manifest.findall("vendor-ndk/version")], "missing VNDK declaration")


def check_vintf(rows, selected):
    # Use the same path ordering and input set as the prior bidirectional libvintf run.
    pins = runpy.run_path(str(HERE / "audio-guest/vintf.py"))["TREES"]
    result = {}
    for tree in ("gsi/system", "gsi/system/system_ext", "vendor"):
        source = "stock" if tree == "vendor" else "gsi"
        prefix = "/" + tree.removeprefix("gsi/") + "/etc/vintf/"
        files = {}
        for row in rows:
            path = row["path"]
            if row["source"] == source and path.startswith(prefix) and path.endswith(".xml"):
                if tree.endswith("/system_ext"):
                    row = selected[path.removeprefix("/system")]
                files[Path(path[len(prefix):])] = row["sha256"]
        digest = hashlib.sha256()
        for rel in sorted(files):
            digest.update(rel.as_posix().encode() + b"\0" + bytes.fromhex(files[rel]))
        result[tree] = (len(files), digest.hexdigest())
        require(result[tree] == pins[tree], f"VINTF profile changed: {tree}")
    return result


def materialize(images, selected, conflicts, root):
    # Keep the GSI package sets intact. The two actual mounts use the stock path
    # convention. Absolute symlinks remain metadata, never links on the host.
    pins = json.loads(verified(HERE / "r9-inputs.json", GSI["LOCK"]["r9-inputs.json"]).read_text())
    seen, tools, links = set(), {}, {}
    # Round regular file contents to 4 KiB. Excludes directories, xattrs and AVB.
    sizes = Counter()
    wanted = {"/system/bin/" + source for source, _ in SVC["HELPERS"].values()}
    image = verified(images / "gsi/system.img", pins["gsi"]["partitions"]["system"]["sha256"])
    with image.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        for path, data, _, link in GSI["M1"]["Ext4"](mm).walk():
            if path in wanted:
                require(not link and data[:5] == b"\x7fELF\x02", f"invalid helper {path}")
                tools[path] = data
            dest = path.removeprefix("/system")
            if dest not in selected or selected[dest]["path"] != path:
                continue
            row = selected[dest]
            require(hashlib.sha256(data).hexdigest() == row["sha256"], f"content mismatch {dest}")
            seen.add(dest)
            if not link:
                sizes[dest.split("/")[1]] += (len(data) + 4095) // 4096 * 4096
            if link:
                require(data.decode() == row["target"], f"link mismatch {dest}")
                links[dest] = row["target"]
            elif dest in conflicts or dest.startswith(VNDK + "/") or dest == VNDK + ".apex":
                target = root / dest[1:]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
    require(seen == selected.keys() and tools.keys() == wanted, "incomplete Google inputs")
    for path in conflicts.keys() & links.keys():
        target = links[path].removeprefix("/system")
        require(target in selected and selected[target]["kind"] != "link", f"dangling JNI link {path}")
        verified(root / target[1:], selected[target]["sha256"])
    validate_vndk(selected, root)
    links.update({"/system" + p: p for p in PARTS})
    vendor = verified(images / "stock/vendor.img", pins["stock"]["partitions"]["vendor"]["sha256"])
    tables = dict(GSI["selected"](vendor, "/vendor", {"/vendor/etc/fstab.default", "/vendor/etc/fstab.emmc"}))
    require(len(tables) == 2, "missing fstab")
    for path, data in tables.items():
        for part in PARTS:
            rows = [line.split() for line in data.decode().splitlines() if line.split()[:2] == [part[1:], part]]
            require(len(rows) == 1 and rows[0][2] == "ext4" and
                    {"slotselect", "logical", "avb=vbmeta_system"} <= set(rows[0][4].split(",")),
                    f"unexpected {path} mount {part}")
    write_json(root.parent / "links.json", links)
    return tools, sizes


def verify_inputs(rows, root, services, paths, scripts, contexts):
    # Resolve the actual Android helpers, including the multicall binary behind
    # each symlink. Never follow a target on the host.
    by_path = {r["path"]: r for r in rows if r["source"] == "gsi" or r["partition"] == "vendor"}
    rc = (root / RC[1:]).read_text()
    triggers = {}
    GSI["M1"]["parse_rc"](rc.encode(), RC, {}, triggers)
    result = {}
    for name, text in scripts.items():
        path = paths[name]
        require((root / path[1:]).read_text() == text, f"wrong service script {name}")
        block = re.search(rf"^service {name} (\S+)(?:\n[ \t]+[^\n]*)+", rc, re.M)
        require(block and block[1] == path and f"seclabel u:r:{name}:s0" in block[0], f"wrong init {name}")
        require(f"{re.escape(path)} u:object_r:{name}_exec:s0" in contexts, f"wrong label {name}")
        old = next((s for s in services if s["service"] == name), None)
        if old:
            require(set(old["triggers"]) <= triggers[name], f"lost trigger for {name}")
        commands = {}
        for command in sorted(set(re.findall(r"/(?:system|vendor)/bin/[\w-]+", text))):
            binary = Path(command).name
            if binary in SVC["HELPERS"]:
                original, label = SVC["HELPERS"][binary]
                source = "/system/bin/" + original
                verified(root / command[1:], by_path[source]["sha256"])
                require(f"{re.escape(command)} u:object_r:{label}:s0" in contexts,
                        f"missing dedicated label {command}")
            else:
                source = command
                if by_path[source]["kind"] == "link":
                    source = str(Path(command).parent / by_path[command]["target"])
                prefix = "vendor_" if command.startswith("/vendor/") else ""
                label = prefix + {"sh": "shell_exec", "logcat": "logcat_exec"}.get(binary, "toolbox_exec")
                require(by_path[source]["kind"] == "elf" and
                        by_path[source]["selinux"] == f"u:object_r:{label}:s0", f"check {command}")
            commands[command] = dict(source=source, label=label, sha256=by_path[source]["sha256"])
        result[name] = dict(executable=path, commands=commands, triggers=sorted(triggers[name]))
    return result


def compile_policy(stage, root, report, compiler):
    verified(compiler, POLICY["COMPILER"])
    original = (stage / "candidate" / VENDOR).read_text()
    changed = SVC["policy"](original)
    require([line for line in original.splitlines() if line.startswith("(neverallow")] ==
            [line for line in changed.splitlines() if line.startswith("(neverallow")], "lost assertion")
    require("(typepermissive " not in changed, "permissive domain")
    (root / VENDOR).write_text(changed)
    files = report["arguments"][10:]
    require(files[-1] == "candidate/" + VENDOR, "unexpected M2 compiler inputs")
    for name in files[:-1]:
        target = root / name.split("/", 1)[1]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(stage / name, target)
    args = POLICY["FLAGS"] + ["-o", "../resolved.policy", "-f", "/dev/null"]
    args.extend(name.split("/", 1)[1] for name in files)
    subprocess.run([compiler.resolve(), *args], cwd=root, check=True, env={"LC_ALL": "C"})
    return args


def compose(images, stage, reference, compiler, output):
    rows, m2, device = inputs(images, stage, reference)
    selected, conflicts, excluded = ownership(rows)
    root = output / "overlay"
    shutil.copytree(device / "overlay", root)
    (root / VENDOR).parent.mkdir(parents=True, exist_ok=True)
    vintf = check_vintf(rows, selected)
    tools, sizes = materialize(images, selected, conflicts, root)
    scripts = SVC["scripts"]()
    rc = (device / "init" / RC[1:]).read_text()
    paths, contexts = SVC["configure"](root, scripts, m2["services"], rc, tools)
    contexts_text = (device / "policy/file_contexts.fragment").read_text()
    contexts_text += "".join(f"{re.escape(p)} u:object_r:{t}:s0\n" for p, t in sorted(contexts.items()))
    contexts_text += "/data/misc/r9-logs(/.*)? u:object_r:r9_log_data:s0\n"
    (output / "file_contexts.fragment").write_text(contexts_text)
    (output / "property_contexts.fragment").write_text(
        "vendor.fiio.factory.pending u:object_r:r9_factory_prop:s0 exact bool\n" +
        "".join(f"sys.fiio.cd.{p} u:object_r:r9_cd_prop:s0 exact string\n" for p in SVC["PROPERTIES"]))
    shutil.copyfile(device / "policy/hwservice_contexts.fragment", output / "hwservice_contexts.fragment")
    bindings = verify_inputs(rows, root, m2["services"], paths, scripts, contexts_text)
    write_json(output / "bindings.json", bindings)
    args = compile_policy(stage, root, m2, compiler)
    access = runpy.run_path(str(HERE / "r9-access.py"))["Access"](output / "resolved.policy")
    decisions = SVC["verify"](access, scripts)
    write_json(output / "access.json", decisions)
    write_json(output / "conflicts.json", conflicts)
    write_json(output / "excluded-stock.json", [p for p in excluded if not (root / p[1:]).exists()])
    write_json(output / "owners.json", {p: {k: r[k] for k in ("path", "sha256", "kind", "selinux")}
                                      for p, r in selected.items()})
    for p in PARTS:
        for file in (root / p[1:]).rglob("*"):
            if file.is_file() and "/" + str(file.relative_to(root)) not in selected:
                sizes[p[1:]] += (file.stat().st_size + 4095) // 4096 * 4096
    write_json(output / "resolution.json", dict(vintf=vintf, regular_file_block_bytes=sizes,
               compiler=POLICY["COMPILER"], arguments=args,
               services={d: paths[d] for d in scripts}, access_checks=len(decisions),
               image_built=False, integrated_guest_ready=False, physical_testing=False))
    with (output / "SHA256SUMS").open("x") as stream:
        for path in sorted(output.rglob("*")):
            if path.is_file() and path != output / "SHA256SUMS":
                print(GSI["file_hash"](path), " *", path.relative_to(output), sep="", file=stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("images", "stage", "reference", "compiler", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    require(not args.output.exists(), "use a fresh output directory")
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        compose(args.images, args.stage, args.reference, args.compiler, Path(tmp))
        Path(tmp).rename(args.output)


if __name__ == "__main__":
    main()
