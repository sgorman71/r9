"""Prepare verified public artifacts for the opt-in, nonflashable Android 14 candidate."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
I = runpy.run_path(str(HERE / "fiio/integrated.py"))
B = runpy.run_path(str(HERE / "r9-boot.py"))


def prepare(boot, apk, certificate, tools, out):
    if out.exists():
        raise ValueError("use a fresh candidate bundle directory")
    image = (boot / "boot.img").read_bytes()
    evidence = json.loads((boot / "boot.json").read_text())
    kernel = B["RGB"]["unpack"](image)
    line = B["command_line"](image).split()
    if (B["sha"](image) != evidence["sha256"] or len(image) != 67108864 or
            evidence["rgb_sha256"] != B["RGB_SHA"] or
            evidence["stock_sha256"] != B["RGB"]["STOCK"] or
            B["sha"](kernel) != "b6b7172bd89da3849440a54c58cb2f695aaf336ce8ce6a124dd5af558e15dde1" or
            [w for w in line if w.startswith((b"androidboot.selinux=", b"enforcing="))] !=
            [b"androidboot.selinux=enforcing"]):
        raise ValueError("boot is not the reviewed RGB kernel with enforcing configuration")
    cert = certificate.read_bytes()
    signer = subprocess.check_output([tools / "apksigner", "verify", "--print-certs", apk], text=True)
    matches = re.findall(r"Signer #\d+ certificate SHA-256 digest: ([0-9a-f]+)", signer)
    if matches != [hashlib.sha256(cert).hexdigest()]:
        raise ValueError("APK signer does not match supplied public certificate")
    badging = subprocess.check_output([tools / "aapt2", "dump", "badging", apk], text=True)
    if not re.search(r"^package: name='" + re.escape(I["PACKAGE"]) + r"'", badging, re.M):
        raise ValueError("unexpected candidate APK package")
    permissions = set(re.findall(r"^uses-permission: name='([^']+)'", badging, re.M))
    if permissions != {"android.permission.RECEIVE_BOOT_COMPLETED", "android.permission.FOREGROUND_SERVICE",
                       "android.permission.FOREGROUND_SERVICE_SPECIAL_USE"}:
        raise ValueError("unexpected candidate APK permissions")
    # Check the binary manifest, rather than assuming the APK came from our script.
    manifest = subprocess.check_output([tools / "aapt2", "dump", "xmltree", apk,
                                       "--file", "AndroidManifest.xml"], text=True)
    if "foregroundServiceType" not in manifest or "PROPERTY_SPECIAL_USE_FGS_SUBTYPE" not in manifest:
        raise ValueError("candidate foreground-service declaration missing")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir(mode=0o700)
        files = {}
        for name, source in {"boot.img": boot / "boot.img", "boot.json": boot / "boot.json",
                             "rgb-lab.apk": apk, "rgb-cert.der": certificate}.items():
            shutil.copyfile(source, stage / name)
            files[name] = dict(bytes=source.stat().st_size, sha256=I["sha"](source.read_bytes()))
        report = dict(schema=1, id=I["IDENTITY"], files=files, vndk=31, fcm=4,
                      abis=["arm64", "arm"], signed=False, flashable=False,
                      rgb_apk_signature_verified=True, rgb_signer_sha256=I["sha"](cert),
                      boot_runtime_enforcement_verified=False, blockers=I["BLOCKERS"],
                      implementation=I["implementation"]())
        (stage / "candidate.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
        I["Bundle"](stage)
        stage.rename(out)
    print("Prepared verified offline candidate bundle", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("boot", "apk", "certificate", "tools", "out"):
        parser.add_argument(name, type=lambda p: Path(p).resolve())
    prepare(**vars(parser.parse_args()))
