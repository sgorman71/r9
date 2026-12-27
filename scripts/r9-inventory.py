"""Offline inventory for the two pinned R9 Android 14 research inputs."""
import argparse
import bz2
import csv
import hashlib
import io
import json
import lzma
import mmap
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "Android 14 port/README.md"
UNKNOWN = "unknown"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fields(data):
    """Decode the varint and length-delimited fields used by update_engine."""
    stream = io.BytesIO(data)

    def integer():
        value = 0
        for shift in range(0, 70, 7):
            byte = stream.read(1)
            require(byte, "truncated varint")
            value |= (byte[0] & 127) << shift
            if byte[0] < 128:
                return value
        raise ValueError("invalid varint")

    result = {}
    while stream.tell() < len(data):
        key = integer()
        number, wire = divmod(key, 8)
        require(number and wire in (0, 2), "unsupported protobuf field")
        value = integer()
        if wire == 2:
            size = value
            value = stream.read(size)
            require(len(value) == size, "truncated field")
        result.setdefault(number, []).append(value)
    return result


def payload(stream):
    magic, version, length, signatures = struct.unpack(">4sQQI", stream.read(24))
    require(magic == b"CrAU" and version == 2, "expected full v2 OTA")
    manifest = fields(stream.read(length))
    return manifest, 24 + length + signatures


def reconstruct(stream, base, block, part, target):
    info = fields(part[7][0])
    codecs = {0: bytes, 1: bz2.decompress, 8: lzma.decompress}
    with target.open("xb") as out:
        out.truncate(info[1][0])
        for op in map(fields, part[8]):
            kind = op[1][0]
            require(kind in codecs and len(op[6]) == 1, "unsupported operation")
            extent = fields(op[6][0])
            offset = extent[1][0] * block
            size = extent[2][0] * block
            require(offset + size <= info[1][0], "invalid extent")
            stream.seek(base + op[2][0])
            blob = stream.read(op[3][0])
            require(hashlib.sha256(blob).digest() == op[8][0], "bad operation digest")
            data = codecs[kind](blob)
            require(len(data) == size, "wrong extent length")
            out.seek(offset)
            out.write(data)
    require(file_hash(target) == info[2][0].hex(), f"bad OTA partition {target}")


def extract(directory, output, pins):
    for source, pin in pins.items():
        path = directory / pin["archive"]
        require(path.is_file() and file_hash(path) == pin["sha256"],
                f"missing or unrecognized archive: {path}")
    for source, pin in pins.items():
        folder = output / source
        folder.mkdir()
        with zipfile.ZipFile(directory / pin["archive"]) as archive:
            with archive.open(pin["member"]) as stream:
                if source == "gsi":
                    with (folder / "system.img").open("xb") as out:
                        shutil.copyfileobj(stream, out, 1024 * 1024)
                else:
                    manifest, base = payload(stream)
                    for part in map(fields, manifest[13]):
                        name = part[1][0].decode()
                        require(name in pin["partitions"], "unknown partition")
                        reconstruct(stream, base, manifest[3][0], part, folder / (name + ".img"))
        for name, expected in pin["partitions"].items():
            path = folder / (name + ".img")
            require(path.stat().st_size == expected["bytes"] and
                    file_hash(path) == expected["sha256"], f"wrong partition: {path}")


def u16(data, offset):
    return struct.unpack_from("<H", data, offset)[0]


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


