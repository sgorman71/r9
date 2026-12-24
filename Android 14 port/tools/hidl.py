import capstone,re
from elftools.elf.elffile import ELFFile
for arch in ['vendor/lib64','vendor/lib','system/system/lib64']:
 e=ELFFile(open('scratch/'+arch+'/android.hardware.audio@6.0.so','rb'))
 s=e.get_section_by_name('.text');d=s.data()
 for x in sorted(e.get_section_by_name('.dynsym').iter_symbols(),key=lambda x:x['st_value']):
  if not re.search(r'BpHw(PrimaryDevice|Device|DevicesFactory|StreamIn|StreamOut|Stream)\d+_hidl_',x.name):continue
  a=x['st_value']&~1;i=a-s['sh_addr']
  c=capstone.Cs(capstone.CS_ARCH_ARM64,0) if arch.endswith('lib64') else capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_THUMB if x['st_value']&1 else 0)
  print(arch,re.search('BpHw([A-Za-z]+)',x.name)[1],x.name.split('_hidl_')[1].split('EP')[0],[(hex(y.address),y.op_str) for y in c.disasm(d[i:i+x['st_size']],a) if y.mnemonic.startswith('mov') and re.match('[wr]1, #',y.op_str)])
