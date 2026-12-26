"""Prepare the isolated recorder from reviewed sources only."""
from pathlib import Path
import runpy
import sys

here = Path(__file__).resolve().parent
rom = runpy.run_path(str(here / "rom.py"))
tools, libc, out = map(Path, sys.argv[1:])
out.mkdir()
files = {"events": rom["compile_events"](tools, libc),
         "inventory": rom["edit"](rom["NUM"], b""),
         "probe": rom["edit"](rom["PROBE"], rom["SVC"]["PROBE"].encode()),
         "guest.sh": (here / "guest.sh").read_bytes()}
for name in rom["CD"].values():
    files[name] = rom["disc"](name).encode()
for name, data in files.items():
    target = out / name
    target.write_bytes(data)
    target.chmod(0o755)