class Ext4:
    """Read only the extent-based ext4 layout of the pinned images. Never follow links."""

    def __init__(self, image):
        self.image = image
        sb = image[1024:2048]
        require(u16(sb, 56) == 0xef53 and u32(sb, 24) == 2, "expected 4 KiB ext4")
        self.group_size = u32(sb, 40)
        self.inode_size = u16(sb, 88)
        self.desc_size = max(32, u16(sb, 254))

    def inode(self, number):
        group, index = divmod(number - 1, self.group_size)
        table = u32(self.image, 4096 + group * self.desc_size + 8)
        start = table * 4096 + index * self.inode_size
        return self.image[start:start + self.inode_size]

    def extents(self, node):
        require(u16(node, 0) == 0xf30a, "expected extent tree")
        for pos in range(12, 12 + 12 * u16(node, 2), 12):
            if u16(node, 6):
                start = u32(node, pos + 4) * 4096
                yield from self.extents(self.image[start:start + 4096])
            else:
                count = u16(node, pos + 4)
                if count <= 32768:
                    yield u32(node, pos), count, u32(node, pos + 8)

    def content(self, inode):
        size = u32(inode, 4)
        if not size:
            return b""
        if u16(inode, 0) >> 12 == 10 and size < 60:
            return inode[40:40 + size]
        data = bytearray(size)
        for logical, count, physical in self.extents(inode[40:100]):
            start = logical * 4096
            length = min(count * 4096, size - start)
            require(length >= 0, "extent beyond file")
            data[start:start + length] = self.image[physical * 4096:physical * 4096 + length]
        return bytes(data)

    def label(self, inode):
        extra = 128 + u16(inode, 128)
        block = u32(inode, 104) * 4096
        for data, pos, base in ((inode, extra + 4, extra + 4),
                                (self.image[block:block + 4096] if block else b"", 32, 0)):
            while pos + 16 <= len(data) and data[pos]:
                length = data[pos]
                if data[pos + 1] == 6 and data[pos + 16:pos + 16 + length] == b"selinux":
                    start = base + u16(data, pos + 2)
                    return data[start:start + u32(data, pos + 8)].rstrip(b"\0").decode()
                pos += 16 + ((length + 3) & ~3)
        return UNKNOWN

    def walk(self, prefix="", number=2):
        directory = self.content(self.inode(number))
        pos = 0
        while pos < len(directory):
            child, length, size = struct.unpack_from("<IHB", directory, pos)
            require(length >= 8 + size, "invalid directory record")
            name = directory[pos + 8:pos + 8 + size].decode()
            pos += length
            if not child or name in (".", ".."):
                continue
            path = prefix + "/" + name
            inode = self.inode(child)
            kind = u16(inode, 0) >> 12
            if kind == 4:
                yield from self.walk(path, child)
            elif kind in (8, 10):
                yield path, self.content(inode), self.label(inode), kind == 10


def elf(data, scratch):
    if not data.startswith(b"\x7fELF"):
        return UNKNOWN, []
    machine = u16(data, 18)
    arch = {40: "arm", 183: "arm64", 164: "hexagon"}.get(machine, f"machine-{machine}-{data[4] * 32}")
    scratch.write_bytes(data)
    output = subprocess.check_output(["readelf", "-dW", scratch], env=dict(os.environ, LC_ALL="C"))
    return arch, sorted(set(re.findall(r"\(NEEDED\).*?\[(.*?)\]", output.decode())))


def instances(data):
    root = ET.fromstring(data)
    result = set()
    for hal in root.findall("hal"):
        name = hal.findtext("name")
        for fq in hal.findall("fqname"):
            result.add(name + ("" if fq.text.startswith("@") else ".") + fq.text)
        for interface in hal.findall("interface"):
            versions = [v.text for v in hal.findall("version")] or [UNKNOWN]
            for version in versions:
                prefix = "." if hal.get("format") == "aidl" else f"@{version}::"
                for item in interface.findall("instance"):
                    result.add(name + prefix + interface.findtext("name") + "/" + item.text)
    return sorted(result)


def parse_rc(data, origin, services, triggers):
    trigger = service = None
    for line in data.decode(errors="replace").replace("\\\n", " ").splitlines():
        words = line.split("#")[0].split()
        if not words:
            continue
        if words[0] == "on":
            trigger, service = " ".join(words[1:]), None
        elif words[0] == "service" and len(words) >= 3:
            trigger, service = None, words[1]
            for path in words[2:]:
                if path.startswith("/"):
                    services.setdefault(canonical(path), []).append((service, origin))
        elif words[0] == "import":
            service = trigger = None
        elif service and words[0] == "class":
            for group in words[1:]:
                triggers.setdefault(service, set()).add("class " + group)
        elif trigger and len(words) > 1:
            if words[0] in ("start", "restart", "exec_start"):
                triggers.setdefault(words[1], set()).add(trigger)
            elif words[0] in ("exec", "exec_background"):
                for path in words[1:]:
                    if path.startswith("/"):
                        services.setdefault(canonical(path), []).append(("exec", origin))
                        triggers.setdefault(canonical(path), set()).add(trigger)


