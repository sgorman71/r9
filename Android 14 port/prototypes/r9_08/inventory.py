"""Resolve ELF32 dependencies from the R9 beta. Always run in a fresh R9-08 staging directory."""

from collections import deque
from pathlib import Path
import hashlib, io, re, sys
from dissect.extfs import ExtFS
from elftools.elf.elffile import ELFFile

base = Path(sys.argv[1])
system, vendor = [ExtFS((base / (p + ".img")).open("rb")) for p in ("system", "vendor")]
main = "audio.primary.sdm660.so"
guest = Path("guest")
hw = guest / "vendor/lib/hw"
hw.mkdir(parents=True, exist_ok=True)
if (hw / "audio.primary.default.so").exists():
    raise SystemExit("Use a fresh guest without the R9-07 synthetic module")
paths = {}
for fs, d in [
    (system, "/system/apex/com.android.runtime/lib/bionic"),
    (vendor, "/lib/hw"),
    (vendor, "/lib"),
    (vendor, "/lib/soundfx"),
    (system, "/system/apex/com.android.vndk.current/lib"),
    (system, "/system/lib"),
]:
    for n, node in fs.get(d).listdir().items():
        if n.endswith(".so"):
            paths.setdefault(
                n, (("/vendor" if fs is vendor else "") + d + "/" + n, node)
            )


def read(n):
    path, node = paths[n]
    data = node.open().read()
    elf = ELFFile(io.BytesIO(data))
    assert elf.elfclass == 32 and elf["e_machine"] == "EM_ARM"
    deps = [
        t.needed for t in elf.get_section_by_name(".dynamic").iter_tags("DT_NEEDED")
    ]
    strings = elf.get_section_by_name(".rodata").data() if n == main else b""
    return (
        path,
        data,
        deps,
        set(s.decode("ascii") for s in re.findall(rb"[ -~]{4,}", strings)),
    )


def digest(d):
    return hashlib.sha256(d).hexdigest()


path, data, direct, strings = read(main)
assert (
    digest(data) == "cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78"
)
candidates = sorted(
    s
    for s in strings
    if re.fullmatch(r"[\w%+./@-]+\.so", s) and s not in direct + [main]
)
with open("candidates.tsv", "w") as out:
    print("literal", "firmware path or unresolved", sep="\t", file=out)
    for s in candidates:
        n = Path(s).name.replace("%s", "sdm660")
        print(s, paths.get(n, ("unresolved",))[0], sep="\t", file=out)
with open("references.txt", "w") as out:
    for s in sorted(strings):
        if re.fullmatch(
            r"(?:/(?:sys|proc|vendor|odm|dev|data|system)/|(?:persist|ro|vendor|audio|sys|debug)\.)[\w%+./@-]+",
            s,
        ) and not s.endswith(".so"):
            print(s, file=out)
seen = set()
with open("closure.tsv", "w") as out:
    print("group", "path", "sha256", "DT_NEEDED", sep="\t", file=out)
    for group, roots in [
        ("required", [main]),
        (
            "candidate",
            [
                Path(s).name.replace("%s", "sdm660")
                for s in candidates
                if Path(s).name.replace("%s", "sdm660") in paths
            ],
        ),
        ("observed", ["libnetd_client.so", "btaudio_offload_if.so"]),
    ]:
        q = deque(roots)
        while q:
            n = q.popleft()
            if n in seen:
                continue
            seen.add(n)
            if n not in paths:
                if group == "required":
                    raise ValueError(n)
                print(group, n, "missing", "-", file=out, sep="\t")
                continue
            path, data, deps, _ = read(n)
            print(group, path, digest(data), ",".join(deps), sep="\t", file=out)
            dest = hw / n if n == main else guest / "system/lib" / n
            if group != "required":
                dest = Path("extras") / (
                    path[1:] if path.startswith("/vendor/") else "system/lib/" + n
                )
            if dest.exists():
                assert dest.read_bytes() == data, n
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            q.extend(deps)
        print(group, "cumulative ELF names", len(seen))
print("direct", len(direct), "DL candidates", len(candidates))
