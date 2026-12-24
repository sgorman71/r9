from dissect.extfs import ExtFS
import stat,io,zipfile,re,sys
pat=re.compile(rb'(?:fiio_control/|fiio\.init\.service|fiio\.current\.play\.device|fiio\.output\.device|fiiooutputmode|fiioaudioservice|(?:get|set)CodecParam|/vol_knob/|fiio\.use\.kernel\.play)[ -~]{0,60}',re.I)
def scan(p,d):
 if not any(x in d for x in (b'fiio',b'FiiO',b'CodecParam')):return
 hits=set()
 for key in (b'fiio_control/',b'fiio.init.service',b'fiio.current.play.device',b'fiio.output.device',b'fiioOutputMode',b'FiiOAudioService',b'CodecParam',b'/vol_knob/',b'fiio.use.kernel.play'):
  if key in d:
   for m in re.finditer(re.escape(key),d):hits.update(pat.findall(d[max(0,m.start()-3):m.end()+60]))
 if hits:print(p,*sorted(x.decode() for x in hits)[:45],sep='\t',flush=True)
def walk(n,p):
 for k,c in n.listdir().items():
  if k in ('.','..'):continue
  q=p+'/'+k
  if c.filetype==stat.S_IFDIR:walk(c,q)
  if c.filetype!=stat.S_IFREG:continue
  if k.endswith(('.apk','.jar')):
   with zipfile.ZipFile(io.BytesIO(c.open().read())) as z:
    for i in z.namelist():
     if i.endswith(('.dex','.so')):scan(q+'!'+i,z.read(i))
  elif k.endswith(('.so','.rc','.sh')) or '/bin/' in q:scan(q,c.open().read())
for p in sys.argv[1:]:walk(ExtFS(open('scratch/'+p+'.img','rb')).get('/'),p)
