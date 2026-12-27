"""Pinned Music compatibility observations. These checks never install the APK."""
import io
import json
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

scripts = Path(__file__).resolve().parents[1] / 'scripts'
music = runpy.run_path(str(scripts / 'r9-music.py'))
P = music['P']
Access = runpy.run_path(str(scripts / 'r9-access.py'))['Access']
inventory, m4, stage, compiler = (Path(p).resolve() for p in sys.argv[1:])


class Dex:
    """Inspect selected references at reviewed code offsets in the pinned APK only."""
    def __init__(self, data):
        self.data = data

    def word(self, offset):
        return struct.unpack_from('<I', self.data, offset)[0]

    def string(self, index):
        start = self.word(self.word(60) + 4 * index)
        while self.data[start] & 128:
            start += 1
        start += 1
        return self.data[start:self.data.index(0, start)].decode()

    def descriptor(self, index):
        return self.string(self.word(self.word(68) + 4 * index))

    def operand(self, offset, opcode):
        if self.data[offset] != opcode:
            raise ValueError('Unexpected instruction')
        return struct.unpack_from('<H', self.data, offset + 2)[0]

    def literal(self, offset):
        return self.string(self.operand(offset, 0x1a))

    def call(self, offset, opcode=0x6e):
        row = self.word(92) + 8 * self.operand(offset, opcode)
        owner = self.descriptor(struct.unpack_from('<H', self.data, row)[0])
        return owner + '.' + self.string(self.word(row + 4))


