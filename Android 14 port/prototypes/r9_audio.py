"""IDevice 6.0 host model. Deliberately has no Binder or device transport."""
from dataclasses import dataclass
from pathlib import Path
import csv
import re
import struct

DATA = Path(__file__).resolve().parents[1] / 'analysis'
TOKEN = 'android.hardware.audio@6.0::IDevice'
# Symbolic request buffers. Child objects have their own entries in a real Parcel.
@dataclass(frozen=True)
class Buffer:
    name: str
    root: bytes
    children: tuple = ()

@dataclass(frozen=True)
class Request:
    number: int
    fields: tuple
    token: str = TOKEN

@dataclass(frozen=True)
class Reply:
    status: str
    result: str
    values: tuple = ()

def layouts():
    """Read proxy writes and stub reads independently from archived disassembly."""
    sides = {'system/system/lib64': {}, 'vendor/lib': {}}
    for line in (DATA/'parcel-trace.txt').read_text().splitlines():
        if not line.startswith(' '):
            path, _, method = line.split()
            fields = sides[path][method] = []
            continue
        if ('Parcel::read' if path.endswith('64') else 'Parcel::write') in line:
            continue  # Reply direction
        match = re.search(r'Parcel::(?:read|write)(Int32|Uint32|Float|Bool|Buffer)\(', line)
        if match:
            kind = match[1]
            if kind == 'Buffer':
                reg = 'w2' if path.endswith('64') else 'r1'
                size = re.findall(r'movs? '+reg+r', #(0x[0-9a-f]+|\d+)', line)[-1]
                kind += str(int(size, 0))
            fields.append(kind)
        if 'Embedded' in line:
            fields.append('embedded')
    return sides.values()

PROXY, STUB = layouts()
with (DATA/'transactions.csv').open() as f:
    CLIENT = {row['method']:int(row['Fiio64']) for row in csv.DictReader(f)
              if row['interface']=='Device' and row['method'] in PROXY}
SERVER = {int(row[0]):row[3] for row in
          (line.split() for line in (DATA/'server.txt').read_text().splitlines())}

def render(fields):
    """Describe typed operations, without flattening embedded objects into bytes."""
    shape = []
    for value in fields:
        if isinstance(value, Buffer):
            if type(value.root) is not bytes:
                raise ValueError('root')
            shape.append('Buffer'+str(len(value.root)))
            if value.children:
                shape.append('embedded')
        else:
            kind, raw = value
            if type(raw) is not bytes or len(raw)!=4 or kind not in ('Int32','Uint32','Float','Bool'):
                raise ValueError('scalar')
            shape.append(kind)
    return shape

def scalar(kind, value):
    fmt = {'Int32':'i','Uint32':'I','Float':'f','Bool':'I'}[kind]
    if type(value) is not {'Int32':int,'Uint32':int,'Float':float,'Bool':bool}[kind]:
        raise ValueError('scalar type')
    try:
        return kind, struct.pack('<'+fmt, value)
    except (struct.error, OverflowError) as exc:
        raise ValueError('scalar range') from exc

def request(name, *args):
    fields = []
    for kind, value in zip((k for k in PROXY[name] if k!='embedded'), args, strict=True):
        fields.append(value if kind.startswith('Buffer') else scalar(kind,value))
    if render(fields)!=PROXY[name]:
        raise ValueError('client layout')
    return Request(CLIENT[name],tuple(fields))

def config(rate):
    # Only the leading fields of this synthetic fixture carry data.
    return Buffer('AudioConfig',struct.pack('<III',rate,3,5)+bytes(76))

def playback(rate=44100):
    return request('openOutputStream',1,Buffer('DeviceAddress',bytes(48),('mock address',)),
                   config(rate),0,Buffer('SourceMetadata',bytes(16),('mock track',)))

def gain(index):
    return request('setCodecParam',2,index,0,0)

def output(tile,index):
    if type(index)!=int or tile not in ('line','balanced') or not 0<=index<(3 if tile=='line' else 2):
        raise ValueError('unknown tile selection')
    return request('setCodecParam',5,index+(3 if tile=='balanced' else 0),0,0)

class Mock:
    """Conservative test policy, not a claim about the firmware's safety checks."""
    def __init__(self):
        self.restart()

    def restart(self):
        self.muted = True
        self.controls = {}
        self.volume = None
        self.master = 0.0
        self.stream = None

    def accept(self, req):
        if req.token!=TOKEN or type(req.number)!=int:
            raise ValueError('interface')
        name = SERVER.get(req.number)
        if name not in STUB or render(req.fields)!=STUB[name]:
            raise ValueError('server layout')
        args = [v if isinstance(v,Buffer) else
                struct.unpack('<'+{'Int32':'i','Uint32':'I','Float':'f','Bool':'I'}[v[0]],v[1])[0]
                for v in req.fields]
        ok = Reply('OK','OK')
        invalid = Reply('OK','INVALID_ARGUMENTS')
        if name=='openOutputStream':
            handle,device,cfg,flags,metadata = args
            if (device.name,cfg.name,metadata.name)!=('DeviceAddress','AudioConfig','SourceMetadata'):
                raise ValueError('buffer order')
            if handle!=1 or flags or device!=playback().fields[1] or metadata!=playback().fields[4]:
                return invalid
            if cfg not in (config(44100),config(96000)):
                return Reply('OK','INVALID_ARGUMENTS',(None,config(44100)))
            if self.stream or not self.muted:
                return Reply('OK','INVALID_STATE')
            self.stream = 'mock-IStreamOut'
            return Reply('OK','OK',(self.stream,cfg))
        if name=='getCodecParam':
            if args[0] not in self.controls:
                return invalid
            return Reply('OK','OK',(self.controls[args[0]],0,0))
        if name=='getMasterVolume':
            return Reply('OK','OK',(self.master,))
        if name=='getMasterMute':
            return Reply('OK','OK',(self.muted,))
        if name=='setMasterMute':
            if args[0] not in (0,1):
                return invalid
            if not args[0] and (not self.stream or self.volume is None or set(self.controls)!={2,5}):
                return Reply('OK','INVALID_STATE')
            self.muted = bool(args[0])
            return ok
        if name=='setMasterVolume':
            if not 0 <= args[0] <= 1:
                return invalid
            self.master = args[0]
            return ok
        if name in ('setOutputState','getOutputState'):
            return Reply('OK','NOT_SUPPORTED')
        if not self.muted or not self.stream:
            return Reply('OK','INVALID_STATE')
        if name=='setMasterVolumeDac':
            if args[0] not in (0,1,17):
                return invalid
            self.volume = args[0]
            return ok
        if name=='setCodecParam':
            key,value,b,c = args
            if b or c or value not in {2:(0,1),5:range(5)}.get(key,()):
                return invalid
            if key==5:
                self.controls.clear()
            self.volume = None
            self.controls[key] = value
            return ok
        raise ValueError('unsupported')

if __name__=='__main__':
    mock = Mock()
    for msg in (playback(),output('line',0),gain(0),request('setMasterVolumeDac',1),
                request('getCodecParam',2),request('getCodecParam',5),request('getMasterMute')):
        response = mock.accept(msg)
        print(msg.number,SERVER[msg.number],render(msg.fields),response.result,
              response.values[:1] if response.values else '')
