"""Read-only checks of the pinned FiiO Music package against the M4 image set."""
import hashlib
import io
import json
import mmap
from pathlib import Path
import re
import runpy
import struct
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
P = runpy.run_path(str(HERE / 'r9-partitions.py'))
APK = '/system/app/FiiOMusic/FiiOMusic.apk'
INDEX = '672f068399f94a3b0d34eddd2098656259908d56416d5da007c545368ecbd836'


def elements(blob):
    """Read start tags and typed attributes from the pinned binary Android manifest."""
    def unpack(fmt, pos):
        return struct.unpack_from('<' + fmt, blob, pos)

    kind, pos, size = unpack('HHI', 0)
    if (kind, pos, size) != (3, 8, len(blob)):
        raise ValueError('Invalid Android binary XML')
    strings = []
    while pos < size:
        kind, head, length = unpack('HHI', pos)
        if head < 8 or length < head or pos + length > size:
            raise ValueError('Invalid manifest chunk')
        if kind == 1:
            count, _, flags, start = unpack('IIII', pos + 8)
            for index in range(count):
                offset = pos + start + unpack('I', pos + head + 4 * index)[0]
                if flags & 256:
                    offset += 2 if blob[offset] & 128 else 1
                    offset += 2 if blob[offset] & 128 else 1
                    end = blob.index(0, offset, pos + length)
                    value = blob[offset:end].decode('utf-8', errors='replace')
                else:
                    units, = unpack('H', offset)
                    if units >= 32768:
                        raise ValueError('Unexpected long UTF-16 string')
                    value = blob[offset+2:offset+2+units*2].decode('utf-16le')
                strings.append(value)
        elif kind == 0x102:
            base = pos + head
            _, name, start, stride, count = unpack('IIHHH', base)
            if stride != 20 or base + start + count * stride > pos + length:
                raise ValueError('Invalid manifest attributes')
            attrs = {}
            for i in range(count):
                _, key, _, _, _, tag, data = unpack('IIIHBBI', base + start + i * stride)
                attrs[strings[key]] = strings[data] if tag == 3 else bool(data) if tag == 18 else data
            yield strings[name], attrs
        pos += length


def files(image, digest, wanted):
    with P['verified'](image, digest).open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        fs = P['M']['Ext4'](mm)
        for name, meta, inode in P['entries'](fs):
            if meta[0] >> 12 == 8 and wanted(name):
                yield name, fs.content(inode)


def package(inventory):
    digest = json.loads((HERE / 'r9-inputs.json').read_text())['stock']['partitions']['system']['sha256']
    return dict(files(inventory / 'stock/system.img', digest, lambda n: n == APK))[APK]


def providers(m4):
    manifest = P['verified'](m4 / 'SHA256SUMS', INDEX)
    pins = {name: digest for digest, name in (row.split() for row in manifest.read_text().splitlines())}
    result = {}
    for image in ('system.img', 'system_ext.img'):
        with P['verified'](m4 / image, pins[image]).open('rb') as f, mmap.mmap(
                f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            fs = P['M']['Ext4'](mm)
            for name, meta, inode in P['entries'](fs):
                if name == '/system/etc/public.libraries.txt' or re.fullmatch(
                        r'/(system/lib(64)?|apex/com.android.runtime/lib(64)?/bionic)/[^/]+\.so', name):
                    if meta[0] >> 12 == 10:
                        result[name] = fs.content(inode).decode()
                    elif meta[0] >> 12 == 8:
                        result[name] = fs.content(inode)
    return result


def native(archive, platform, abi, arch, bits, scratch):
    symbols = runpy.run_path(str(HERE / 'r9-candidate.py'))['symbols']
    libraries = {}
    for member in archive.infolist():
        if member.filename.startswith('lib/' + abi + '/') and member.filename.endswith('.so'):
            libraries[Path(member.filename).name] = archive.read(member)
    required, exports, imports = {}, {}, {}

    def inspect(name, data, app):
        machine, deps = P['M']['elf'](data, scratch)
        if machine != arch or data[4] != bits // 32:
            raise ValueError('Wrong ABI for ' + name)
        exports[name] = symbols(scratch, False)
        if app:
            required[name] = set(deps)
            imports[name] = symbols(scratch, True)

    for name, data in libraries.items():
        inspect(name, data, True)
    external = set().union(*required.values()) - libraries.keys()
    public = set()
    for line in platform['/system/etc/public.libraries.txt'].decode().splitlines():
        fields = line.partition('#')[0].split()
        if fields and str(96 - bits) not in fields[1:]:
            public.add(fields[0])
    missing = []
    for name in sorted(external):
        path = '/system/' + ('lib64/' if bits == 64 else 'lib/') + name
        data = platform.get(path)
        if isinstance(data, str):
            data = platform.get(data)
        if data is None:
            missing.append(name)
        else:
            inspect(name, data, False)
    unresolved = {}
    for name, deps in required.items():
        provided = set().union(*(exports.get(dep, set()) for dep in deps))
        if imports[name] - provided:
            unresolved[name] = sorted(imports[name] - provided)
    return dict(bundled=len(libraries), platform_needed=sorted(external), missing=missing,
                outside_public_list=sorted(external - public), strong_imports=sum(map(len, imports.values())),
                unmatched_direct_imports=unresolved)


def audit(inventory, m4):
    data = package(inventory)
    platform = providers(m4)
    with zipfile.ZipFile(io.BytesIO(data)) as archive, tempfile.TemporaryDirectory() as tmp:
        # Structural preflight for the pinned stock APK, not a signer check.
        # A declared v2 signature needs a signing block before the ZIP directory.
        sf = archive.read('META-INF/CERT.SF').splitlines()
        directory = archive.start_dir
        declares_v2 = b'X-Android-APK-Signed: 2' in sf
        footer = directory >= 24 and data[directory-16:directory] == b'APK Sig Block 42'
        tags = list(elements(archive.read('AndroidManifest.xml')))
        manifest = next(a for tag, a in tags if tag == 'manifest')
        sdk = next(a for tag, a in tags if tag == 'uses-sdk')
        libraries = [a['name'] for tag, a in tags if tag in ('uses-library', 'uses-native-library')
                     and a.get('required', True)]
        scratch = Path(tmp) / 'library'
        return dict(sha256=hashlib.sha256(data).hexdigest(), manifest=manifest, sdk=sdk,
                    signing=dict(declares_v2=declares_v2, block_footer=footer,
                                 missing_declared_block=declares_v2 and not footer),
                    required_libraries=libraries,
                    media_audio=any(t == 'uses-permission' and a['name'] == 'android.permission.READ_MEDIA_AUDIO'
                                    for t, a in tags),
                    native={abi: native(archive, platform, abi, arch, bits, scratch)
                            for abi, arch, bits in [('arm64-v8a', 'arm64', 64), ('armeabi-v7a', 'arm', 32)]})


if __name__ == '__main__':
    print(json.dumps(audit(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
