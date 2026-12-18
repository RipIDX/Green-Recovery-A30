import gzip,struct,hashlib,pathlib
P=pathlib.Path
d=P('twrp-3.7.0_9-0-a30.img').read_bytes()
assert hashlib.sha256(d).hexdigest()=='e6200d184ba677553a74fe70e204e86aa11902716e890d267c40f309f82203be'
a=33501184
r=16175132
end=(a+r+2047)//2048*2048
print(end,struct.unpack_from('<IQI',d,1632),d[end:end+16],d[576:596].hex())
def entries(b):
 i=0
 while True:
  h=b[i:i+110];assert h[:6]==b'070701'
  n=int(h[94:102],16);l=int(h[54:62],16)
  name=b[i+110:i+109+n].decode()
  j=(i+110+n+3)&~3
  yield name,b[i:j],b[j:j+l]
  i=(j+l+3)&~3
  if name=='TRAILER!!!':break
E=list(entries(gzip.decompress(d[a:a+r])))
import re,io,xml.etree.ElementTree as ET
from PIL import Image,ImageDraw
labels=['Install ZIP','Install IMG','Backup','Restore','File Manager','Mount','Advanced','Settings','Wipe','Reboot']
pages='install install backup restore filemanagerlist mount advanced settings wipe reboot'.split()
def header(name,title):
 return f'<page name="{name}"><template name="page"/><text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>{title}</text></text>'
def lines(*items):
 return ''.join(f'<text style="text_m"><placement x="42" y="{350+i*88}"/><text>{s}</text></text>' for i,s in enumerate(items))
def go(y,label,page,**settings):
 actions=''.join(f'<action function="set">{key}={val}</action>' for key,val in settings.items())
 return f'<button style="main_button_half_height_full_width"><placement x="36" y="{y}"/><text>{label}</text><actions>{actions}<action function="page">{page}</action></actions></button>'
def finish_page(page):
 return f'<action><touch key="back"/><action function="page">{page}</action></action></page>'
def presets():
 out=header('osmenu','Install OS')+lines('One native OS  |  SM-A305FN','Target: internal storage','ISO preview only. No writes.')
 for i,os in enumerate(['Linux','Windows']):
  out+=go(710+i*213,os+' ARM64','oschoose',green_os=os,green_iso='',green_dir='/sdcard')
 out+=go(1140,'Android recovery ZIP','install',tw_selectimage='0')+go(1430,'Overview','main')+finish_page('main')
 out+=header('oschoose','%green_os% ARM64')+lines('Select an ISO file')
 out+='<fileselector><placement x="36" y="450" w="1008" h="1000"/><text>%green_dir%</text><filter extn=".iso;.ISO" folders="1" files="1"/><path name="green_dir" default="/sdcard"/><data name="green_iso"/><selection name="green_name"/></fileselector>'
 out+='<action><condition var1="green_iso" op="modified"/><actions><action function="set">tw_filecheck=%green_iso%</action><action function="set">tw_existpage=osreview</action><action function="set">tw_notexistpage=osmissing</action><action function="page">filecheck</action></actions></action>'
 out+=go(1510,'Back','osmenu')+finish_page('osmenu')
 out+=header('osreview','%green_os% ARM64')+lines('File found:','%green_name%','Compatibility: unknown','Target: internal storage','Plan after port validation:','1. Back up and confirm replacement','2. Remove the previous OS','3. Write and verify the native port','Locked: device port required.','No changes made.')
 out+=go(1320,'Choose another ISO','oschoose',green_iso='')+go(1530,'Overview','main')+finish_page('osmenu')
 return out+header('osmissing','File unavailable')+lines('Check storage and try again.')+go(720,'Back','osmenu')+finish_page('osmenu')

def menu():
 out='<page name="main2"><template name="page"/><text style="text_l"><placement x="%col1_x_header%" y="%row3_header_y%"/><text>A30 Recovery</text></text><text style="text_m"><placement x="%col1_x_header%" y="%row4_header_y%"/><text>SM-A305FN  |  TWRP %tw_version%</text></text>'
 for y,label in [(350,'Overview')]:
  out+=f'<text style="text_m"><placement x="54" y="{y}"/><text>{label}</text></text>'
 for i,(label,page) in enumerate(zip(labels,pages)):
  act=f'<action function="page">{page}</action>'
  if i<2:act=f'<actions><action function="queueclear"/><action function="set">tw_selectimage={i}</action>'+act+'</actions>'
  out+=f'<button style="main_button_half_height"><placement x="{36+504*(i%2)}" y="{710+206*(i//2)}"/><text>{label}</text>{act}</button>'
 return out+go(455,'Install OS','osmenu')+'</page>'+presets()
def change(n,b):
 if n=='twres/portrait.xml':
  b=re.sub(rb'<page name="main2">.*?</page>',menu().encode(),b,flags=re.S)
 if n in ('twres/ui.xml','twres/portrait.xml','twres/splash.xml'):
  b=b.replace(b'#0090CA',b'#12683F').replace(b'#1A1A1A',b'#030805').replace(b'#76FF03',b'#51BC82')
  ET.fromstring(b)
 if n.startswith('twres/images/main_button') and n.endswith('.png'):
  im=Image.new('RGBA',Image.open(io.BytesIO(b)).size)
  w,h=im.size
  ImageDraw.Draw(im).rounded_rectangle((10,10,w-11,h-11),12,fill='#10452E',outline='#277B51',width=3)
  f=io.BytesIO();im.save(f,'PNG');b=f.getvalue()
 return b
buf=bytearray()
for n,h,b in E:
 b=change(n,b)
 buf+=h[:54]+('%08x'%len(b)).encode()+h[62:]+b
 buf+=bytes(-len(buf)%4)
buf+=bytes(-len(buf)%512)
rd=gzip.compress(buf,9,mtime=0)
def digest(ram):
 s=hashlib.sha1()
 for part in [d[2048:2048+33497096],ram,b'',b'',d[end:end+297972]]:
  s.update(part+struct.pack('<I',len(part)))
 return s.digest()
assert digest(d[a:a+r])==d[576:596]
out=bytearray(d[:a])+rd
out+=bytes(-len(out)%2048)
struct.pack_into('<Q',out,1636,len(out))
struct.pack_into('<I',out,16,len(rd))
out[576:596]=digest(rd)
out+=d[end:]
assert len(out)<=len(d)
assert out[struct.unpack_from('<Q',out,1636)[0]:]==d[end:]
decoded=list(entries(gzip.decompress(out[a:a+len(rd)])))
assert len(decoded)==len(E)
for (n,h,b),(m,_,v) in zip(E,decoded):
 assert n==m and change(n,b)==v
 if n=='twres/portrait.xml':
  assert all(x in re.findall(rb'<page name="([^"]+)"',v) for x in map(str.encode,pages))
P('A30-Native-04.img').write_bytes(out)
print(len(out),hashlib.sha256(out).hexdigest())
