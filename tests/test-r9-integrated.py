"""Candidate transformation tests; no hardware commands or Android binaries run."""
from pathlib import Path
import runpy
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
I = runpy.run_path(str(ROOT / "scripts/fiio/integrated.py"))


class Candidate(unittest.TestCase):
    def test_properties_keep_security_and_abi(self):
        base = b"ro.build.version.sdk=34\nro.build.version.security_patch=2023-12-05\nro.vndk.version=31\n"
        result = I["properties"](base)
        self.assertTrue(result.startswith(base))
        self.assertIn(b"ro.build.version.incremental=r9-a14-candidate.2\n", result)
        self.assertEqual(result, I["properties"](result))
        props = dict(line.split("=", 1) for line in result.decode().splitlines())
        for prefix in ("ro.build.", "ro.system.build."):
            self.assertEqual(props[prefix + "fingerprint"],
                             "fiio/r9/r9:14/R9A14.2/r9-a14-candidate.2:user/dev-keys")
            self.assertEqual(props[prefix + "type"], "user")
            self.assertEqual(props[prefix + "tags"], "dev-keys")
        with self.assertRaises(ValueError):
            I["properties"](b"ro.build.id=a\nro.build.id=b\n")

    def test_signer_scope(self):
        data = I["mac_permissions"](b"<policy/>", b"public-certificate-fixture")
        root = ET.fromstring(data)
        signer = root.find("signer")
        self.assertEqual(signer.attrib, {"signature": b"public-certificate-fixture".hex()})
        self.assertIsNone(signer.find("seinfo"))
        package = signer.find("package")
        self.assertEqual(package.get("name"), I["PACKAGE"])
        self.assertEqual(package.find("seinfo").get("value"), "r9_rgb")
        with self.assertRaises(ValueError):
            I["mac_permissions"](data, b"other")

    def test_usb_stop_is_bounded_and_duplicate_rejected(self):
        path = "/vendor/etc/init/hw/init.fiio.common.rc"
        data = I["edit"](path, b"service fiio_stop_uac /system/bin/fiio_stop_uac2.sh\n", b"cert")
        self.assertIn(b"on property:fiio.stop.uac.user=0\n    start fiio_stop_uac\n", data)
        self.assertNotIn(b"fiio.ssusb", data)
        with self.assertRaises(ValueError):
            I["edit"](path, data, b"cert")
        self.assertEqual(I["edit"]("/unrelated", b"original", b"cert"), b"original")

    def test_only_two_led_labels(self):
        rules = I["POLICY"]
        self.assertEqual(rules.count("(genfscon "), 4)
        self.assertIn("leds_common_module/led_color ", rules)
        self.assertIn("leds_common_module/led_2_color ", rules)
        self.assertIn("leds_common_module/led_color_ (u object_r sysfs", rules)
        self.assertIn("leds_common_module/led_2_color_ (u object_r sysfs", rules)
        self.assertIn("(typeattributeset mlstrustedobject (r9_rgb_led))", rules)
        self.assertNotIn("mlstrustedsubject", rules)
        self.assertIn("levelFrom=all", I["SEAPP"])
        self.assertNotIn("(allow appdomain", rules)
        self.assertNotIn("(typepermissive", rules)
        self.assertNotIn("(allow untrusted_app", rules)


if __name__ == "__main__":
    unittest.main()
