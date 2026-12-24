"""Run from KB root. No device or firmware needed for this evidence check."""
import re,csv
from pathlib import Path
a=Path('analysis')
stock={}
for name in ('Device','PrimaryDevice','DevicesFactory','Stream','StreamIn','StreamOut'):
 p=a/f'13-I{name}.hal'
 assert p.read_bytes()==(a/f'14-I{name}.hal').read_bytes()
 src=p.read_text()
 parent=re.search(r'extends I(\w+)',src)
 base=len(stock[parent[1]]) if parent else 0
 stock[name]={m:i+base for i,m in enumerate(re.findall(r'^    (\w+)\(',src,re.M),1)}
maps={}
for line in (a/'ids.txt').read_text().splitlines():
 path,k,m,ops=line.split(' ',3)
 ids=[int(x,0) for x in re.findall(r'1, #(\w+)',ops) if int(x,0)]
 if len(ids)==1:maps.setdefault(path,{})[k,m]=ids[0]
ref=maps['vendor/lib64']
server={x.split()[3]:int(x.split()[0]) for x in (a/'server.txt').read_text().splitlines()}
assert len(server)==33 and all(ref['Device',m]==n for m,n in server.items())
assert maps['system/system/lib64']==ref
with open(a/'transactions.csv','w') as f:
 w=csv.writer(f)
 w.writerow(['interface','method','AOSP13_14','Fiio64','Fiio32_proxy','Fiio32_IDevice_server'])
 for k,methods in stock.items():
  own={m:n for (i,m),n in ref.items() if i==k}
  assert methods.keys()<=own.keys()
  print(k,len(methods),'standard,',len(own)-len(methods),'extra,',sum(own[m]!=n for m,n in methods.items()),'shifted')
  for m,n in own.items():
   w.writerow([k,m,methods.get(m),n,maps['vendor/lib'].get((k,m)),server.get(m) if k=='Device' else None])
