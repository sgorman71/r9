"""Stage only the pinned VINTF XML trees in a temporary guest ramdisk."""
import argparse
import gzip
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


def verify_level_four(root, values):
    # Independent reading of the R9's 4.19 rules, including conditions.
    matrix = ET.parse(root / 'system/etc/vintf/compatibility_matrix.4.xml')

    def matches(rule):
        value = rule.find('value')
        if value.get('type') not in ('tristate', 'string'):
            raise ValueError('Unhandled kernel value type')
        return values.get(rule.findtext('key'), 'n').strip('"') == value.text

    groups = [k for k in matrix.findall('kernel') if k.get('version') == '4.19.42'
              and all(matches(c) for c in k.findall('conditions/config'))]
    rules = [c for k in groups for c in k.findall('config')]
    missing = [c.findtext('key') for c in rules if not matches(c)]
    if len(groups) != 3 or len(rules) != 227 or missing:
        raise ValueError(f'Unexpected level 4 rules or mismatches: {missing}')
    print('R9 stock 4.19.157: 227 applicable level 4 config checks passed')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('inputs', type=Path)
    parser.add_argument('root', type=Path)
    parser.add_argument('profile', choices=['gsi', 'stock', 'mixed', 'no-ext', 'missing-hal', 'bad-policy', 'kernel', 'bad-kernel'])
    args = parser.parse_args()
    stage(args.inputs, args.root, 'vendor', 'vendor')
    stage(args.inputs, args.root, 'system', 'system/system' if args.profile == 'stock' else 'gsi/system')
    if args.profile != 'no-ext':
        ext = 'system_ext' if args.profile in ('stock', 'mixed') else 'gsi/system/system_ext'
        stage(args.inputs, args.root, 'system_ext', ext)
    if args.profile in ('kernel', 'bad-kernel'):
        image = (args.inputs / 'kernel').read_bytes()
        if hashlib.sha256(image).hexdigest() != '100109d9749238d43ffdffbaaa6a5d1c7fe646c8fb24a22d749a295ce6920920':
            raise ValueError('Unexpected stock kernel')
        start = image.index(b'IKCFG_ST') + 8
        config = gzip.decompress(image[start:image.index(b'IKCFG_ED', start)]).decode()
        values = dict(line.split('=', 1) for line in config.splitlines() if line.startswith('CONFIG_'))
        verify_level_four(args.root, values)
        if args.profile == 'bad-kernel':
            values['CONFIG_ANDROID_BINDER_DEVICES'] = '"binder"'
        path = args.root / 'vendor/etc/vintf/manifest.xml'
        doc = ET.parse(path)
        kernel = ET.SubElement(doc.getroot(), 'kernel', version='4.19.157')
        for key, value in values.items():
            entry = ET.SubElement(kernel, 'config')
            ET.SubElement(entry, 'key').text = key
            ET.SubElement(entry, 'value').text = value
        doc.write(path)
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
