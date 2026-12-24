"""Recover the initial selector table and HIDL signatures from the known beta."""
from elftools.elf.elffile import ELFFile
from pathlib import Path
import hashlib, struct, subprocess, re
p=Path('scratch/vendor/lib/hw/audio.primary.sdm660.so')
data=p.read_bytes()
assert hashlib.sha256(data).hexdigest()=='cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78'
with p.open('rb') as f:
    e=ELFFile(f)
    sym=e.get_section_by_name('.dynsym').get_symbol_by_name('codec_params_table')[0]
    def offset(addr):
        return next(e.address_offsets(addr))
    pos=offset(sym['st_value'])
    print('codec_params_table',hex(sym['st_value']),sym['st_size'])
    for i in range(sym['st_size']//4):
        ptr=struct.unpack_from('<I',data,pos+i*4)[0]
        print(i,data[offset(ptr):].split(b'\0',1)[0].decode() if ptr else '-')
for path in ('scratch/vendor/lib/android.hardware.audio@6.0.so','scratch/vendor/lib/hw/android.hardware.audio@6.0-impl.so'):
    print(path)
    with open(path,'rb') as f:
        for x in ELFFile(f).get_section_by_name('.dynsym').iter_symbols():
            if re.search(r'(?:BpHwDevice\d+_hidl_|implementation6Device\d+)(?:openOutputStream|[sg]et(?:OutputState|CodecParam|MasterVolumeDac|MasterVolume|MasterMute))E',x.name):
                print(hex(x['st_value']&~1),subprocess.check_output(['c++filt',x.name],text=True).strip())
