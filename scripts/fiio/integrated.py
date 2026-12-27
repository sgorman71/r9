"""Candidate-only FiiO/RGB transformations; no guest substitutions or device commands."""
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

IDENTITY = "r9-a14-candidate.2"
PACKAGE = "io.github.sgorman71.rgblab"
MARKER = "/system/etc/r9-candidate-id"
APK = "/system/app/RGBLab/RGBLab.apk"
LED_ROOT = "/devices/platform/leds_common_module"
NODES = ("led_color", "led_2_color")
POLICY = """
; Package-and-certificate-specific RGB app. No generic app sysfs write grant.
(type r9_rgb_app)
(roletype r r9_rgb_app)
(typeattributeset domain (r9_rgb_app))
(typeattributeset appdomain (r9_rgb_app))
(typeattributeset coredomain (r9_rgb_app))
(type r9_rgb_led)
(roletype object_r r9_rgb_led)
(typeattributeset fs_type (r9_rgb_led))
(typeattributeset sysfs_type (r9_rgb_led))
; Match the original sysfs MLS object behavior only for the guarded color type.
(typeattributeset mlstrustedobject (r9_rgb_led))
(allow r9_rgb_app sysfs (dir (search)))
(allow r9_rgb_app r9_rgb_led (file (getattr open write setattr)))
; Preserve the FiiO light HAL on the two newly labelled color nodes.
(allow hal_light_default r9_rgb_led (file (getattr open read write)))
(allow vendor_init r9_rgb_led (file (getattr setattr)))
(type r9_uac_stop_prop)
(roletype object_r r9_uac_stop_prop)
(typeattributeset property_type (r9_uac_stop_prop))
(typeattributeset system_property_type (r9_uac_stop_prop))
(typeattributeset system_restricted_property_type (r9_uac_stop_prop))
(allow vendor_init r9_uac_stop_prop (file (getattr open read map)))
""" + "".join(f"(genfscon sysfs {LED_ROOT}/{node} (u object_r r9_rgb_led ((s0) (s0))))\n"
               for node in NODES) + "".join(
    # Kernel 4.19 genfscon uses string-prefix matching, not exact filename
    # matching. Keep suffixed attributes (notably *_alternate) at their original
    # generic label. The exact kernel hash pins the supported attribute set.
    f"(genfscon sysfs {LED_ROOT}/{node}_ (u object_r sysfs ((s0) (s0))))\n" for node in NODES)
STOP_CONTEXT = "fiio.stop.uac.user u:object_r:r9_uac_stop_prop:s0 exact enum 0 1\n"
SEAPP = (f"user=_app seinfo=r9_rgb name={PACKAGE} domain=r9_rgb_app "
         "type=app_data_file levelFrom=all\n")
BUILD_ID = "R9A14.2"
FINGERPRINT = f"fiio/r9/r9:14/{BUILD_ID}/{IDENTITY}:user/dev-keys"
PROPERTIES = {
    "ro.product.brand": "fiio", "ro.product.name": "r9", "ro.product.device": "r9",
    "ro.product.manufacturer": "FiiO", "ro.product.model": "FiiO R9",
    "ro.build.display.id": BUILD_ID, "ro.build.product": "r9", "ro.build.flavor": "r9-user",
    "ro.build.description": f"r9-user 14 {BUILD_ID} {IDENTITY} dev-keys",
}
# Preserve the original product, system_ext and vendor partition provenance.
for prefix in ("ro.build.", "ro.system.build."):
    PROPERTIES.update({prefix + "id": BUILD_ID, prefix + "version.incremental": IDENTITY,
                       prefix + "type": "user", prefix + "tags": "dev-keys",
                       prefix + "fingerprint": FINGERPRINT})
for field in ("brand", "name", "device", "manufacturer", "model"):
    PROPERTIES["ro.product.system." + field] = PROPERTIES["ro.product." + field]
