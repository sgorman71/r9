"""Look for literal FiiO action references in pinned stock and M4, without executing apps."""
from collections import Counter
import argparse
import io
import json
import mmap
from pathlib import Path
import re
import runpy
import zipfile

here = Path(__file__).resolve().parent
parts = runpy.run_path(str(here / "r9-partitions.py"))
actions = ("fiio.factory.restart.wifi", "fiio.factory.restart.bt",
           "com.fiio.cd.change_state", "com.fiio.cd.insert", "com.fiio.cd.eject")


def scan(folder, pins, terms=actions):
    patterns = {name: (name.encode(), name.encode("utf-16le")) for name in terms}
    counts = Counter()
    hits = []
    music = []

    def inspect(path, member, data):
        found = [name for name, encodings in patterns.items() if any(b in data for b in encodings)]
        if found:
            hits.append(dict(path=path, member=member, references=found))

    for filename, digest in pins.items():
        image = parts["verified"](folder / filename, digest)
        with image.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            fs = parts["M"]["Ext4"](mm)
            for name, meta, inode in parts["entries"](fs):
                suffix = Path(name).suffix
                if meta[0] >> 12 != 8 or suffix not in (".apk", ".jar", ".vdex", ".odex", ".so"):
                    continue
                counts[suffix] += 1
                path = filename + ":" + name
                if name.endswith("/FiiOMusic.apk"):
                    music.append(path)
                data = fs.content(inode)
                if suffix in (".apk", ".jar"):
                    with zipfile.ZipFile(io.BytesIO(data)) as archive:
                        for member in archive.infolist():
                            if member.filename == "AndroidManifest.xml" or member.filename.endswith((".dex", ".so")):
                                inspect(path, member.filename, archive.read(member))
                else:
                    inspect(path, None, data)
    return dict(files=counts, music_paths=music, literal_hits=hits)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("m4", type=Path)
    parser.add_argument("--properties", type=Path, metavar="STAGE",
                        help="scan the pinned FiiO trigger and inventory keys instead of actions")
    args = parser.parse_args()
    inventory, m4 = args.inventory, args.m4
    terms = actions
    if args.properties:
        parts["check"](args.properties)
        rc = (args.properties / "overlay/vendor/etc/init/hw/init.fiio.common.rc").read_text()
        names = re.findall(r"^on property:((?:fiio[.]|persist[.](?:gesture|fiio)[.])[\w.]+)=", rc, re.M)
        terms = sorted(set(names)) + ["sys.fiio.cd.state"] + [
            "pensir.check.file." + key for key in ("sn", "wifi", "bt", "nb")]
    stock = json.loads((here / "r9-inputs.json").read_text())["stock"]["partitions"]
    manifest = parts["verified"](m4 / "SHA256SUMS",
        "672f068399f94a3b0d34eddd2098656259908d56416d5da007c545368ecbd836")
    pins = {name: digest for digest, name in (line.split() for line in manifest.read_text().splitlines())}
    original = {name: stock[Path(name).stem]["sha256"] for name in pins}
    report = {"properties" if args.properties else "actions": terms,
              "stock": scan(inventory / "stock", original, terms), "m4": scan(m4, pins, terms)}
    print(json.dumps(report, sort_keys=True, indent=2))
