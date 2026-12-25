"""Compile the lab-only audio transition with M3 neverallow assertions enabled."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parents[1] / "scripts"
P = runpy.run_path(str(here / "r9-partitions.py"))
stage, compiler, scratch = (Path(p).resolve() for p in sys.argv[1:])
P["check"](stage)
report = json.loads((stage / "resolution.json").read_text())
P["verified"](compiler, report["compiler"])
extra = (here / "framework-guest/audio.cil").read_bytes()
args = report["arguments"]
with tempfile.TemporaryDirectory(dir=scratch) as directory:
    root = Path(directory) / "policy"
    for entry in args[10:]:
        target = root / entry
        target.parent.mkdir(parents=True, exist_ok=True)
        data = (stage / "overlay" / entry).read_bytes()
        if entry == "vendor/etc/selinux/vendor_sepolicy.cil":
            data += b"\n" + extra
        target.write_bytes(data)
    subprocess.run([compiler, *args], cwd=root, check=True)
    print("Lab policy passed compiler assertions", P["M"]["file_hash"](root.parent / "resolved.policy"))
    access = runpy.run_path(str(here / "r9-access.py"))["Access"](root.parent / "resolved.policy")
    for permission in ("read", "write", "getattr", "map"):
        P["require"](access.allows("hal_audio_default", "r9_lab_audio_tmpfs", "file", permission), permission)
    for domain, target, permission in (
            ("hal_audio_default", "tmpfs", "write"),
            ("hal_audio_default", "r9_lab_audio_tmpfs", "execute"),
            ("untrusted_app", "r9_lab_audio_tmpfs", "write")):
        P["require"](not access.allows(domain, target, "file", permission), (domain, target, permission))
    print("Four audio permissions and three expected denials verified")
