"""Find FiiO proxy and stub parcel operations in ARM64 and ARM32."""
import capstone as cs, re, subprocess
from elftools.elf.elffile import ELFFile
for path in ('system/system/lib64','vendor/lib'):
    e=ELFFile(open('scratch/'+path+'/android.hardware.audio@6.0.so','rb'))
    symbols=e.get_section_by_name('.dynsym')
    plt=e.get_section_by_name('.plt')['sh_addr']+32
    rel=e.get_section_by_name('.rela.plt' if e.elfclass==64 else '.rel.plt')
    names={plt+i*16:symbols.get_symbol(r['r_info_sym']).name for i,r in enumerate(rel.iter_relocations())}
    sec=e.get_section_by_name('.text')
    code=sec.data()
    c=cs.Cs(cs.CS_ARCH_ARM64,0) if e.elfclass==64 else cs.Cs(cs.CS_ARCH_ARM,cs.CS_MODE_THUMB)
    for s in sorted(symbols.iter_symbols(),key=lambda s:s['st_value']):
        m=re.search(('Bp' if e.elfclass==64 else 'Bn')+r'HwDevice\d+_hidl_((?:get|set)(?:CodecParam|MasterVolumeDac|OutputState|MasterVolume|MasterMute)|openOutputStream)EP',s.name)
        if not m:continue
        pc=s['st_value']&~1
        start=pc-sec['sh_addr']
        print(path,hex(pc),m[1])
        prev=[]
        for x in c.disasm(code[start:start+s['st_size']],pc):
            if x.mnemonic in ('bl','blx') and x.op_str.startswith('#'):
                n=names.get(int(x.op_str[1:],16),'')
                if any(k in n for k in ('Parcel','Embedded','Status','Binder')) and not any(k in n for k in ('D1Ev','C1Ev','onBinder','toBinder')):
                    print(' ',hex(x.address),subprocess.check_output(['c++filt',n],text=True).strip(),';', ' | '.join(prev[-8:]))
            prev.append(x.mnemonic+' '+x.op_str)
