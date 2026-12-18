import gzip,struct,xml.etree.ElementTree as ET
from pathlib import Path
d=Path('A30-Native-04.img').read_bytes()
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
 if name==b'twres/portrait.xml':break
 i=(j+l+3)&~3
root=ET.fromstring(data[j:j+l])
pages={x.get('name'):x for x in root.iter('page')}
for key in ['osmenu','oschoose','osreview','osmissing']:
 for a in pages[key].iter('action'):
  assert a.get('function') in (None,'page','set')
  if a.get('function')=='page':assert a.text in pages
assert b'QEMU' not in data[j:j+l]
print('Preset actions and static links OK')