BLOCKERS = ["Hardware boot and enforcing policy load not validated",
            "No trusted top-level AVB chain or device rollback validation",
            "USB DAC mode producer and ssusb controls not integrated",
            "Other omitted FiiO controls, graphics, encryption and service runtime remain open",
            "RGB APK uses a dedicated candidate key, not the Android 12 release signer",
            "Physical recovery and shared userdata preservation remain unverified",
            "Old reference inputs do not establish current security coverage"]
SOURCES = ("fiio/integrated.py", "r9-boot.py", "r9-image.py", "fiio/rom.py", "r9-services.py",
           "fiio/events.c", "fiio/properties.cil", "fiio/inventory.sh", "r9-app.py")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def implementation():
    scripts = Path(__file__).resolve().parents[1]
    return {name: sha((scripts / name).read_bytes()) for name in SOURCES}


def access_checks(access):
    """Positive LED/stop observations and denials in the compiled candidate policy."""
    checks = []

    def expect(domain, target, kind, permission, allowed, level="s0"):
        if access.allows(domain, target, kind, permission, source_level=level) != allowed:
            raise ValueError(f"unexpected candidate permission: {domain} {target} {kind} {permission}")
        checks.append([domain, target, kind, permission, allowed, level])

    for permission in ("open", "write", "getattr", "setattr"):
        expect("r9_rgb_app", "r9_rgb_led", "file", permission, True)
    for domain in ("untrusted_app", "untrusted_app_32", "platform_app", "priv_app", "system_app"):
        expect(domain, "r9_rgb_led", "file", "write", False)
    for target, kind, permission in (("sysfs", "file", "write"),
                                      ("block_device", "blk_file", "write"),
                                      ("default_prop", "property_service", "set"),
                                      ("r9_uac_stop_prop", "property_service", "set")):
        expect("r9_rgb_app", target, kind, permission, False)
    expect("hal_light_default", "r9_rgb_led", "file", "write", True)
    expect("vendor_init", "r9_uac_stop_prop", "file", "read", True)
    expect("vendor_init", "r9_rgb_led", "file", "setattr", True)
    for level in ("s0:c0,c256,c512,c768", "s0:c42,c256,c522,c768"):
        expect("r9_rgb_app", "sysfs", "dir", "search", True, level)
        for permission in ("open", "write", "getattr", "setattr"):
            expect("r9_rgb_app", "r9_rgb_led", "file", permission, True, level)
        for target, kind, permission in (("sysfs", "file", "write"),
                                         ("block_device", "blk_file", "write"),
                                         ("default_prop", "property_service", "set"),
                                         ("r9_uac_stop_prop", "property_service", "set")):
            expect("r9_rgb_app", target, kind, permission, False, level)
        expect("untrusted_app", "r9_rgb_led", "file", "write", False, level)
    return checks


def label_checks(access):
    checks = []
    for node in NODES:
        for suffix, expected in (("", "r9_rgb_led"), ("_alternate", "sysfs"), ("_unexpected", "sysfs")):
            path = LED_ROOT + "/" + node + suffix
            context = access.genfs_context("sysfs", path)
            if context != "u:object_r:" + expected + ":s0":
                raise ValueError("unexpected LED prefix label: " + path + " " + context)
            checks.append([path, context])
    for node in ("led_brightness", "led_2_brightness", "led_music_rhythm_db"):
        path = LED_ROOT + "/" + node
        context = access.genfs_context("sysfs", path)
        if context != "u:object_r:sysfs:s0":
            raise ValueError("unrelated LED attribute was relabelled: " + path)
        checks.append([path, context])
    return checks


def properties(data):
    lines = data.decode().splitlines()
    for key, value in PROPERTIES.items():
        matches = [i for i, line in enumerate(lines) if line.startswith(key + "=")]
        if len(matches) > 1:
            raise ValueError("duplicate candidate property " + key)
        line = key + "=" + value
        if matches:
            lines[matches[0]] = line
        else:
            lines.append(line)
    # Never advance a security patch date or change the platform SDK/VNDK.
    return ("\n".join(lines) + "\n").encode()