class Music(unittest.TestCase):
    def test_abi(self):
        report = music['audit'](inventory, m4)
        self.assertEqual(report['sha256'], '2704b852a68bb081c9d9ded77a8167a6097c125ed6e35e7ece1962337a70d9f4')
        self.assertEqual(report['manifest']['package'], 'com.fiio.music')
        self.assertEqual(report['signing'], dict(declares_v2=True, block_footer=False,
                                                 missing_declared_block=True))
        self.assertNotIn('sharedUserId', report['manifest'])
        self.assertEqual(report['sdk'], {'minSdkVersion': 21, 'targetSdkVersion': 33})
        self.assertTrue(report['media_audio'])
        self.assertFalse(report['required_libraries'])
        for abi, count in [('arm64-v8a', 1692), ('armeabi-v7a', 1771)]:
            row = report['native'][abi]
            self.assertEqual(row['bundled'], 19)
            self.assertEqual(row['strong_imports'], count)
            self.assertEqual(len(row['platform_needed']), 10)
            for key in ('missing', 'outside_public_list', 'unmatched_direct_imports'):
                self.assertFalse(row[key], (abi, key))

    def test_manifest_bounds(self):
        for data in [b'bad data', struct.pack('<HHIHHI', 3, 8, 16, 1, 8, 0)]:
            with self.assertRaises(ValueError):
                list(music['elements'](data))

    def test_receiver_and_readers(self):
        with zipfile.ZipFile(io.BytesIO(music['package'](inventory))) as apk:
            first = Dex(apk.read('classes.dex'))
            second = Dex(apk.read('classes2.dex'))
        # MediaPlayerService.onCreate and MediaPlayerService$l0.onReceive.
        for action, add, compare in [('insert', 754, 3012), ('eject', 764, 3058), ('change_state', 774, 2800)]:
            self.assertEqual(second.literal(2679744 + add), 'com.fiio.cd.' + action)
            self.assertEqual(second.call(2679744 + add + 4), 'Landroid/content/IntentFilter;.addAction')
            self.assertEqual(second.literal(2650096 + compare), 'com.fiio.cd.' + action)
            self.assertEqual(second.call(2650096 + compare + 4), 'Ljava/lang/String;.equals')
        self.assertEqual(second.call(2679744 + 788), 'Landroid/app/Service;.registerReceiver')
        for dex, offset, key in [(first, 4378872 + 66, 'sys.fiio.cd.state'),
                                 (second, 2644676 + 3188, 'fiio.vehicle.mode')]:
            self.assertEqual(dex.literal(offset), key)
            self.assertEqual(dex.call(offset + 4, 0x71), 'Lcom/fiio/music/util/e;.y')
        helper = 2730612
        self.assertEqual(second.descriptor(second.operand(helper + 16, 0x1c)), 'Landroid/os/Build;')
        self.assertEqual(second.literal(helper + 36), 'getString')
        self.assertEqual(second.call(helper + 40), 'Ljava/lang/Class;.getDeclaredMethod')
        self.assertEqual(second.call(helper + 70), 'Ljava/lang/reflect/Method;.invoke')

    def test_stock_producers(self):
        # Pin the stock call sites so a property literal alone cannot imply a writer.
        stock = json.loads((scripts / 'r9-inputs.json').read_text())['stock']['partitions']
        cases = {
            '/system/framework/services.jar': ('classes2.dex', [
                (2725296 + 310, 'fiio.sys.ctrl', '3'),  # UsbHostManager.usbDeviceAdded
                (2727416 + 178, 'fiio.sys.ctrl', '2'),  # UsbHostManager.usbDeviceRemoved
            ]),
            '/system/app/ModeSelection/ModeSelection.apk': ('classes.dex', [
                (1834224 + 224, 'fiio.ssusb.mode', None),
                (1834224 + 94, 'fiio.ssusb.speed', None),
                (1834224 + 142, 'fiio.stop.uac.user', None),
            ]),
            '/priv-app/Settings/Settings.apk': ('classes.dex', [
                (3974500 + 52, 'fiio.vehicle.mode', None),
                (3924716 + 16, 'fiio.output.logs', '0'),
                (3924776 + 264, 'fiio.init.service', '1'),
            ]),
        }
        for part in ('system', 'system_ext'):
            image = inventory / 'stock' / (part + '.img')
            for name, data in music['files'](image, stock[part]['sha256'], cases.__contains__):
                member, sites = cases.pop(name)
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    dex = Dex(archive.read(member))
                for offset, key, value in sites:
                    self.assertEqual(dex.literal(offset), key)
                    key_register = dex.data[offset + 1]
                    call = offset + 4
                    if dex.data[call] == 0x1a:
                        if value is not None:
                            self.assertEqual(dex.literal(call), value)
                        self.assertEqual(dex.data[call + 1], dex.data[call + 8] >> 4)
                        call += 4
                    self.assertEqual(dex.call(call, 0x71), 'Landroid/os/SystemProperties;.set')
                    self.assertEqual(key_register, dex.data[call + 4] & 15)
        self.assertFalse(cases)

    def test_property_only_policy(self):
        # Reproduce the compatibility gap. A passing test documents the current
        # denials and must not be interpreted as successful Music property I/O.
        P['check'](stage)
        report = json.loads((stage / 'resolution.json').read_text())
        P['verified'](compiler, report['compiler'])
        rc = (stage / 'overlay/vendor/etc/init/hw/init.fiio.common.rc').read_text()
        names = re.findall(r'^on property:((?:fiio[.]|persist[.](?:gesture|fiio)[.])[\w.]+)=', rc, re.M)
        self.assertEqual((len(names), len(set(names))), (21, 15))
        self.assertIn('fiio.vehicle.mode', names)
        self.assertNotIn('sys.fiio.cd.state', names)
        domains = ('untrusted_app_32', 'untrusted_app', 'platform_app', 'system_app', 'priv_app', 'system_server')
        original = Access(stage / 'resolved.policy')
        for domain in domains:
            self.assertTrue(original.allows(domain, 'default_prop', 'file', 'read'), domain)
            self.assertFalse(original.allows(domain, 'r9_cd_prop', 'file', 'read'), domain)
        args = report['arguments']
        with tempfile.TemporaryDirectory() as work:
            root = Path(work) / 'policy'
            for entry in args[10:]:
                dest = root / entry
                dest.parent.mkdir(parents=True, exist_ok=True)
                data = (stage / 'overlay' / entry).read_bytes()
                if entry == 'vendor/etc/selinux/vendor_sepolicy.cil':
                    data += b'\n' + (scripts / 'framework-guest/framework.cil').read_bytes()
                dest.write_bytes(data)
            subprocess.run([compiler, *args], cwd=root, check=True)
            access = Access(root.parent / 'resolved.policy')
            for domain in domains:
                for target in ('r9_cd_prop', 'r9_trigger_prop'):
                    self.assertFalse(access.allows(domain, target, 'file', 'read'), (domain, target))
                    self.assertFalse(access.allows(domain, target, 'property_service', 'set'), (domain, target))
            self.assertTrue(access.allows('vendor_init', 'r9_trigger_prop', 'file', 'read'))
            self.assertFalse(access.allows('vendor_init', 'r9_trigger_prop', 'property_service', 'set'))
            self.assertTrue(access.allows('r9_factory_probe', 'r9_inventory_prop', 'property_service', 'set'))
            self.assertTrue(access.allows('numservice', 'r9_inventory_prop', 'file', 'read'))
            self.assertTrue(access.allows('numservice', 'r9_check_prop', 'property_service', 'set'))
            self.assertFalse(access.allows('numservice', 'vendor_usb_prop', 'property_service', 'set'))
            self.assertFalse(access.allows('numservice', 'persist_file', 'file', 'read'))
            svc = runpy.run_path(str(scripts / 'r9-services.py'))
            self.assertEqual(svc['verify'](access, svc['scripts']()), json.loads((stage / 'access.json').read_text()))


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1], verbosity=2)
