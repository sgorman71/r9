"""Offline ID consistency check only. No hardware access or parcel encoding."""
import csv
from pathlib import Path
with (Path(__file__).resolve().parents[1]/'analysis/transactions.csv').open() as f:
    rows=list(csv.DictReader(f))
assert len(rows)==109
assert all(r['Fiio32_proxy']==r['Fiio64'] for r in rows)
server={int(r['Fiio32_IDevice_server']):r['method'] for r in rows if r['interface']=='Device'}
assert len(server)==33
def resolve(method):
    if method not in server.values():
        raise ValueError('unknown operation')
    return next(i for i,name in server.items() if name==method)
for row in rows:
    if row['interface']=='Device' and row['AOSP13_14']:
        assert server[resolve(row['method'])]==row['method']
assert server[9]=='getMasterVolume' and resolve('openOutputStream')==17
assert server[2]=='setMasterVolumeDac' and resolve('setMasterVolume')==8
try:
    resolve('invalid')
except ValueError:
    pass
else:
    raise AssertionError('unknown operation accepted')
print('PASS: both proxy maps agree, 33 server entries, two collision checks, unknown name rejected')
