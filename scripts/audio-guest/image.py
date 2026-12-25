"""Stage pinned audio and VINTF regressions directly from the M4 images."""
from pathlib import Path
import json
import mmap
import runpy
import sys
import zlib

HERE = Path(__file__).resolve().parent
M = runpy.run_path(str(HERE.parent / "r9-image.py"))
P = M["P"]
images, build, tools, dest = (Path(p).resolve() for p in sys.argv[1:])
dest.mkdir(mode=0o700)
(dest / "tools").symlink_to(tools, target_is_directory=True)
pins = json.loads(M["verify"](HERE.parent / "r9-inputs.json",
                             M["G"]["LOCK"]["r9-inputs.json"]).read_text())["stock"]["partitions"]
runtime = {p: sha for sha, p in (s.split() for s in (HERE / "runtime.sha256").read_text().splitlines())}
for part, tree in [("system", "gsi/system"), ("system_ext", "gsi/system/system_ext"),
                   ("vendor", "vendor"), ("system", "system/system"), ("system_ext", "system_ext")]:
    stock = tree in ("system/system", "system_ext")
    path = (images / "stock" if stock else build) / (part + ".img")
    if stock:
        M["verify"](path, pins[part]["sha256"])
    with path.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        fs = P["M"]["Ext4"](mm)
        for name, meta, inode in P["entries"](fs):
            if meta[0] >> 12 != 8:
                continue
            relative = name.removeprefix("/system/") if part == "system" else name[1:]
            if relative.startswith("etc/vintf/") and relative.endswith(".xml"):
                xml = dest / "inputs" / tree / relative
                xml.parent.mkdir(exist_ok=True, parents=True)
                xml.write_bytes(fs.content(inode))
            key = name[1:]
            if tree.startswith("gsi/") and key in runtime:
                target = dest / "android" / key
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_bytes(fs.content(inode))
                M["verify"](target, runtime.pop(key))
M["require"](not runtime, str(runtime))
boot = M["verify"](images / "stock/boot.img", pins["boot"]["sha256"])
(dest / "inputs/kernel").write_bytes(zlib.decompress(boot.read_bytes()[4096:], 31))
