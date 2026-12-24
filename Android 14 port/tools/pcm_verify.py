"""R9-02. Run from the workspace parent of Android 14 port. No device IO."""
import hashlib, struct
from pathlib import Path
import numpy as np
import unicorn as uc
from unicorn.arm_const import *
from elftools.elf.elffile import ELFFile

p=Path('scratch/vendor/lib/hw/audio.primary.sdm660.so')
digest=hashlib.sha256(p.read_bytes()).hexdigest()
assert digest=='cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78'
print('HAL SHA256',digest)
u=uc.Uc(uc.UC_ARCH_ARM,uc.UC_MODE_ARM)
u.mem_map(0,0x100000)
with p.open('rb') as f:
    elf=ELFFile(f)
    for seg in elf.iter_segments():
        if seg['p_type']=='PT_LOAD':
            u.mem_write(seg['p_vaddr'],seg.data())
    sym=elf.get_section_by_name('.dynsym')
    plt={sym.get_symbol(r['r_info_sym']).name:elf.get_section_by_name('.plt')['sh_addr']+32+i*16
         for i,r in enumerate(elf.get_section_by_name('.rel.plt').iter_relocations())}
src,dst,obj,stack,stop=0x200000,0x400000,0x600000,0x62f000,0x800000
u.mem_map(src,0x110000)
u.mem_map(dst,0x110000)
u.mem_map(obj,0x30000)
reg=u.reg_write
reg(UC_ARM_REG_C1_C0_2,0xf00000)
reg(UC_ARM_REG_FPEXC,0x40000000)
def word(a,x):
    u.mem_write(a,struct.pack('<I',x))
def invoke(pc,r0,r1,r2,end):
    for r,x in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_LR,UC_ARM_REG_SP),
                   (r0,r1,r2,stop,stack)):
        reg(r,x)
    u.emu_start(pc,end,timeout=20000000)
    assert u.reg_read(UC_ARM_REG_PC)==end
# Resolve the internal conversion call. Simulate successful malloc and non-offload.
assert plt['pcmint_convert_pcmfloat']==0xacb90
word(0xacb90,0xea000000|(((0x96270-0xacb98)//4)&0xffffff))
for name,value in [('malloc',dst),('is_offload_usecase',0)]:
    a=plt[name]
    word(a,0xe59f0000) # ldr r0, [pc]
    word(a+4,0xe12fff1e) # bx lr
    word(a+8,value)
assert struct.unpack('<f',u.mem_read(0x96290,4))[0]==2**31

def packed(x):
    buf=x.view('u1').reshape(-1,4)[:,:3].tobytes()
    u.mem_write(src,buf)
    u.mem_write(dst+4*len(x),b'guard')
    invoke(0x96020,dst,src,len(x),stop)
    assert u.mem_read(dst+4*len(x),5)==b'guard'
    out=np.frombuffer(u.mem_read(dst,4*len(x)),'<u4')
    assert np.array_equal(out,x)
    return out
def floating(x):
    assert len(x)%2==0
    buf=(x.astype('<f4')*np.float32(2**-23)).tobytes()
    u.mem_write(src,buf)
    u.mem_write(dst+len(buf),b'guard')
    invoke(0x9a308,obj,src,len(buf),plt['pcm_write'])
    assert u.reg_read(UC_ARM_REG_R1)==dst and u.reg_read(UC_ARM_REG_R2)==len(buf)
    assert u.mem_read(dst+len(buf),5)==b'guard'
    out=np.frombuffer(u.mem_read(dst,len(buf)),'<i4')
    assert np.array_equal(out,x<<8)
    return out
x=np.array([0x123456,-0x123457],dtype='<i4')
for label,out in [('packed',packed(x.astype('<u4')&0xffffff)),('float',floating(x))]:
    print(label,'bytes',out.tobytes().hex(' '),'words',*[f'{v:04x}' for v in out.view('<u2')])
for n in (1,2,7,15,16,17,31,32,33,1025):
    packed(np.arange(n,dtype='<u4')*7919&0xffffff)
print('Scalar, NEON and tail lengths passed')
block=1<<18
for i in range(0,1<<24,block):
    packed(np.arange(i,i+block,dtype='<u4'))
print('Packed 24: 16777216/16777216 zero-extended exactly')
for i in range(-(1<<23),1<<23,block):
    floating(np.arange(i,i+block,dtype='<i4'))
print('PCM float: 16777216/16777216 normalized signed 24-bit values produced x << 8 at pcm_write boundary')

# Select the ordinary PCM path. No mixer or actual device is present.
for addr in (0x98fa8, *(plt[n] for n in ('update_hw_pcm_config_params',
        'update_current_play_info','send_audio_params_change_broadcast',
        'update_last_play_sample_rate','__android_log_print','update_deepbuffer_write_state'))):
    word(addr,0xe3a00000)
    word(addr+4,0xe12fff1e)
word(obj+0xf8,5) # AUDIO_FORMAT_PCM_FLOAT
for rate in (44100,96000):
    u.mem_write(obj+0xac,struct.pack('<5I',2,rate,1920,2,1))
    word(obj+0xf0,rate)
    reg(UC_ARM_REG_R3,0)
    invoke(0x989cc,obj,0,0,plt['pcm_open'])
    config=u.reg_read(UC_ARM_REG_R3)
    fields=struct.unpack('<5I',u.mem_read(config,20))
    assert fields==(4,rate,1920,2,0)
    print('pcm_open: channels, rate, period size, period count, format',fields)
rng=np.random.default_rng(582)
x=rng.integers(-2**23,2**23,size=8192,dtype='<i4')
buf=(x.astype('<f4')*np.float32(2**-23)).tobytes()
u.mem_write(src,buf)
invoke(0x98870,obj,src,len(buf),plt['pcm_write'])
assert u.reg_read(UC_ARM_REG_R2)==len(buf)
data=u.mem_read(u.reg_read(UC_ARM_REG_R1),len(buf))
words=np.frombuffer(data,'<u2').reshape(-1,4).astype('<u4')
for channel in (0,1):
    joined=words[:,2*channel] | (words[:,2*channel+1]<<16)
    assert np.array_equal(joined.view('<i4')>>8,x[channel::2])
print('Float dispatcher: 4096 randomized stereo frames recovered from four LE words each')

# Read the companion TinyALSA binary directly from the hash-checked vendor image.
from dissect.extfs import ExtFS
from io import BytesIO
with open('scratch/vendor.img','rb') as img:
    tiny=ExtFS(img).get('/lib/libtinyalsa.so').open().read()
assert hashlib.sha256(tiny).hexdigest()=='6c0fbd53d970f9f1130e2fea038e5a08b7a1ac98c412dbd41dbcb1bf8e629707'
u=uc.Uc(uc.UC_ARCH_ARM,uc.UC_MODE_THUMB)
reg=u.reg_write
u.mem_map(0,0x100000)
u.mem_map(obj,0x30000)
for seg in ELFFile(BytesIO(tiny)).iter_segments():
    if seg['p_type']=='PT_LOAD':
        u.mem_write(seg['p_vaddr'],seg.data())
invoke(0x46e9,0,0,0,stop)
assert u.reg_read(UC_ARM_REG_R0)==16
reg(UC_ARM_REG_R10,obj)
word(obj+16,0)
invoke(0x5507,0,0,0,0x551c)
assert u.reg_read(UC_ARM_REG_R2)==2
print('TinyALSA format 0: 16 bits, ALSA format ID 2 (S16_LE)')
