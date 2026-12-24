"""Stage only the pinned VINTF XML trees in a temporary guest ramdisk."""
import argparse
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET

TREES = {
    "vendor": (20, "784beab9d0542c094d826363007ce5e7f078727574604585032da260bfabf47e"),
    "gsi/system": (16, "924a7afc5b831345084b3c6a14e8510649c128e5eb021df2522c7f132a0312cb"),
    "gsi/system/system_ext": (1, "c0ab0bc5eff5a52cab9c0cec7f67f448feaff3558c99cea9ab80e3d80638af4e"),
    "system/system": (12, "92792b13fa07ae4badf3647ee76b9fec0da0ce980315ad57a6132be7b7c47fc6"),
    "system_ext": (1, "c2df82f9d88282dcdef9767424a7c960b301544b93676a48fc96c3ef6d32cb96"),
}


def stage(inputs, root, partition, tree):
    src = inputs / tree / 'etc/vintf'
    files = sorted(src.rglob('*.xml'))
    digest = hashlib.sha256()
    for path in files:
        relative = path.relative_to(src)
        data = path.read_bytes()
        digest.update(relative.as_posix().encode() + b'\0' + hashlib.sha256(data).digest())
        output = root / partition / 'etc/vintf' / relative
        output.parent.mkdir(exist_ok=True, parents=True)
        output.write_bytes(data)
    if (len(files), digest.hexdigest()) != TREES[tree]:
        raise ValueError(f"Unexpected XML inputs in {src}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('inputs', type=Path)
    parser.add_argument('root', type=Path)
    parser.add_argument('profile', choices=['gsi', 'stock', 'mixed', 'no-ext', 'missing-hal', 'bad-policy'])
    args = parser.parse_args()
    stage(args.inputs, args.root, 'vendor', 'vendor')
    stage(args.inputs, args.root, 'system', 'system/system' if args.profile == 'stock' else 'gsi/system')
    if args.profile != 'no-ext':
        ext = 'system_ext' if args.profile in ('stock', 'mixed') else 'gsi/system/system_ext'
        stage(args.inputs, args.root, 'system_ext', ext)
    # Negative controls change only the guest copies.
    if args.profile == 'missing-hal':
        (args.root / 'system/etc/vintf/manifest/android.hidl.allocator@1.0-service.xml').unlink()
    if args.profile == 'bad-policy':
        path = args.root / 'vendor/etc/vintf/manifest.xml'
        doc = ET.parse(path)
        doc.find('sepolicy/version').text = '99.0'
        doc.write(path)


if __name__ == '__main__':
    main()
