"""M2 offline SELinux compilation matrix for the pinned M1 images."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import mmap
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
M1 = runpy.run_path(str(HERE / "r9-inventory.py"))
require = M1["require"]
file_hash = M1["file_hash"]
COMPILER = "dfce11d267e4c3eafbf7212c8345995b9ff072c54f7251a2177686908eee4635"
FLAGS = ["-m", "-M", "true", "-G", "-c", "30"]
PROFILES = ("stock", "gsi", "gsi-ext", "gsi-ext-product")
RC = "stock/vendor/etc/init/hw/init.fiio.common.rc"


def inputs(profile):
    platform = "stock" if profile == "stock" else "gsi"
    base = platform + "/system/etc/selinux/"
    files = [base + "plat_sepolicy.cil", base + "mapping/31.0.cil"]
    if platform == "gsi":
        files.append(base + "mapping/31.0.compat.cil")
    for part in ("system_ext", "product"):
        if profile == "gsi" or (profile == "gsi-ext" and part == "product"):
            continue
        base = f"stock/{part}/etc/selinux/"
        files.extend([base + part + "_sepolicy.cil", base + "mapping/31.0.cil"])
    return files + ["stock/vendor/etc/selinux/" + f for f in
                    ("plat_pub_versioned.cil", "vendor_sepolicy.cil")]


def extract(root, out, inspect_file=None):
    pins = json.loads((HERE / "r9-inputs.json").read_text())
    wanted = {name for profile in PROFILES for name in inputs(profile)}
    wanted.update([RC, "stock/vendor/etc/selinux/plat_sepolicy_vers.txt"])
    labels = {}
    for source, pin in pins.items():
        for part in ("system", "system_ext", "product", "vendor"):
            if part not in pin["partitions"]:
                continue
            image = root / source / (part + ".img")
            require(file_hash(image) == pin["partitions"][part]["sha256"], f"bad image {image}")
            prefix = "" if part == "system" else "/" + part
            with image.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                for path, data, label, link in M1["Ext4"](mm).walk(prefix):
                    key = source + path
                    labels[key] = label
                    if inspect_file is not None:
                        inspect_file(source, path, data, link)
                    if key in wanted or ("/etc/selinux/" in path and path.endswith("service_contexts")):
                        require(not link, f"unexpected link {key}")
                        target = out / key
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(data)
    require((out / "stock/vendor/etc/selinux/plat_sepolicy_vers.txt").read_text().strip() == "31.0",
            "unexpected vendor mapping")
    return labels


def services(out, labels):
    vendor = (out / "stock/vendor/etc/selinux/vendor_sepolicy.cil").read_text()
    records = []
    for block in re.split(r"(?m)^(?=service |on |import )", (out / RC).read_text()):
        if not block.startswith("service "):
            continue
        _, name, path, *_ = block.splitlines()[0].split()
        domain = re.search(r"(?m)^\s*seclabel\s+u:r:(\w+):s0", block)
        require(domain, f"review missing seclabel for {name}")
        domain = domain.group(1)
        targets = re.findall(r"\(allow " + re.escape(domain) +
                             r" (\w+) \(file \([^)]*\bentrypoint\b", vendor)
        records.append(dict(service=name, executable=path, domain=domain,
                            disabled=bool(re.search(r"(?m)^\s*disabled\s*$", block)),
                            stock_label=labels["stock" + path],
                            candidate_label=labels.get(("stock" if path.startswith("/vendor/")
                                                        else "gsi") + path, "absent"),
                            direct_vendor_entrypoints=sorted(set(targets))))
    return records


def missing_domains(out, files):
    declarations = set()
    for name in files:
        text = (out / name).read_text()
        declarations.update(re.findall(r"\((?:type|typealias|typeattribute) ([^ )]+)", text))
    ext = next((name for name in files if name.endswith("/system_ext_sepolicy.cil")), None)
    if not ext:
        return []
    line = (out / ext).read_text().splitlines()[1]
    require(line.startswith("(typeattributeset domain ("), "review system_ext domain set")
    return sorted(set(re.findall(r"[\w.-]+", line)[2:]) - declarations)


def hwservices(out, files):
    selected = ("android.hardware.audio::IDevicesFactory",
                "vendor.qti.hardware.qccsyshal::IQccsyshal",
                "vendor.qti.hardware.sigma_miracast::Isigma_miracast",
                "android.hardware.quectelat::IQuectelat")
    contexts = {}
    for folder in sorted({(out / name).parent for name in files}):
        for path in folder.glob("*_hwservice_contexts"):
            for line in path.read_text().splitlines():
                fields = line.partition("#")[0].split()
                if fields and fields[0] in selected:
                    contexts.setdefault(fields[0], []).append(fields[1])
    return {key: sorted(set(contexts.get(key, []))) for key in selected}


def diagnostics(log):
    sources = re.findall(r"^neverallow check failed at ([^:\n]+):[0-9]+", log, re.M)
    require(len(sources) == log.count("neverallow check failed"), "unknown diagnostic format")
    return dict(Counter(sources))


def compile_profile(compiler, out, profile):
    files = inputs(profile)
    output = profile + ".policy"
    args = FLAGS + ["-o", output, "-f", "/dev/null"] + files
    proc = subprocess.run([compiler, *args], cwd=out, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, env={"LC_ALL": "C"})
    log = proc.stdout
    (out / (profile + ".log")).write_text(log)
    failures = diagnostics(log)
    result = dict(arguments=args, exit_code=proc.returncode,
                  neverallow_diagnostics=failures, hwservice_labels=hwservices(out, files),
                  missing_domain_names=missing_domains(out, files),
                  first_diagnostic=log.splitlines()[:1])
    if proc.returncode == 0:
        require(not failures and (out / output).stat().st_size > 0, "invalid compiler result")
        result["policy_sha256"] = file_hash(out / output)
    return profile, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    require(file_hash(compiler) == COMPILER, "expected Debian amd64 secilc 3.8.1-1")
    require(not args.output.exists(), "use a fresh output directory")
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        out = Path(tmp)
        labels = extract(args.images, out)
        hashes = {str(p.relative_to(out)): file_hash(p) for p in out.rglob("*") if p.is_file()}
        report = dict(compiler_sha256=COMPILER, input_sha256=hashes, services=services(out, labels))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = dict(pool.map(lambda p: compile_profile(compiler, out, p), PROFILES))
        report["profiles"] = results
        (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        out.rename(args.output)
    for name, result in results.items():
        print(name, result["exit_code"], result["first_diagnostic"])
    if any(r["exit_code"] for r in results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
