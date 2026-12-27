"""Rehearse candidate.2 on disposable host files only. Never authorizes installation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile

M = runpy.run_path(str(Path(__file__).with_name("r9-m6-avb.py")))
L, require, verify = M["L"], M["require"], M["verify"]
REVIEW = "ec5dc7965dbda5c946079b7867d9a193a53482fbc867b3ada0e4d7a4345ce4ed"
SECTOR = L["SECTOR"]
SUPER = 25165824 * SECTOR
# Child capacity comes from the subsequent fastbootd check, not the old audit.
CAPACITY = {"boot_a": 67108864, "vbmeta_system_a": 65536, "vbmeta_a": 65536}


def baseline(text):
    occupied, limit = L["audit"](text)
    for key, expected in {"ro.build.version.release": "12", "ro.vndk.version": "31",
                          "ro.boot.dynamic_partitions": "true", "ro.build.ab_update": "true",
                          "ro.boot.vbmeta.device_state": "unlocked",
                          "ro.boot.verifiedbootstate": "orange"}.items():
        require(re.findall("^" + re.escape(key) + "=(.*)$", text, re.M) == [expected], key)
    require(re.findall(r"UPDATE_STATUS_\w+", text) == ["UPDATE_STATUS_IDLE"], "ambiguous updater")
    old = {(lo, hi) for lo, hi, name in occupied if name.endswith("_a")}
    return sum(hi - lo for lo, hi in old) * SECTOR, limit


def plan(log, candidate, restore, chain):
    receipt = chain / "review.json"
    verify(receipt, REVIEW)
    review = json.loads(receipt.read_text())
    for file, digest in review["files"].items():
        verify(chain / file, digest)
    verify(restore / "avbtool.py", M["AVB"])
    for part, row in M["STOCK"].items():
        verify(restore / "stock" / (part + ".img"), row["sha256"], row["bytes"])

    text = log.read_text()
    old, limit = baseline(text)
    layout = L["check"](log, candidate)
    layout.update(L["transition"](text, layout, chain))
    for field in ("candidate_sha256", "proposed", "retain_b", "physical_targets_bytes",
                  "group_headroom_bytes", "tail_before_b_bytes"):
        require(layout[field] == review["layout"][field], "review mismatch " + field)
    info = json.loads((candidate / "candidate.json").read_text())
    physical = {}
    for name, capacity in CAPACITY.items():
        file = name[:-2] + ".img"
        size = ((candidate if name == "boot_a" else chain) / file).stat().st_size
        require(0 < size <= capacity and size == layout["physical_targets_bytes"][name],
                "physical size " + name)
        digest = (info["files"][file]["sha256"] if name == "boot_a" else review["files"][file])
        physical[name] = dict(bytes=size, capacity=capacity, sha256=digest)

    table = {}
    for slot, rows in (("b", layout["retain_b"]), ("a", layout["proposed"])):
        for name, (lo, hi) in rows.items():
            part = name[:-2]
            source = M["STOCK"][part] if slot == "b" else info["partitions"][part]
            size = source["bytes" if slot == "b" else "expanded_bytes"]
            require(size == (hi - lo) * SECTOR, "extent mismatch " + name)
            table[name] = dict(start=lo, end=hi, bytes=size, sha256=source["sha256"],
                               group="qti_dynamic_partitions_" + slot, attributes="readonly")
    headroom = limit - sum(row["bytes"] for name, row in table.items() if name.endswith("_a"))
    require(headroom == layout["group_headroom_bytes"] and old > headroom, "group accounting")
    return dict(schema=1, decision="NO-GO", flashable=False, scope="temporary host files only",
                candidate_sha256=layout["candidate_sha256"], review_sha256=REVIEW,
                stock_images_verified=len(M["STOCK"]), sector_bytes=SECTOR, super_bytes=SUPER,
                simulated_linear_extents_end_exclusive=table, physical_a_in_order=physical,
                group_headroom_bytes=layout["group_headroom_bytes"],
                simultaneous_a_overflow_bytes=old - headroom,
                group_limit_bytes=limit, gap_remaining_bytes=layout["tail_before_b_bytes"],
                blockers=["Unseen metadata slot 2 and backup copies, no safe publication or device readback",
                          "A firmware, recovery and DTBO identity unknown",
                          "Device key acceptance and rollback floors unknown",
                          "Automatic fallback, clean reset and Android 12 secure state unproven"],
                interruption=["Before publication: stop with B active, no reset",
                              "Publication uncertain: remain in recovery, compare all copies before boot",
                              "Possible A data access: prevent B opening migrated data, require clean return"])


def transfer(stream, size, output=None):
    digest = hashlib.sha256()
    while size:
        block = stream.read(min(size, 4 << 20))
        require(block, "short read")
        if output is not None:
            require(output.write(block) == len(block), "short write")
        digest.update(block)
        size -= len(block)
    return digest.hexdigest()


def stage(disk, source, row):
    disk.seek(row["start"] * SECTOR)
    with source.open("rb") as src:
        require(transfer(src, row["bytes"], disk) == row["sha256"] and not src.read(1),
                "staging input changed")


def readback(disk, row, output=None):
    disk.seek(row["start"] * SECTOR)
    require(transfer(disk, row["bytes"], output) == row["sha256"], "readback mismatch")


def protected(disk, rows):
    # Include every byte outside A, even alignment gaps, old A and metadata space.
    cursor = 0
    hashes = []
    for row in sorted(rows, key=lambda r: r["start"]):
        start, end = row["start"] * SECTOR, row["end"] * SECTOR
        require(cursor <= start < end <= SUPER and end - start == row["bytes"], "invalid span")
        disk.seek(cursor)
        hashes.append(transfer(disk, start - cursor))
        cursor = end
    disk.seek(cursor)
    hashes.append(transfer(disk, SUPER - cursor))
    return hashes


def simulate(work, table, candidate, stock):
    a = {k: v for k, v in table.items() if k.endswith("_a")}
    b = {k: v for k, v in table.items() if k.endswith("_b")}
    for slot, rows in (("a", a), ("b", b)):
        require(set(rows) == {part + "_" + slot for part in L["PARTS"]}, "incomplete slot " + slot)
    with tempfile.TemporaryFile(dir=work) as disk:
        disk.truncate(SUPER)
        for name, row in b.items():
            stage(disk, stock / (name[:-2] + ".img"), row)
        before = protected(disk, a.values())
        for name, row in a.items():
            stage(disk, candidate / (name[:-2] + ".img"), row)
        require(protected(disk, a.values()) == before, "protected bytes changed")
        for row in b.values():
            readback(disk, row)
        for name, row in a.items():
            with (work / (name[:-2] + ".img")).open("xb") as out:
                readback(disk, row, out)


def replay(work, candidate, restore, chain, report):
    tool = restore / "avbtool.py"
    api = runpy.run_path(str(tool))
    for part in ("dtbo", "recovery"):
        file = part + ".img"
        shutil.copyfile(restore / "stock" / file, work / file)
        verify(work / file, M["STOCK"][part]["sha256"])
    for name, row in report["physical_a_in_order"].items():
        file = name[:-2] + ".img"
        shutil.copyfile((candidate if name == "boot_a" else chain) / file, work / file)
        verify(work / file, row["sha256"], row["bytes"])
    shutil.copyfile(chain / "system.avbpubkey", work / "system.avbpubkey")
    for name, key in M["KEY"].items():
        M["validate"](api, work, name)
        image = work / (name + ".img")
        header, _ = M["parse"](api, image)
        start = header.SIZE + header.authentication_data_block_size + header.public_key_offset
        require(image.read_bytes()[start:start + header.public_key_size] ==
                (chain / (key + ".avbpubkey")).read_bytes(), "wrong embedded key")
        args = ["verify_image", "--image", image]
        if name == "vbmeta":
            args.extend(["--expected_chain_partition", "vbmeta_system:2:" + str(work / "system.avbpubkey")])
        M["run"](tool, *args)
    digest = M["run"](tool, "calculate_vbmeta_digest", "--image", work / "vbmeta.img",
                      "--hash_algorithm", "sha256").strip()
    require(digest == json.loads((chain / "review.json").read_text())["vbmeta_digest_sha256"],
            "combined digest mismatch")
    return digest


def rehearse(log, candidate, restore, chain):
    report = plan(log, candidate, restore, chain)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        simulate(work, report["simulated_linear_extents_end_exclusive"], candidate, restore / "stock")
        report["provisional_avb_digest"] = replay(work, candidate, restore, chain, report)
    report.update(host_readback="passed", protected_host_bytes_unchanged=True,
                  metadata_publication_tested=False, live_device_verified=False)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("log", "candidate", "restore", "chain"):
        parser.add_argument(arg, type=lambda x: Path(x).absolute())
    try:
        print(json.dumps(rehearse(**vars(parser.parse_args())), indent=2))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error("NO-GO: " + str(exc))
