"""Emulate two beta ARM functions. Intercept mixer calls in private memory."""
from elftools.elf.elffile import ELFFile
import struct, hashlib, unicorn as uc
from unicorn.arm_const import *
f=open('scratch/vendor/lib/hw/audio.primary.sdm660.so','rb')
assert hashlib.file_digest(f,'sha256').hexdigest()=='cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78'
e=ELFFile(f)
u=uc.Uc(uc.UC_ARCH_ARM,uc.UC_MODE_ARM)
u.mem_map(0,0x100000)
for seg in e.iter_segments():
    if seg['p_type']=='PT_LOAD':u.mem_write(seg['p_vaddr'],seg.data())
# Resolve the codec table pointer via Android packed ARM REL at zero load bias.
raw=e.get_section_by_name('.rel.dyn').data()
assert raw[:4]==b'APS2'
stream=iter(raw[4:])
def leb():
    value=shift=0
    for b in stream:
        value|=(b&127)<<shift
        shift+=7
        if b<128:return value-(1<<shift) if b&64 else value
    raise EOFError
count,off=leb(),leb()
found=False
while count:
    size,flags=leb(),leb()
    assert 0<size<=count and flags<4
    count-=size
    if flags&2:delta=leb()
    if flags&1:info=leb()
    for _ in range(size):
        off+=delta if flags&2 else leb()
        if not flags&1:info=leb()
        if off==0xaf1bc:
            sym=e.get_section_by_name('.dynsym').get_symbol(info>>8)
            assert sym.name=='codec_params_table' and info&255==21
            u.mem_write(off,struct.pack('<I',sym['st_value']))
            found=True
assert found
r=u.reg_read
w=u.reg_write
def intercept(cpu,pc,size,user):
    if pc==0xa9c00:
        names.append(bytes(cpu.mem_read(r(UC_ARM_REG_R1),48)).split(b'\0')[0].decode())
        w(UC_ARM_REG_R0,1)
    elif pc==0xaa440:
        writes.append((r(UC_ARM_REG_R1),r(UC_ARM_REG_R2)))
        w(UC_ARM_REG_R0,0)
    else:
        assert pc==0xa97c0,hex(pc)
        w(UC_ARM_REG_R0,0)
    w(UC_ARM_REG_PC,r(UC_ARM_REG_LR))
u.hook_add(uc.UC_HOOK_CODE,intercept,begin=0xa9710,end=0xad25f)
for selector,label,values in [(None,'DAC Playback Volume',[0,1,17]),(2,'DAC PO Gain',[0,1]),(5,'Audio POLO Mode',range(5))]:
    for value in values:
        names,writes=[],[]
        for reg,arg in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_SP,UC_ARM_REG_LR),
                           (0xd0000,value if selector is None else selector,value,0,0xef000,0xff000)):
            w(reg,arg)
        u.emu_start(0x4eedc if selector is None else 0x49978,0xff000,count=500)
        assert r(UC_ARM_REG_PC)==0xff000 and r(UC_ARM_REG_R0)==0
        assert names==[label] and writes==[(0,value)],(names,writes)
        print(selector,label,writes)
