"""Stage only the pinned ARM64 runtime and resolved service scripts."""
import json
import mmap
from pathlib import Path
import runpy
import shutil
import sys

here = Path(__file__).resolve().parent
P = runpy.run_path(str(here.parent / "r9-partitions.py"))
verify = P["verified"]
images, stage, root = map(Path, sys.argv[1:])
P["check"](stage)
pins = json.loads(verify(here.parent / "r9-inputs.json", P["R"]["GSI"]["LOCK"]["r9-inputs.json"]).read_text())
inventory = verify(images / "components.jsonl", P["R"]["GSI"]["LOCK"]["components.jsonl"])
gsi = {r["path"]: r for r in map(json.loads, inventory.read_text().splitlines()) if r["source"] == "gsi"}
wanted = set()


def include(path):
    if path in wanted or gsi[path]["kind"] == "link":
        return
    wanted.add(path)
    for dep in gsi[path]["dependencies"]:
        include("/system/lib64/" + dep)


for binary in ("sh", "cmd", "dumpsys", "toybox", "logcat", "toolbox"):
    include("/system/bin/" + binary)
for source, part, paths in (("gsi", "system", wanted), ("stock", "vendor", {"/vendor/bin/sh", "/vendor/bin/toolbox"})):
    image = verify(images / source / (part + ".img"), pins[source]["partitions"][part]["sha256"])
    with image.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        fs = P["M"]["Ext4"](mm)
        for name in paths:
            dest = root / name[1:]
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(fs.content(fs.inode(P["locate"](fs, name.removeprefix("/vendor")[1:].split("/")))))
            dest.chmod(0o755)
for service in json.loads((stage / "bindings.json").read_text()).values():
    path = service["executable"][1:]
    shutil.copyfile(stage / "overlay" / path, root / path)
    (root / path).chmod(0o755)
    for name, command in service["commands"].items():
        original = verify(root / command["source"][1:], command["sha256"])
        if "/r9-" in name:
            shutil.copy(original, root / name[1:])
