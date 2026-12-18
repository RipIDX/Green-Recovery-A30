import gzip,struct,xml.etree.ElementTree as ET
from pathlib import Path
d=Path('Green-A30-05.img').read_bytes()
k,r,p=[struct.unpack_from('<I',d,i)[0] for i in (8,16,36)]
off=p*((k+p-1)//p+1)
data=gzip.decompress(d[off:off+r])
i=0
while True:
 assert data[i:i+6]==b'070701'
 n=int(data[i+94:i+102],16)
 l=int(data[i+54:i+62],16)
 name=data[i+110:i+109+n]
 j=(i+110+n+3)&~3
 if name==b"twres/portrait.xml":xml=data[j:j+l]
 if name==b"twres/layout.sh":break
 i=(j+l+3)&~3
root=ET.fromstring(xml)
pages={x.get('name'):x for x in root.iter('page')}
for key in ['osmenu','oschoose','osreview','osmissing']:
 for a in pages[key].iter('action'):
  assert a.get('function') in (None,'page','set','queueclear','overlay')
  if a.get('function')=='page':assert a.text in pages
assert b"QEMU" not in xml
print('Preset actions and static links OK')
assert data[j:j+l]==Path('layout.sh').read_bytes()
assert len(root.findall('.//page'))==len(pages)
from itertools import product
for name in ('main2','tools','osmenu',*(f'{os}{i}{k}' for os,i,k in product(['linux','windows'],range(3),range(3)))):
 page=pages[name]
 bounds=[]
 for btn in page.findall('button'):
  x,y,w,h=[int(btn.find('placement').get(k)) for k in 'xywh']
  assert x+w<=1080 and y+h<=1920
  for a,b,c,e in bounds:assert x>=c or y>=e or a>=x+w or b>=y+h
  bounds.append((x,y,x+w,y+h))
  assert btn.findall('actions/action')[-1].text in pages
assert b'Green Recovery' in xml and b'SM-A305FN' in xml
print('Navigation and layout script OK')
