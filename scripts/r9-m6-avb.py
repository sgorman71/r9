"""Build a private, provisional candidate.2 AVB chain. Never access a device."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
L = runpy.run_path(str(HERE / "r9-m6-layout.py"))
require, verify = L["require"], L["verify"]
AVB = runpy.run_path(str(HERE / "r9-image.py"))["AVB"]
RGB = runpy.run_path(str(HERE / "r9-boot.py"))["RGB_SHA"]
APK = "5fcc5cffb01bc651255f4ff58fb3fdc866a964cb2f385c791819f1552fe13800"
STOCK = json.loads((HERE / "r9-inputs.json").read_text())["stock"]["partitions"]
PARTS = {"vbmeta_system": ("system", "system_ext", "product"),
         "vbmeta": ("boot", "dtbo", "recovery", "vendor")}
# Stock reference values only. The parent assigns the child to location 2.
INDEX = {"vbmeta": 0, "vbmeta_system": 1644019200}
KEY = {"vbmeta": "root", "vbmeta_system": "system"}
GSI = "Android/aosp_arm64/generic_arm64:14/UQ1A.231205.015/11084887:user/release-keys"
FINGERPRINT = {"system": "fiio/r9/r9:14/R9A14.2/r9-a14-candidate.2:user/dev-keys",
               "system_ext": GSI, "product": GSI,
               "vendor": "qti/R9/sdm660_64:12/SKQ1.220319.001/FiiO11051208:user/release-keys"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(tool, *args):
    return subprocess.check_output([sys.executable, "-B", tool, *args], text=True)


def parse(api, path):
    image = api["ImageHandler"](str(path), read_only=True)
    with image._image:  # The pinned ImageHandler has no public close method.
        _, header, descriptors, _ = api["Avb"]()._parse_image(image)
    return header, descriptors


def validate(api, directory, name):
    image = directory / (name + ".img")
    header, desc = parse(api, image)
    require((header.algorithm_type, header.flags, header.rollback_index,
             header.rollback_index_location) == (2 if name == "vbmeta" else 1, 0, INDEX[name], 0),
            "unexpected algorithm, flags or rollback")
    require(image.stat().st_size == STOCK[name]["bytes"], "unexpected reference size")
    payloads = [d for d in desc if isinstance(d, (api["AvbHashDescriptor"], api["AvbHashtreeDescriptor"]))]
    require(sorted(d.partition_name for d in payloads) == sorted(PARTS[name]), "descriptor coverage")
    for d in payloads:
        _, source = parse(api, directory / (d.partition_name + ".img"))
        require(not d.flags and any(s.encode() == d.encode() for s in source), "descriptor mismatch")
    chains = [d for d in desc if isinstance(d, api["AvbChainPartitionDescriptor"])]
    require(len(chains) == int(name == "vbmeta"), "chain count")
    if chains:
        child = chains[0]
        require(child.partition_name == "vbmeta_system" and child.rollback_index_location == 2
                and child.public_key == (directory / "system.avbpubkey").read_bytes(), "chain binding")
    require(all(isinstance(d, api["AvbPropertyDescriptor"]) or d in payloads or d in chains
                for d in desc), "unexpected descriptor")


def sign(tool, directory, keys, name, output):
    args = ["make_vbmeta_image", "--output", output, "--padding_size", "4096",
            "--key", keys / (KEY[name] + ".pem"), "--rollback_index", str(INDEX[name]),
            "--algorithm", "SHA256_RSA4096" if name == "vbmeta" else "SHA256_RSA2048"]
    if name == "vbmeta":
        args += ["--chain_partition", "vbmeta_system:2:system.avbpubkey"]
    for part in PARTS[name]:
        args += ["--include_descriptors_from_image", directory / (part + ".img")]
        if part in FINGERPRINT:
            props = {"fingerprint": FINGERPRINT[part], "os_version": "12" if part == "vendor" else "14",
                     "security_patch": "2022-02-05" if part == "vendor" else "2023-12-05"}
            for key, value in props.items():
                args += ["--prop", f"com.android.build.{part}.{key}:{value}"]
    subprocess.run([sys.executable, "-B", tool, *args], cwd=directory, check=True)


def build(log, candidate, restore, keys, out):
    require(not out.exists() and not out.is_symlink(), "use a fresh output")
    require(not keys.is_relative_to(HERE.parent) and keys.is_dir() and not keys.stat().st_mode & 0o077,
            "use a private key directory outside Git")
    tool = restore / "avbtool.py"
    verify(tool, AVB)
    api = runpy.run_path(str(tool))
    layout = L["check"](log, candidate)
    require(layout["candidate_sha256"] == L["CANDIDATE2"], "candidate.2 required")
    for part in ("dtbo", "recovery", "boot", *PARTS):
        verify(restore / "stock" / (part + ".img"), STOCK[part]["sha256"], STOCK[part]["bytes"])
    verify(restore / "a12-rgb.img", RGB)
    verify(restore / "rgb-lab-release.apk", APK)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp) / "chain"
        work.mkdir(mode=0o700)
        for key in KEY.values():
            pem = keys / (key + ".pem")
            require(pem.is_file() and not pem.is_symlink() and not pem.stat().st_mode & 0o077,
                    "private signing key required")
            run(tool, "extract_public_key", "--key", pem, "--output", work / (key + ".avbpubkey"))
        links = []
        for name, parts in PARTS.items():
            for part in parts:
                src = restore / "stock" if part in ("dtbo", "recovery") else candidate
                link = work / (part + ".img")
                link.symlink_to(src / link.name)
                links.append(link)
            image = work / (name + ".img")
            sign(tool, work, keys, name, image)
            replay = Path(tmp) / image.name
            sign(tool, work, keys, name, replay)
            require(image.read_bytes() == replay.read_bytes(), "non-reproducible " + name)
            validate(api, work, name)
            # verify_image --follow_chain_partitions would pass the root key to
            # the child. Verify each level under its own key and bind the chain.
            args = ["verify_image", "--image", image, "--key", keys / (KEY[name] + ".pem")]
            if name == "vbmeta":
                args += ["--expected_chain_partition", "vbmeta_system:2:" + str(work / "system.avbpubkey")]
            run(tool, *args)
            (work / (name + ".txt")).write_text(run(tool, "info_image", "--image", image))
        digest = run(tool, "calculate_vbmeta_digest", "--image", work / "vbmeta.img",
                     "--hash_algorithm", "sha256").strip()
        for link in links:
            link.unlink()
        fallback = work / "android12-return"
        fallback.mkdir()
        for file in ("rgb-lab-release.apk", "a12-rgb.img", "stock/boot.img"):
            shutil.copyfile(restore / file, fallback / Path(file).name)
        layout.update(L["transition"](log.read_text(), layout, work))
        layout["blockers"][-1] = "live A references, device trust, rollback, recovery and B reprovisioning unverified"
        report = dict(schema=1, signed_metadata=True, device_trust_verified=False, flashable=False,
                      live_a_verified=False, stored_rollback_known=False, rollback_reference={"0": 0, "2": INDEX["vbmeta_system"]},
                      provisional_stock={p: STOCK[p] for p in ("recovery", "dtbo")}, descriptors=PARTS,
                      vbmeta_digest_sha256=digest, layout=layout, avbtool_sha256=AVB,
                      files={str(p.relative_to(work)): sha(p) for p in sorted(work.rglob("*")) if p.is_file()})
        (work / "review.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        (work / "SHA256SUMS").write_text("".join(f"{sha(p)}  {p.relative_to(work)}\n"
                                                 for p in sorted(work.rglob("*")) if p.is_file()))
        work.rename(out)
        print("Verified both signed metadata images and seven payloads. NO-GO for installation.")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("log", "candidate", "restore", "keys", "out"):
        parser.add_argument(arg, type=lambda x: Path(x).absolute())
    args = parser.parse_args()
    args.keys = args.keys.resolve()
    build(**vars(args))
