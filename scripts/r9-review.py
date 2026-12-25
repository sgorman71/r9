"""Inventory stock-only M3 paths and identify ABI-specific dependency risks."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import runpy
import sys

P = runpy.run_path(str(Path(__file__).with_name("r9-partitions.py")))
require = P["require"]


def disposition(path, row):
    if path.endswith((".odex", ".vdex", ".art")):
        return "discard Android 12 precompilation"
    if "/selinux/" in path or "/fs_config_" in path:
        return "regenerate for merged policy and filesystem"
    if path.endswith("NOTICE.xml.gz"):
        return "retain notices with corresponding components"
    if row["init_service"] != "unknown" or "/etc/init/" in path:
        return "isolate stock daemon and init pair"
    if re.search("audio|bluetooth|sound|vr_.*engine|listen|libbt|dsp|sg_write", path, re.I):
        return "hold for audio, Bluetooth or peripheral integration"
    if re.search("qcc|perf|workload|iopd", path, re.I):
        return "hold for Qualcomm service integration"
    if re.search("display|color|qdcm|sdm|secureui|secureprocessor|systemhelper", path, re.I):
        return "hold for display or trusted service integration"
    if re.search("radio|telephon|simlock|uim|ims|uce|dialer|call|qcril|nfc|gnss|location|cne|dpm|rilhook|data[.]|embms", path, re.I):
        return "exclude optional connectivity stack pending feature evidence"
    if "/lib" in path:
        return "isolate native extension pending linker and ABI tests"
    if "/bin/" in path:
        return "exclude stock utility from GSI"
    if "/etc/" in path:
        return "exclude configuration without confirmed consumer"
    return "exclude stock app, overlay or framework pending platform compatibility"


def main(images, stage, output):
    P["check"](stage)
    path = P["verified"](images / "components.jsonl", P["R"]["GSI"]["LOCK"]["components.jsonl"])
    excluded = set(json.loads((stage / "excluded-stock.json").read_text()))
    consumers = defaultdict(list)
    providers = defaultdict(list)
    stock = {}
    for row in map(json.loads, path.read_text().splitlines()):
        name = row["path"]
        if row["source"] == "stock" and name in excluded:
            stock[name] = row
        if row["source"] != "gsi" and row["partition"] != "vendor":
            continue
        abi = row["architecture"]
        providers[abi, Path(name).name].append(name)
        if isinstance(row["dependencies"], list):
            for lib in row["dependencies"]:
                consumers[abi, lib].append(name)
    require(len(excluded) == 974 and excluded == stock.keys(), "stock inventory mismatch")
    report = {}
    for name, row in sorted(stock.items()):
        key = row["architecture"], Path(name).name
        used = consumers[key] if name.endswith(".so") else []
        other = providers[key]
        report[name] = dict(sha256=row["sha256"], architecture=key[0],
                            disposition=disposition(name, row), service=row["init_service"],
                            dependencies=row["dependencies"], target=row.get("target"),
                            consumers=used, alternatives=other)
        if used and not other:
            print("No matching provider", name, len(used))
    print(Counter(r["disposition"] for r in report.values()))
    print("Native paths with consumers", sum(bool(r["consumers"]) for r in report.values()))
    with output.open("x") as out:
        json.dump(report, out, indent=2, sort_keys=True)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
