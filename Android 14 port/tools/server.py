from elftools.elf.elffile import ELFFile
import capstone
e=ELFFile(open('scratch/vendor/lib/android.hardware.audio@6.0.so','rb'));s=e.get_section_by_name('.text');a=s['sh_addr'];d=s.data();c=capstone.Cs(capstone.CS_ARCH_ARM,capstone.CS_MODE_THUMB)
for x in e.get_section_by_name('.dynsym').iter_symbols():
 if 'BnHwDevice10onTransact' in x.name:
  pc=x['st_value']&~1
  import struct
  table=pc+38
  for n,off in enumerate(struct.unpack_from('<33H',d,table-a),1):
   t=table+2*off
   def branch(t,op):
    return next(int(y.op_str[1:],16) for y in c.disasm(d[t-a:t-a+48],t) if y.mnemonic.split('.')[0]==op and y.op_str.startswith('#'))
   end=branch(branch(t,'beq'),'b')
   target=branch(end,'blx')
   i=(target-e.get_section_by_name('.plt')['sh_addr']-32)//16
   rel=e.get_section_by_name('.rel.plt').get_relocation(i)
   name=e.get_section_by_name('.dynsym').get_symbol(rel['r_info_sym']).name
   print(n,hex(t),hex(target),name.split('_hidl_')[-1].split('EP')[0])
