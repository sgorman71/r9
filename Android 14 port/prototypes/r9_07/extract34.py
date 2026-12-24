from dissect.extfs import ExtFS
from dissect.util.stream import RangeStream
from pathlib import Path
import hashlib

image = open("arm64-v8a/system.img", "rb")
fs = ExtFS(RangeStream(image, 6144 * 512, 1667712 * 512))
import io, zipfile, subprocess, re

apex = zipfile.ZipFile(
    io.BytesIO(fs.get("/system/apex/com.android.runtime.apex").open().read())
)
rt = ExtFS(io.BytesIO(apex.read("apex_payload.img")))
dest = Path("guest/system/lib64")
dest.mkdir(parents=True, exist_ok=True)
linker = Path("guest/system/bin/linker64")
linker.parent.mkdir(exist_ok=True)
linker.write_bytes(rt.get("/bin/linker64").open().read())
linker.chmod(0o755)
todo = [
    "libhidlbase.so",
    "libfmq.so",
    "libutils.so",
    "libcutils.so",
    "libc++.so",
    "libbase.so",
    "liblog.so",
    "libbinder.so",
]
done = set()
while todo:
    name = todo.pop()
    if name in done:
        continue
    done.add(name)
    data = (
        (
            rt.get("/lib64/bionic/" + name)
            if name in ["libc.so", "libm.so", "libdl.so", "libdl_android.so"]
            else fs.get("/system/lib64/" + name)
        )
        .open()
        .read()
    )
    assert data.startswith(b"\x7fELF"), name
    path = dest / name
    path.write_bytes(data)
    print(hashlib.sha256(data).hexdigest(), name)
    todo.extend(
        re.findall(
            r"Shared library: \[(.*?)\]",
            subprocess.check_output(["readelf", "-d", path], text=True),
        )
    )
