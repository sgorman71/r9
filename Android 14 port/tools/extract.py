import struct,glob,hashlib,bz2,lzma,io,collections,sys,os
def parse(b):
 f=io.BytesIO(b)
 def var():
  n=i=0
  while True:
   c=f.read(1)[0]; n|=(c&127)<<i
   if c<128:return n
   i+=7
 d=collections.defaultdict(list)
 while f.tell()<len(b):
  k=var(); assert k%8 in (0,2)
  d[k>>3].append(var() if k%8==0 else f.read(var()))
 return d
f=open(glob.glob('R9*.zip')[0],'rb')
f.seek(2487)
magic,v,n,s=struct.unpack('>4sQQI',f.read(24))
assert magic==b'CrAU' and v==2
m=parse(f.read(n)); base=f.tell()+s
for b in m[13]:
 p=parse(b); name=p[1][0].decode(); ops=list(map(parse,p[8]))
 info=parse(p[7][0]);size=info[1][0]
 print(name,size,collections.Counter(o[1][0] for o in ops),flush=True)
 if name not in sys.argv[1:]:continue
 with open('scratch/'+name+'.img','w+b') as out:
  out.truncate(size)
  for o in ops:
   t=o[1][0]
   if t==6:continue
   f.seek(base+o[2][0]);data=f.read(o[3][0])
   if o[8]:assert hashlib.sha256(data).digest()==o[8][0]
   data={0:bytes,1:bz2.decompress,8:lzma.decompress}[t](data)
   for e in map(parse,o[6]):
    out.seek(e[1][0]*4096);n=e[2][0]*4096;out.write(data[:n]);data=data[n:]
  out.seek(0);assert hashlib.file_digest(out,'sha256').digest()==info[2][0]
  print('verified',name,flush=True)
