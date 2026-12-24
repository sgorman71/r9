"""Generate independent client and service names from the reviewed section 7 table."""
from pathlib import Path
import re

report = (Path(__file__).resolve().parents[2] / 'Android 14 port/README.md').read_text()
table = report.split('IPrimaryDevice method IDs and call sites')[1].split('</details>')[0]
rows = [line.split(' | ') for line in table.splitlines() if re.match(r'^\| \d+ ', line)]
assert len(rows) == 49
for key, col, count in [('standard', 1, 41), ('vendor', 3, 49)]:
    names = [row[col] for row in rows[:count]]
    assert len(set(names)) == count
    assert all(re.fullmatch('[a-zA-Z0-9]+', name) for name in names)
    print('static const char *const', key, '[] = {0,')
    for name in names:
        print(f'    "{name}",')
    print('};')
