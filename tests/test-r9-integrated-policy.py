"""Compile the intended candidate CIL before spending time serializing filesystems."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
I = runpy.run_path(str(ROOT / "scripts/fiio/integrated.py"))
R = runpy.run_path(str(ROOT / "scripts/fiio/rom.py"))
stage, compiler, out = (Path(p).resolve() for p in sys.argv[1:])
R["P"]["check"](stage)
info = json.loads((stage / "resolution.json").read_text())
R["P"]["verified"](compiler, info["compiler"])
if out.exists():
    raise ValueError("use a fresh policy output directory")
out.mkdir(mode=0o700)
paths = info["arguments"][10:]
for name in paths:
    data = (stage / "overlay" / name).read_bytes()
    if "/" + name == R["POLICY"]:
        data = I["edit"]("/" + name, R["edit"]("/" + name, data), b"")
    if b"(typepermissive " in data:
        raise ValueError("permissive domain in candidate policy")
    target = out / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
subprocess.run([compiler, "-m", "-M", "true", "-G", "-c", "30", "-o", "candidate.policy",
                "-f", "/dev/null", *paths], cwd=out, check=True)
access = runpy.run_path(str(ROOT / "scripts/r9-access.py"))["Access"](out / "candidate.policy")
existing = R["SVC"]["verify"](access, R["SVC"]["scripts"]())
if existing != json.loads((stage / "access.json").read_text()):
    raise ValueError("candidate changed an existing FiiO service access decision")
decisions = I["access_checks"](access)
labels = I["label_checks"](access)
policy = (out / "candidate.policy").read_bytes()
(out / "report.json").write_text(json.dumps(dict(policy_sha256=hashlib.sha256(policy).hexdigest(),
    access=decisions, labels=labels, existing_service_checks=len(existing), neverallow_checks=True,
    runtime_enforcement_verified=False), sort_keys=True, indent=2) + "\n")
print("Candidate policy compiled with neverallow checks;", len(existing), "existing and",
      len(decisions), "candidate access checks and", len(labels), "label checks passed")
