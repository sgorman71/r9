"""Check the saved M6 audit against the reviewed offline candidate. No device I/O."""
import argparse
import hashlib
import json
from pathlib import Path
import re

# Pin only the two lpdump sections, never USB identifiers or an entire private log.
MAPS = ("84d7718fc0bc9f3a48f80196588a27e87935825acbb37aa2f21a669c926c3047",
        "7f3898f1bdcf66821d59f6ccdcbc7837dab805571c0aba077310ba649a9f2447")
ORIGINAL_MANIFEST = "18e3b03cf8e2d90effbb8cf9f80aac829f80c60e37a98fdf558caf23b8be5def"
ORIGINAL_RECEIPT = "08c8ff0af0a730b822f593b38b9c368660bfe5602a7240599ef0f6fb5400d49f"
CANDIDATE2 = "cb424327ff7eb768a389a9d829584791fbe6e9eaaffb764e8c4e9abe637a708f"
REVIEWED = {
    ORIGINAL_MANIFEST: ORIGINAL_RECEIPT,
    CANDIDATE2:
        "65f9230e9ccae971b78173a435e902e0603a924504cf47d62d03b5f9eb8d947f",
}
PARTS = ("system", "product", "vendor", "system_ext")
SECTOR = 512
ALIGN = 2048  # hypothetical 1 MiB start alignment, not measured device geometry


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify(path, digest, size=None):
    require(path.is_file() and not path.is_symlink(), "missing or linked " + path.name)
    if size is not None:
        require(path.stat().st_size == size, "wrong size " + path.name)
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 << 20), b""):
            h.update(chunk)
    require(h.hexdigest() == digest, "changed " + path.name)


def audit(text):
    for key, value in {"ro.product.model": "FiiO R9", "ro.boot.slot_suffix": "_b",
                       "ro.build.version.incremental": "eng.FiiO.20241105.121144",
                       "ro.boot.flash.locked": "0", "sys.boot_completed": "1"}.items():
        require(re.findall("^" + re.escape(key) + "=(.*)$", text, re.M) == [value], key)
    updater = re.findall(r"^Updater (.*)$", text, re.M)
    require(len(updater) == 1 and re.search(r"\bUPDATE_STATUS_IDLE\b", updater[0]), "updater")
    blocks = re.findall(r"^>>> lpdump --slot=(\d+)\n(.*?)\nexit=0$", text, re.M | re.S)
    require(text.count(">>> lpdump") == len(blocks) == 2, "incomplete metadata")
    occupied = []
    for i, (slot, block) in enumerate(blocks):
        require(slot == str(i) and hashlib.sha256(block.encode()).hexdigest() == MAPS[i],
                "unreviewed metadata slot " + str(i))
        for start, end, name in re.findall(r"^super: (\d+) \.\. (\d+): (\w+) ", block, re.M):
            occupied.append((int(start), int(end), name))
    limit = int(re.search(r"Name: qti_dynamic_partitions_a\n  Maximum size: (\d+)", block)[1])
    return occupied, limit


def project(occupied, limit, sizes):
    require(set(sizes) == set(PARTS), "unexpected partition set")
    require(sum(sizes.values()) <= limit, "A group overflow")
    # Use the intersection of the two observed gaps. Keep even the old A
    # sectors reserved in this model. Never combine the two B partition tables.
    cursor = max(end for _, end, name in occupied if name.endswith("_a"))
    boundary = min(start for start, _, name in occupied if name.endswith("_b"))
    rows = {}
    for part in PARTS:
        require(sizes[part] > 0 and sizes[part] % 4096 == 0, "invalid image size")
        start = (cursor + ALIGN - 1) // ALIGN * ALIGN
        cursor = start + sizes[part] // SECTOR
        require(cursor <= boundary, "crosses B boundary")
        require(all(cursor <= lo or start >= hi for lo, hi, _ in occupied), "occupied extent")
        rows[part + "_a"] = [start, cursor]
    return dict(decision="NO-GO", model="saved maps only, half-open sectors",
                sector_bytes=SECTOR, assumed_alignment_sectors=ALIGN, proposed=rows,
                tail_before_b_bytes=(boundary - cursor) * SECTOR,
                group_headroom_bytes=limit - sum(sizes.values()),
                blockers=["third metadata slot and snapshot state unknown",
                          "allocator placement and active B preservation unproven",
                          "AVB chain, recovery and shared userdata unresolved"])


def transition(text, layout, chain):
    """Model a replacement map against the recorded active slot, never publish it."""
    occupied, limit = audit(text)
    active = text.split(">>> lpdump --slot=1\n")[1].split("\nexit=0")[0]
    keep = {name: [int(lo), int(hi)] for lo, hi, name in
            re.findall(r"^super: (\d+) \.\. (\d+): (\w+_b) ", active, re.M)}
    require(set(keep) == {part + "_b" for part in PARTS}, "incomplete B map")
    proposed = layout["proposed"]
    require(set(proposed) == {part + "_a" for part in PARTS}, "A-only targets required")
    sizes = {name[:-2]: (hi - lo) * SECTOR for name, (lo, hi) in proposed.items()}
    require(project(occupied, limit, sizes)["proposed"] == proposed, "unreviewed placement")
    for name, sectors in (("super", 25165824), ("boot_a", 131072), ("vbmeta_a", 128)):
        values = re.findall(r"^" + name + r" sectors \(512 bytes\)\n(\d+)$", text, re.M)
        require(values == [str(sectors)], "physical geometry mismatch " + name)
    require((chain / "vbmeta.img").stat().st_size <= 65536, "vbmeta_a overflow")
    return dict(retain_b=keep, replace_a_group_only=True,
                physical_targets_bytes={"boot_a": 67108864, "vbmeta_a": (chain / "vbmeta.img").stat().st_size,
                                        "vbmeta_system_a": (chain / "vbmeta_system.img").stat().st_size},
                vbmeta_system_a_capacity_verified=False, shared_super_publication_verified=False)


def reviewed_pair(root):
    # Keep candidate.1 available as the MLS failure control. Never mix receipts.
    manifest = root / "candidate.json"
    require(manifest.is_file() and not manifest.is_symlink() and manifest.stat().st_size < 65536,
            "missing or invalid manifest")
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    require(digest in REVIEWED, "unreviewed candidate")
    verify(root / "verification.json", REVIEWED[digest])
    return digest


def check(log, root):
    occupied, limit = audit(log.read_text())
    manifest = reviewed_pair(root)
    info = json.loads((root / "candidate.json").read_text())
    proof = json.loads((root / "verification.json").read_text())
    require(proof["candidate_manifest_sha256"] == manifest and info["group"]["bytes"] == limit,
            "receipt or group mismatch")
    sizes = {}
    for part, row in info["partitions"].items():
        require(row["sha256"] == proof["images"][part], "receipt image mismatch")
        sizes[part] = row["expanded_bytes"]
        verify(root / (part + ".img"), row["sha256"], sizes[part])
    for name, row in info["files"].items():
        verify(root / name, row["sha256"], row["bytes"])
    return dict(project(occupied, limit, sizes), candidate_sha256=manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.log, args.candidate), indent=2))
    except (OSError, ValueError) as exc:
        parser.error("NO-GO: " + str(exc))