def mac_permissions(data, certificate):
    root = ET.fromstring(data)
    if root.tag != "policy" or any(e.get("name") == PACKAGE for e in root.iter("package")):
        raise ValueError("unexpected or duplicate RGB signer mapping")
    signer = ET.SubElement(root, "signer", signature=certificate.hex())
    package = ET.SubElement(signer, "package", name=PACKAGE)
    ET.SubElement(package, "seinfo", value="r9_rgb")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def edit(path, data, certificate):
    if path == "/system/build.prop":
        return properties(data)
    if path == "/vendor/etc/selinux/vendor_sepolicy.cil":
        if b"r9_rgb_app" in data or b"r9_uac_stop_prop" in data:
            raise ValueError("candidate policy already applied")
        return data + b"\n" + POLICY.encode()
    if path == "/system/etc/selinux/plat_property_contexts":
        if re.search(rb"(?m)^fiio\.stop\.uac\.user\s", data):
            raise ValueError("USB stop property already mapped")
        return data + b"\n" + STOP_CONTEXT.encode()
    if path == "/system/etc/selinux/plat_seapp_contexts":
        if PACKAGE.encode() in data:
            raise ValueError("RGB seapp mapping already present")
        return data + b"\n" + SEAPP.encode()
    if path == "/system/etc/selinux/plat_mac_permissions.xml":
        return mac_permissions(data, certificate)
    if path == "/vendor/etc/init/hw/init.fiio.common.rc":
        if b"on property:fiio.stop.uac.user=" in data:
            raise ValueError("USB stop action already present")
        return data + b"\non property:fiio.stop.uac.user=0\n    start fiio_stop_uac\n"
    return data


EDITS = {"/system/build.prop", "/vendor/etc/selinux/vendor_sepolicy.cil",
         "/system/etc/selinux/plat_property_contexts", "/system/etc/selinux/plat_seapp_contexts",
         "/system/etc/selinux/plat_mac_permissions.xml", "/vendor/etc/init/hw/init.fiio.common.rc"}


class Bundle:
    def __init__(self, root):
        self.root = Path(root)
        self.info = json.loads((self.root / "candidate.json").read_text())
        if (self.info.get("schema") != 1 or self.info.get("id") != IDENTITY or
                self.info.get("signed") is not False or self.info.get("flashable") is not False):
            raise ValueError("invalid offline candidate identity/status")
        if self.info.get("implementation") != implementation():
            raise ValueError("candidate implementation changed; prepare a fresh bundle")
        expected = {"boot.img", "boot.json", "rgb-lab.apk", "rgb-cert.der"}
        if set(self.info["files"]) != expected:
            raise ValueError("unexpected candidate file set")
        for name, record in self.info["files"].items():
            file = self.root / name
            if file.is_symlink() or file.stat().st_size != record["bytes"] or sha(file.read_bytes()) != record["sha256"]:
                raise ValueError("candidate digest mismatch " + name)
        boot = json.loads((self.root / "boot.json").read_text())
        if (boot["sha256"] != self.info["files"]["boot.img"]["sha256"] or
                boot["selinux_boot_argument"] != "enforcing" or boot["runtime_enforcement_verified"]):
            raise ValueError("invalid offline enforcing boot evidence")
        self.certificate = (self.root / "rgb-cert.der").read_bytes()

    def apply(self, part, add, populate):
        seen = set()
        pending = {p for p in EDITS if p.startswith("/" + part + "/")}

        def transform(name, meta, data=None):
            path = name if part == "system" else "/vendor" + name
            seen.add(name)
            if path in pending:
                data = edit(path, data, self.certificate)
                pending.remove(path)
            add(name, meta, data)

        populate(transform)
        if pending:
            raise ValueError("missing candidate inputs " + str(sorted(pending)))
        if part == "system":
            attrs = {"selinux": b"u:object_r:system_file:s0\0"}
            for directory in ("/system/app", "/system/app/RGBLab"):
                if directory not in seen:
                    add(directory, (0o40755, 0, 0, attrs))
            for path, data in ((APK, (self.root / "rgb-lab.apk").read_bytes()),
                               (MARKER, (IDENTITY + "\n").encode())):
                if path in seen:
                    raise ValueError("unexpected existing candidate file " + path)
                add(path, (0o100644, 0, 0, attrs), data)
