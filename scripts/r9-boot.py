"""Build an offline enforcing boot candidate from the two reviewed R9 A12 images."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RGB = runpy.run_path(str(ROOT / "kernel/android-12/build.py"))
RGB_SHA = "980b74e08bbb486b889b4d83f027fd591f9485b6cdec71130975ebb06ffa176d"
CMDLINE = ((64, 576), (608, 1632))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def command_line(image):
    return b" ".join(image[a:b].split(b"\0", 1)[0] for a, b in CMDLINE).strip()


def enforcing_line(line):
    words = line.split()
    settings = [w for w in words if w.startswith((b"androidboot.selinux=", b"enforcing="))]
    if settings != [b"androidboot.selinux=permissive"]:
        raise ValueError("expected exactly one reviewed SELinux boot argument")
    return b" ".join(b"androidboot.selinux=enforcing" if w == settings[0] else w for w in words)


def build(stock, rgb):
    if sha(stock) != RGB["STOCK"] or sha(rgb) != RGB_SHA:
        raise ValueError("requires exact pinned Android 12 stock and reviewed RGB boot images")
    stock_kernel, kernel = RGB["unpack"](stock), RGB["unpack"](rgb)
    if command_line(stock) != command_line(rgb):
        raise ValueError("reviewed RGB image changed the stock command line")
    line = enforcing_line(command_line(rgb))
    if len(line) >= CMDLINE[0][1] - CMDLINE[0][0]:
        raise ValueError("candidate command line exceeds the first boot-header field")
    image = bytearray(rgb)
    for a, b in CMDLINE:
        image[a:b] = bytes(b - a)
    image[CMDLINE[0][0]:CMDLINE[0][0] + len(line)] = line
    offset = RGB["DIGEST"]
    image[offset:offset + 32] = RGB["digest"](image)
    if RGB["unpack"](image) != kernel:
        raise ValueError("candidate changed the reviewed RGB kernel")
    allowed = [*CMDLINE, (offset, offset + 32)]
    changed = [i for i, (a, b) in enumerate(zip(rgb, image)) if a != b]
    if not changed or any(not any(a <= i < b for a, b in allowed) for i in changed):
        raise ValueError("unexpected change outside command line and embedded boot digest")
    result = bytes(image)
    return result, dict(schema=1, stock_sha256=sha(stock), rgb_sha256=sha(rgb),
                        sha256=sha(result), bytes=len(result),
                        stock_kernel_sha256=sha(stock_kernel), rgb_kernel_sha256=sha(kernel),
                        command_line=line.decode("ascii"),
                        changed_regions=[[a, b] for a, b in allowed],
                        selinux_boot_argument="enforcing", runtime_enforcement_verified=False,
                        signed=False, flashable=False,
                        limitations=["No matching top-level AVB chain or device trust validation",
                                     "No Android 14 hardware boot or policy-load validation"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("stock", "rgb", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("use a fresh output directory")
    image, report = build(args.stock.read_bytes(), args.rgb.read_bytes())
    # Publish the image and its evidence together; never overwrite an old candidate.
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        stage = Path(tmp) / "candidate"
        stage.mkdir(mode=0o700)
        (stage / "boot.img").write_bytes(image)
        (stage / "boot.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
        (stage / "SHA256SUMS").write_text(f"{report['sha256']}  boot.img\n")
        stage.rename(args.out)
    print(report["sha256"], args.out / "boot.img")


if __name__ == "__main__":
    main()
