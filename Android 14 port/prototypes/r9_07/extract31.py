"""Use the local R9 beta system and vendor images. Copy only ELF dependencies."""

import hashlib, re, subprocess, sys
from pathlib import Path
from dissect.extfs import ExtFS

base = Path(sys.argv[1])
system, vendor = [ExtFS((base / (p + ".img")).open("rb")) for p in ("system", "vendor")]
lib = Path("guest/system/lib")
lib.mkdir(parents=True, exist_ok=True)


def copy(path, node, source):
    data = node.open().read()
    assert data[:5] == b"\x7fELF\x01" and data[18:20] == b"\x28\0", source
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(hashlib.sha256(data).hexdigest(), source)


runtime = "/system/apex/com.android.runtime/"
link = Path("guest/system/bin/linker")
copy(link, system.get(runtime + "bin/linker"), runtime + "bin/linker")
link.chmod(0o755)
locations = [
    (system, runtime + "lib/bionic"),
    (vendor, "/lib/hw"),
    (vendor, "/lib"),
    (system, "/system/apex/com.android.vndk.current/lib"),
    (system, "/system/lib"),
]
dirs = [(d, fs.get(d).listdir()) for fs, d in locations]
todo = ["android.hardware.audio@6.0-impl.so"]
seen = set()
while todo:
    n = todo.pop()
    if n in seen:
        continue
    seen.add(n)
    d, entries = next((d, e) for d, e in dirs if n in e)
    path = lib / n
    copy(path, entries[n], d + "/" + n)
    todo.extend(
        re.findall(
            r"Shared library: \[(.*?)\]",
            subprocess.check_output(["readelf", "-d", path], text=True),
        )
    )
