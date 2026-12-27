"""Compare the two pinned R9 policy files in an offline vendor image (guide §10.1)."""
import argparse
import hashlib
import mmap
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
STOCK = "/vendor/etc/audio/audio_policy_configuration.xml"
FALLBACK = "/vendor/etc/audio_policy_configuration.xml"
PINS = {
    STOCK: "254c11f695b0449b40c9d0d6b02957e94a680dc3c37e6a0d6b7e32e88aff6f48",
    FALLBACK: "999533fe9a53df8b61905b3dfcf5f167ea8ec72769770ee8a538c7a61fa0d339",
}


def rates(profile):
    value = profile.get("samplingRates")
    if value in (None, "dynamic"):
        return value
    return tuple(map(int, value.replace(",", " ").split()))


def profiles(files):
    if {path: hashlib.sha256(data).hexdigest() for path, data in files.items()} != PINS:
        raise ValueError("expected both guide §10.1 policy files with exact hashes")
    result = {}
    for path, data in files.items():
        root = ET.fromstring(data)
        ports = root.findall('./modules/module[@name="primary"]/mixPorts/mixPort[@role="source"]')
        result[path] = {
            port.attrib["name"]: [
                (p.get("format"), rates(p))
                for p in port.findall("profile")
            ] for port in ports
        }
    return result


def load(image):
    part = runpy.run_path(str(HERE / "r9-partitions.py"))
    with image.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        fs = part["M"]["Ext4"](data)
        return {"/vendor" + path: fs.content(node) for path, _, node in part["entries"](fs)
                if "/vendor" + path in PINS}


def selected(dump):
    # A negotiated stream format or app type cannot identify the source XML.
    lines = [line.strip().removeprefix("Config source:").strip() for line in dump.splitlines()
             if line.strip().startswith("Config source:")]
    if len(lines) != 1 or lines[0] not in PINS:
        raise ValueError("missing, ambiguous or unknown policy source")
    return lines[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--dump", type=Path, help="saved media.audio_policy Config source line")
    args = parser.parse_args()
    policies = profiles(load(args.image))
    active = selected(args.dump.read_text()) if args.dump else None
    for path, ports in policies.items():
        print(path, "(reported)" if path == active else "")
        for port in ("primary output", "raw", "deep_buffer", "direct_pcm", "compressed_offload"):
            print(" ", port, ports.get(port, "absent"))
