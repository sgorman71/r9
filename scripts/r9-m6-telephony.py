"""Build an unsigned, offline-only product RRO for the R9 Android 14 trial."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

FRAMEWORK = "0297b3cb4707be7db4b00aca944e702b6166b61a1170839cfa103a40d072a522"
TOOL = "729a6a8deba828992c50cb448d4ef3947003ec5a0d1deead7534897c8fc3486f"
PACKAGE = "org.sgorman71.r9.cellularoverlay"
TARGETS = {
    "config_voice_capable": "0111023f",
    "config_sms_capable": "011101f6",
    "config_mobile_data_capable": "011101af",
}
MANIFEST = f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{PACKAGE}" android:versionCode="1">
    <uses-sdk android:minSdkVersion="34" android:targetSdkVersion="34"/>
    <overlay android:targetPackage="android" android:isStatic="true"
        android:priority="1" android:resourcesMap="@xml/overrides"/>
    <application android:hasCode="false"/>
</manifest>
"""


def check(ok, message):
    if not ok:
        raise ValueError(message)


def run(tool, *args):
    return subprocess.check_output([tool, *args], text=True)


def build(tool, framework, output):
    for path, expected in ((tool, TOOL), (framework, FRAMEWORK)):
        check(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f"unexpected {path}")
    resources = run(tool, "dump", "resources", framework)
    for name, ident in TARGETS.items():
        check(re.search(rf"resource 0x{ident} bool/{name}\s+\(\) true", resources), name)
    check(not run(tool, "dump", "overlayable", framework).strip(), "review overlay policy")
    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        work = Path(directory)
        xml = work / "res/xml"
        xml.mkdir(parents=True)
        manifest = work / "AndroidManifest.xml"
        manifest.write_text(MANIFEST)
        items = [f'<item target="bool/{key}" value="false"/>' for key in TARGETS]
        (xml / "overrides.xml").write_text("<overlay>" + "".join(items) + "</overlay>")
        archive = work / "res.zip"
        apk = work / "trial.apk"
        run(tool, "compile", "--dir", work / "res", "-o", archive)
        run(tool, "link", "-I", framework, "--manifest", manifest, "--no-resource-deduping",
            "--no-resource-removal", "-o", apk, archive)
        verify(tool, apk)
        with output.open("xb") as dst:
            dst.write(apk.read_bytes())


def verify(tool, apk):
    with zipfile.ZipFile(apk) as z:
        check(sorted(z.namelist()) == ["AndroidManifest.xml", "res/xml/overrides.xml",
                                      "resources.arsc"], "unexpected APK entries")
    manifest = run(tool, "dump", "xmltree", apk, "--file", "AndroidManifest.xml")
    check(f'A: package="{PACKAGE}"' in manifest, "wrong package")
    check(re.findall(r"E: (\S+)", manifest) == ["manifest", "uses-sdk", "overlay", "application"],
          "unexpected manifest elements")
    attrs = dict(re.findall(r":(\w+)\(0x[0-9a-f]+\)=(\S+)", manifest))
    for name, value in {"targetPackage": '"android"', "isStatic": "true", "hasCode": "false",
                        "resourcesMap": "@0x7f010000", "priority": "1"}.items():
        check(attrs.get(name) == value, name)
    table = run(tool, "dump", "resources", apk)
    check(re.findall(r"resource (0x\w+ \S+)", table) == ["0x7f010000 xml/overrides"],
          "unexpected resource table")
    tree = run(tool, "dump", "xmltree", apk, "--file", "res/xml/overrides.xml")
    check(re.findall(r"E: (\S+)", tree) == ["overlay"] + ["item"] * 3, "map size")
    pairs = re.findall(r'A: target="bool/(\w+)"[^\n]*\n\s*A: value=(\S+)', tree)
    check(sorted(pairs) == sorted((key, "false") for key in TARGETS), "wrong overrides")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("aapt2", "framework", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    build(args.aapt2.resolve(), args.framework, args.output)
