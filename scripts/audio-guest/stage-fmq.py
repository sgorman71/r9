"""Extract just the two pinned EventFlag runtimes from the offline system image."""
import hashlib
import mmap
from pathlib import Path
import runpy
import sys

parts = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'r9-partitions.py'))
wanted = {
    '/system/lib/libfmq.so': 'cc19fb1bbcf5750cf85053afa2d0bb0b9af13667402c7a1233338a8f38c68e85',
    '/system/lib64/libfmq.so': 'af4445e8ff9545a01127ee6c7b1f0cfcb5ba8b32580e61d597f320ab93883054',
}
with open(sys.argv[1], 'rb') as image, mmap.mmap(image.fileno(), 0, access=mmap.ACCESS_READ) as raw:
    fs = parts['M']['Ext4'](raw)
    for path, _, inode in parts['entries'](fs):
        if path in wanted:
            data = fs.content(inode)
            if hashlib.sha256(data).hexdigest() != wanted.pop(path):
                raise ValueError(f'Unexpected runtime {path}')
            (Path(sys.argv[2]) / path[1:]).write_bytes(data)
if wanted:
    raise ValueError(f'Missing runtimes {list(wanted)}')