def canonical(path):
    # These partitions are linked in opposite directions on stock and GSI.
    return re.sub(r"^/system/(system_ext|product)/", r"/\1/", path)


def feature(path):
    for area, pattern in (
        ("usb", "usb|uac"),
        ("touch", "touch|hbtp"),
        ("connectivity", "restart_wifi|restart_bt|mango-lwm2m|qdma"),
        ("DSP", "/rfsa/adsp/"),
        ("audio", "audio|mixer|sound|alsa|fiio|volume|modeselection|roon|dac|dsp"),
        ("graphics", "display|composer|mapper|gralloc|adreno|gpu|egl|graphics|vulkan"),
        ("storage", "fstab|vold|storage|fscrypt|keymaster|keystore|gatekeeper"),
        ("power", "power|light|thermal|health|battery"),
        ("connectivity", "wifi|wlan|bluetooth|supplicant|hostapd|miracast|qcc|quectel|ril|modem"),
        ("firmware", "firmware|microcode|\\.ko$"),
        ("controls", "priv-app|settings|systemui"),
    ):
        if re.search(pattern, path, re.I):
            return area
    return "platform"


def action(source, part, path):
    if source == "gsi":
        return "investigate"
    if part == "vendor" or part not in ("system", "system_ext", "product"):
        return "retain"
    if re.search("fiio|modeselection|roon|mango-lwm2m|sigma_miracast|qccsys|quectel", path, re.I):
        return "investigate"
    if path.endswith(("/framework.jar", "/services.jar", "/SystemUI.apk", "/Settings.apk",
                      "/libaudioflinger.so", "/libaudioclient.so", "/libaudiopolicymanagerdefault.so")):
        return "rebuild"
    if "/oat/" in path:
        return "omit"
    return "replace" if part == "system" else "investigate"


def audio_baseline():
    table = REPORT.read_text().split("`r9-audio-dependencies.csv`", 1)[1]
    rows = list(csv.reader(io.StringIO(table.split("```csv\n", 1)[1].split("```", 1)[0])))
    require(len(rows) == 214, "review changed audio appendix")
    result = {}
    for consumer, bits, provider, *_ in rows[1:]:
        result.setdefault(("/" + consumer, bits), []).append("/" + provider)
    return result


def scan(folder, pins):
    rows = []
    services, triggers = {}, {}
    scratch = folder / "elf.tmp"
    for source, pin in pins.items():
        services[source], triggers[source] = {}, {}
        for part, spec in pin["partitions"].items():
            if part not in ("system", "vendor", "system_ext", "product"):
                rows.append(dict(source=source, partition=part, path="/", kind="image",
                                 sha256=spec["sha256"], architecture=UNKNOWN, dependencies=UNKNOWN,
                                 selinux=UNKNOWN, vintf=UNKNOWN, feature="firmware", action="retain",
                                 evidence=["payload.bin"], test_status="digest verified"))
                continue
            prefix = "" if part == "system" else "/" + part
            with (folder / source / (part + ".img")).open("rb") as stream, \
                    mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as image:
                for path, data, label, link in Ext4(image).walk(prefix):
                    arch, deps = elf(data, scratch) if not link else (UNKNOWN, [])
                    kind = "link" if link else "file" if arch == UNKNOWN else "elf"
                    if not link and data.startswith(b"#!"):
                        kind = "script"
                    row = dict(source=source, partition=part, path=path, kind=kind,
                               sha256=digest(data), architecture=arch,
                               dependencies=deps if kind == "elf" else UNKNOWN,
                               selinux=label, vintf=UNKNOWN, feature=feature(path),
                               action=action(source, part, path), evidence=[part + ".img"],
                               test_status="static only")
                    if link:
                        row["target"] = data.decode()
                    elif path.endswith(".rc"):
                        parse_rc(data, path, services[source], triggers[source])
                    elif "/etc/vintf/manifest" in path and path.endswith(".xml"):
                        row["vintf"] = instances(data)
                    rows.append(row)
    scratch.unlink(missing_ok=True)
    return rows, services, triggers


