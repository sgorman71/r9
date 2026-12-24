from elftools.elf.elffile import ELFFile
import capstone,struct,sys
for f in sys.argv[1:]:
 e=ELFFile(open(f,'rb'));sym=e.get_section_by_name('.dynsym');s=e.get_section_by_name('.text');d=s.data();a=s['sh_addr']
 plt=e.get_section_by_name('.plt')['sh_addr']+32
 targets={plt+16*i:sym.get_symbol(r['r_info_sym']).name for i,r in enumerate(e.get_section_by_name('.rela.plt').iter_relocations())}
 for i,(b,) in enumerate(struct.iter_unpack('<I',d)):
  if b&0x7c000000!=0x14000000:continue
  pc=a+4*i;t=pc+((b&0x1ffffff)-(b&0x2000000))*4
  if 'CodecParam' not in targets.get(t,''):continue
  print(f,hex(pc),hex(t),targets[t])
  print([x.name for x in sym.iter_symbols() if x['st_value']<=pc<x['st_value']+x['st_size']])
  for x in capstone.Cs(capstone.CS_ARCH_ARM64,0).disasm(d[i*4-48:i*4+12],pc-48):print(hex(x.address),x.mnemonic,x.op_str)
