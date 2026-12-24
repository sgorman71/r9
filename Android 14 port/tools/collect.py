import stat
from dissect.extfs import ExtFS
from pathlib import Path
import sys,re
for part in sys.argv[1:]:
 fs=ExtFS(open('scratch/'+part+'.img','rb'))
 def walk(node,path):
  for name,child in node.listdir().items():
   if name in ('.','..') or '/' in name:continue
   p=path/name
   if child.filetype==stat.S_IFDIR:walk(child,p)
   elif child.filetype==stat.S_IFREG and re.search(r'Settings.apk|SystemUI.apk|fiio|audio|mixer_paths|manifest.*xml|mode.?selection|services.jar$|framework.jar$|libandroid_runtime|build.prop|init.*rc$',str(p),re.I):
    p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(child.open().read())
 walk(fs.get('/'),Path('scratch')/part)
