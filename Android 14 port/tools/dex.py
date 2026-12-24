from loguru import logger
logger.remove()
from androguard.core.dex import DEX,HiddenApiClassDataItem
HiddenApiClassDataItem.DomapiApiFlag=int # retain unrecognized policy flags as raw integers
import zipfile,sys
for path in sys.argv[1:]:
 z=zipfile.ZipFile(path)
 for f in z.namelist():
  if not f.endswith('.dex'):continue
  data=z.read(f)
  if not any(x in data for x in (b'CodecParam',b'MasterVolumeDac',b'OutputState')):continue
  d=DEX(data)
  ids={i for i,m in enumerate(d.get_methods()) if m.get_name() in ('setCodecParam','getCodecParam','setMasterVolumeDac','setOutputState','getOutputState')}
  for cl in d.get_classes():
   for m in cl.get_methods():
    if not m.get_code():continue
    for ins in m.get_instructions():
     if ins.get_name().startswith('invoke-') and ins.get_ref_kind() in ids:print(path,f,cl.get_name(),m.get_name(),ins.get_output(),sep='\t',flush=True)