def analyze(rows, services, triggers):
    baseline = audio_baseline()
    providers = {"stock": {}, "candidate": {}}
    available = set()
    declared = set()
    # Research report sections 3 and 18.3. These are offline associations.
    associations = {
        "/system_ext/bin/qccsyshalservice": "vendor.qti.hardware.qccsyshal@1.0::IQccsyshal/qccsyshal",
        "/system/bin/sigma_miracasthalservice": "vendor.qti.hardware.sigma_miracast@1.0::Isigma_miracast/sigmahal",
        "/vendor/bin/hw/android.hardware.quectelat@1.0-service": "android.hardware.quectelat@1.0::IQuectelat/default",
        "/vendor/bin/hw/android.hardware.audio.service": "android.hardware.audio@6.0::IDevicesFactory/default",
    }
    gaps = []
    for row in rows:
        stock = row["source"] == "stock"
        candidate = not stock or row["partition"] == "vendor"
        if candidate:
            available.add(canonical(row["path"]))
            if isinstance(row.get("vintf"), list):
                declared.update(row["vintf"])
        if row["kind"] == "elf" and row["path"].endswith(".so"):
            key = row["architecture"], Path(row["path"]).name
            for profile, include in (("stock", stock), ("candidate", candidate)):
                if include:
                    providers[profile].setdefault(key, []).append(row["path"])

    def gap(row, profile, name, test):
        gaps.append(dict(source=row["source"], consumer=row["path"], feature=row["feature"],
                         architecture=row["architecture"], profile=profile,
                         missing=name, next_test=test))

    for row in rows:
        source, path, arch = row["source"], row["path"], row["architecture"]
        bindings = services[source].get(canonical(path), [])
        if source == "stock" and path in associations:
            row["vintf"] = [associations[path]]
            row["evidence"].append("Android 14 port/README.md sections 3 and 18.3")
            if associations[path] not in declared:
                gap(row, "candidate", associations[path],
                    "Test client retry and timeout with the optional service absent in the guest")
        row["init_service"] = sorted({s for s, _ in bindings}) or UNKNOWN
        row["trigger"] = sorted({t for s, _ in bindings
                                 for t in triggers[source].get(canonical(path) if s == "exec" else s, ())}) or UNKNOWN
        row["evidence"].extend(sorted({origin for _, origin in bindings}))
        if source == "stock" and bindings and canonical(path) not in available:
            gap(row, "candidate", path, "Trace service start and disabled behavior in isolated init")
            if any(origin.startswith("/vendor/") for _, origin in bindings):
                row["action"] = "investigate"
        row["provider"] = UNKNOWN
        if row["kind"] != "elf":
            continue
        bits = {"arm": "32", "arm64": "64"}.get(arch)
        if source == "stock" and (path, bits) in baseline:
            row["stock_audio_reference"] = sorted(baseline[path, bits])
            row["evidence"].append("r9-audio-dependencies.csv")
        row["provider"] = {}
        for profile in providers:
            if source == "gsi" and profile == "stock":
                continue
            matches = {}
            for name in row["dependencies"]:
                found = providers[profile].get((arch, name), [])
                matches[name] = sorted(found)
                if not found:
                    test = "Check ABI, APEX and linker namespace, then versioned imports"
                    if arch == "hexagon":
                        test = "Check DSP firmware exports and FastRPC search paths offline"
                    elif row["feature"] == "touch":
                        test = "Check stock touch companion enablement and optional package providers"
                    gap(row, profile, name, test)
            row["provider"][profile] = matches
    return gaps


def write_rows(path, rows):
    with path.open("x") as stream:
        for row in sorted(rows, key=lambda r: (r["source"], r.get("partition", ""),
                                                r.get("path", r.get("consumer")), r.get("profile", ""),
                                                r.get("missing", ""))):
            print(json.dumps(row, sort_keys=True), file=stream)


def inventory(folder, pins):
    rows, services, triggers = scan(folder, pins)
    gaps = analyze(rows, services, triggers)
    write_rows(folder / "components.jsonl", rows)
    write_rows(folder / "gaps.jsonl", gaps)
    print(f"{len(rows)} components, {len(gaps)} review items")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    pins = json.loads(Path(__file__).with_name("r9-inputs.json").read_text())
    require(not args.output.exists(), "use a new output directory")
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        folder = Path(tmp)
        extract(args.archives, folder, pins)
        inventory(folder, pins)
        folder.rename(args.output)


if __name__ == "__main__":
    main()
