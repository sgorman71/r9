"""Original ARM64 BpHwDevice -> simulated Parcel bridge -> ARM32 BnHwDevice."""
import hidl_support as hb
import hashlib
import struct
import unicorn as uc
from unicorn.arm64_const import *
from elftools.elf.elffile import ELFFile
from fiio_stub import ROOT, Stub
from open_stream import Open, Config, TOKEN, OPEN

C = 0x100000
TX, FINISH, USER = 0x200000, 0x200004, 0x200008
ADDR, CFG, META, CALLBACK, TARGET, VT, OUT, DESC, SUG, REMOTE, DEVICE = range(0x210000,0x210b00,256)
BUS, SUB, TRACKS = 0x220000,0x230000,0x240000
STOP = 0x2ff000
HASHES = ('7bf467f258ce16a7f71fc17c73bf9ecc71685a65bf1fd5d9752b3b7f4500c1b4',
          '65d4e5eaf270deffc30e6bc5980f062343d919e013dcf0690b2dd3e3c3148732')

class Client:
    def __init__(self, msg=Open(), *, fail='', **service):
        self.fail=fail
        self.service=service
        self.server=None
        self.ops=[]
        self.results=[]
        self.reads=[]
        self.msg=msg
        self.vm=v=uc.Uc(uc.UC_ARCH_ARM64,uc.UC_MODE_ARM)
        v.mem_map(0,0x300000)
        for base,suffix,digest in zip((0,C),('','.common'),HASHES):
            with (ROOT.parents[1]/'system/system/lib64'/f'android.hardware.audio{suffix}@6.0.so').open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
                    raise ValueError('unexpected system library')
                for seg in ELFFile(f).iter_segments():
                    if seg['p_type']=='PT_LOAD':v.mem_write(base+seg['p_vaddr'],seg.data())
        hb.load(v,64)
        self.r,self.w=v.reg_read,v.reg_write
        for key,val in [(0xb2110,DESC),(DESC,DESC+8),(CALLBACK+32,TARGET),
                        (TARGET,VT),(VT+48,USER),(REMOTE,VT),(VT,TX)]:
            self.put(key,val)
        v.mem_write(DESC+8,TOKEN.encode()+b'\0')
        inp=dict(msg.operations())
        for key,addr in [('device',ADDR),('config',CFG),('metadata',META),
                         ('bus',BUS),('submix',SUB),('tracks',TRACKS)]:
            if len(inp[key])>65536:raise ValueError('fixture exceeds emulator slot')
            if inp[key]:v.mem_write(addr,inp[key])
        self.put(ADDR+16,BUS)
        self.put(ADDR+32,SUB)
        self.put(META,TRACKS if inp['tracks'] else 0)
        for lo,hi in [(hb.BASE+0x96300,hb.BASE+0x96360),(0xa3f40,0xa5000),(C+0x3ed0,C+0x3f40),(TX,USER)]:
            v.hook_add(uc.UC_HOOK_CODE,self.hook,begin=lo,end=hi)

    def put(self,a,x):
        self.vm.mem_write(a,struct.pack('<Q',x))
    def get(self,a):
        return struct.unpack('<Q',self.vm.mem_read(a,8))[0]
    def x(self,i):
        return self.r(UC_ARM64_REG_X0+i)
    def hook(self,v,pc,size,_):
        a,b,c,d,e,f=[self.x(i) for i in range(6)]
        lr=self.r(UC_ARM64_REG_LR)
        out=0
        name=None
        if pc in (0xa42d0,0xa42e0):
            self.w(UC_ARM64_REG_PC,C+(0x3074 if pc==0xa42d0 else 0x3140))
            return
        if pc==0xa4200:
            name='token'
            payload=bytes(v.mem_read(b,len(TOKEN))).decode()
        elif pc==0xa42c0:
            name='handle' if len(self.ops)==1 else 'flags'
            payload=struct.pack('<I',b&0xffffffff)
        elif pc==0xa42b0:
            name,h={ADDR:('device',1),CFG:('config',2),META:('metadata',3)}[b]
            self.put(d,h)
            buf=v.mem_read(b,c)
            for i in {1:[16,32],2:[],3:[0]}[h]:
                struct.pack_into('<Q',buf,i,0)
            payload=bytes(buf)
        elif pc in (C+0x3ef0,hb.BASE+0x96340,hb.BASE+0x96310):
            dest={C+0x3ef0:0x47038,hb.BASE+0x96340:0x42f60,hb.BASE+0x96310:0x42f68}
            self.w(UC_ARM64_REG_PC,hb.BASE+dest[pc])
            return
        elif pc==hb.BASE+0x96350:
            assert e==1 and f in (16,32)
            name={16:'bus',32:'submix'}[f]
            payload=bytes(v.mem_read(b,c))
        elif pc==C+0x3f20:
            assert e==3 and f==0
            name='tracks'
            payload=bytes(v.mem_read(b,c)) if c else b''
            self.put(d,4)
        elif pc==0xa4210:self.put(self.x(8),REMOTE)
        elif pc==TX:
            assert b==OPEN and e==0 and a==REMOTE
            self.server=Stub(operations=self.ops,**self.service)
            rc=self.server.run()
            if self.server.trap:raise RuntimeError(self.server.trap)
            if rc:out=rc
            else:
                assert self.server.completions==1
                self.parts=list(self.server.reply)
                self.back=lr
                obj=self.get(f+32)
                self.status_slot=self.get(obj+8)
                fn=self.get(self.get(obj)+48)
                assert fn==0x55fc0
                self.w(UC_ARM64_REG_X0,obj)
                self.w(UC_ARM64_REG_X1,d)
                self.w(UC_ARM64_REG_LR,FINISH)
                self.w(UC_ARM64_REG_PC,fn)
                return
        elif pc==FINISH:
            self.reply_read_status=struct.unpack("<i",v.mem_read(self.status_slot,4))[0]
            lr=self.back
        elif pc in (0xa4220,0xa4250,0xa4bc0,0xa4770):
            key={0xa4220:'status',0xa4250:'result',0xa4bc0:'binder',0xa4770:'suggested'}[pc]
            k,value=self.parts.pop(0)
            assert k==key
            self.reads.append(key)
            if self.fail=='read_'+key:out=-22
            elif key=='status':self.put(a,1 if self.fail=='exception' else value)
            elif key=='result':v.mem_write(b,struct.pack('<I',value))
            elif key=='binder':self.put(b,REMOTE if value else 0)
            else:
                assert b==len(value)==88
                v.mem_write(SUG,value)
                self.put(c,1)
                self.put(d,SUG)
        elif pc==0xa4bd0:self.put(self.x(8),self.get(a))
        elif pc==USER:
            self.results.append((struct.unpack('<i',v.mem_read(b,4))[0],bool(self.get(c)),
                                 Config.unpack(v.mem_read(d,88))))
        elif pc==0xa4230:self.put(a,b&0xffffffff)
        elif pc not in (0xa41e0,0xa41f0,0xa4100,0xa4240,0xa4130):
            raise RuntimeError(f'unhandled proxy call {pc:x} from {lr:x}')
        if name:
            if self.fail=='write_'+name:out=-22
            else:self.ops.append((name,payload))
        self.w(UC_ARM64_REG_X0,out&0xffffffff)
        self.w(UC_ARM64_REG_PC,lr)

    def run(self):
        self.w(UC_ARM64_REG_SP,0x2f0000)
        self.w(UC_ARM64_REG_LR,STOP)
        for i,value in enumerate((DEVICE,0,self.msg.handle,ADDR,CFG,self.msg.flags,META,CALLBACK,OUT)):
            self.w(UC_ARM64_REG_X0+i,value&0xffffffffffffffff)
        self.vm.emu_start(0x46be8,STOP,count=5000)
        assert self.r(UC_ARM64_REG_PC)==STOP and self.r(UC_ARM64_REG_SP)==0x2f0000
        return struct.unpack('<i',self.vm.mem_read(OUT,4))[0]

    def checked_open(self):
        """Require independent transport, completion and stream checks."""
        status=self.run()
        if status:
            raise RuntimeError('proxy status',status)
        if self.reply_read_status or len(self.results)!=1 or self.parts:
            raise RuntimeError('incomplete callback',self.reply_read_status)
        result,stream,cfg=self.results[0]
        if stream != (result==0):
            raise ValueError('inconsistent stream and result')
        return result,stream,cfg
