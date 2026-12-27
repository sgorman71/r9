"""Reproduce the candidate.1 MLS blocker. A passing control confirms NO-GO."""
import hashlib
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
Access = runpy.run_path(str(ROOT / "scripts/r9-access.py"))["Access"]
policy = Path(sys.argv[1])
if hashlib.sha256(policy.read_bytes()).hexdigest() != "f6a15263f566e2e632baaca867fb797910deb1b054a8dbe3b7c8ed418cb65616":
    raise ValueError("expected the reviewed candidate.1 compiled policy")
access = Access(policy)
for level in ("s0", "s0:c0,c256,c512,c768", "s0:c42,c256,c522,c768"):
    decisions = {perm: access.allows("r9_rgb_app", "r9_rgb_led", "file", perm, source_level=level)
                 for perm in ("getattr", "open", "write", "setattr")}
    print(level, decisions)
    if decisions != dict(getattr=True, open=True, write=level == "s0", setattr=level == "s0"):
        raise ValueError("unexpected LED decisions")
    if not access.allows("r9_rgb_app", "sysfs", "dir", "search", source_level=level):
        raise ValueError("missing traversal")
    if access.allows("r9_rgb_app", "sysfs", "file", "write", source_level=level):
        raise ValueError("generic sysfs write")
print("NO-GO: categorized LED denial reproduced on candidate.1")
