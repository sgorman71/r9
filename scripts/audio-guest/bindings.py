"""Build a disposable R9 client variant from the stock GSI proxy table."""
import hashlib
from pathlib import Path
import re
import struct
import sys

report = (Path(__file__).resolve().parents[2] / 'Android 14 port/README.md').read_text()
table = report.split('IPrimaryDevice method IDs and call sites')[1].split('</details>')[0]
rows = [line.split(' | ') for line in table.splitlines() if re.match(r'^\| \d+ ', line)]
original = Path(sys.argv[1]).read_bytes()
if hashlib.sha256(original).hexdigest() != '37979c197873ca7bc95dd0378051660a0b5a084e1671d9377b8a2a0aa26f3afc':
    raise ValueError("Unexpected Android 14 binding")
variant = bytearray(original)
handlers = {row[3]: i for i, row in enumerate(rows, 1)}
sites = set()
for code, row in enumerate(rows[:41], 1):
    address = int(row[2], 16)
    target = handlers[row[1]]
    if target != (1 if code == 1 else code + (6 if code <= 7 else 8)):
        raise ValueError(row[1])
    # In this ELF, .text VAs equal file offsets. Only MOV W1,#id changes.
    if struct.unpack_from('<I', original, address)[0] != (0x52800001 | code << 5):
        raise ValueError(hex(address))
    struct.pack_into('<I', variant, address, 0x52800001 | target << 5)
    sites.add(address)
changed = {i & ~3 for i, (a,b) in enumerate(zip(original,variant)) if a != b}
if len(handlers) != 49 or len(sites) != 41 or changed != sites - {0x51468}:
    raise ValueError("Unexpected proxy diff")
with open(sys.argv[2], 'xb') as output:
    output.write(variant)
print('Verified 40 remapped device sites, SHA-256', hashlib.sha256(variant).hexdigest())
