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

# Feed typed mock payloads through real Device methods and the primary HAL.
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'prototypes'))
from r9_audio import gain, output, request, SERVER
base=0x100000
u.mem_map(base,0x40000)
with open('scratch/vendor/lib/hw/android.hardware.audio@6.0-impl.so','rb') as impl:
    assert hashlib.file_digest(impl,'sha256').hexdigest()=='ae93a74175603e31aa1e44452ec5943ac159f25605476e1ffe4cfee3d9156e73'
    for seg in ELFFile(impl).iter_segments():
        if seg['p_type']=='PT_LOAD':u.mem_write(base+seg['p_vaddr'],seg.data())
def put(addr,value):
    u.mem_write(addr,struct.pack('<I',value))
def get(addr):
    return struct.unpack('<I',u.mem_read(addr,4))[0]
w(UC_ARM_REG_C1_C0_2,0xf00000)
w(UC_ARM_REG_FPEXC,0x40000000)
dev,wrapper,result,sp=0xd0000,0xd8000,0xd9000,0xef000
put(wrapper+12,dev)
w(UC_ARM_REG_R7,dev)
u.emu_start(0x4a798,0x4a79c,count=1)
u.emu_start(0x4a8b8,0x4a920,count=100)
assert [get(dev+i) for i in (0xa8,0xac,0xb0,0xc0,0xc4)]==[0x4eedc,0x49978,0x4ef54,0x4f194,0x4f15c]
for msg,expected in [(gain(1),'DAC PO Gain'),(output('balanced',1),'Audio POLO Mode'),
                     (output('line',2),'Audio POLO Mode'),(request('setMasterVolumeDac',17),'DAC Playback Volume')]:
    name=SERVER[msg.number]
    method={'setCodecParam':0x13ff8,'setMasterVolumeDac':0x13f4c}[name]
    args=[struct.unpack('<I',b)[0] for _,b in msg.fields]
    names,writes=[],[]
    put(result+24,0xffffffff)
    for reg,value in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_SP,UC_ARM_REG_LR),
                         (result,wrapper,sp,0xff000)):
        w(reg,value)
    for i,value in enumerate(args):
        if i<2:w((UC_ARM_REG_R2,UC_ARM_REG_R3)[i],value)
        else:put(sp+4*(i-2),value)
    u.emu_start(base+method+1,0xff000,count=500)
    assert r(UC_ARM_REG_PC)==0xff000 and get(result+24)==0
    assert names==[expected] and writes==[(0,args[0 if len(args)==1 else 1])]
    print('Device -> HAL',name,args,names,writes,'result',get(result+24))
for literal,pc in [(0x4f4bc,0x4f1cc),(0x4f4c0,0x4f1d0),(0x4f4c4,0x4f1e4),(0x4f4c8,0x4f1e8),(0x4f4cc,0x4f1f8)]:
    address=(get(literal)+pc)&0xffffffff
    print(hex(address),bytes(u.mem_read(address,48)).split(b'\0')[0].decode())
