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
 out=header('oschoose','%green_os% ARM64')+lines('Select an ISO file')
 out+='<fileselector><placement x="36" y="450" w="1008" h="1000"/><text>%green_dir%</text><filter extn=".iso;.ISO" folders="1" files="1"/><path name="green_dir" default="/sdcard"/><data name="green_iso"/><selection name="green_name"/></fileselector>'
 out+='<action><condition var1="green_iso" op="modified"/><actions><action function="set">tw_filecheck=%green_iso%</action><action function="set">tw_existpage=osreview</action><action function="set">tw_notexistpage=osmissing</action><action function="page">filecheck</action></actions></action>'
 out+=go(1510,'Back','osmenu')+finish_page('osmenu')
 out+=header('osreview','%green_os% ARM64')+lines('File found:','%green_name%','Compatibility: unknown','Target: internal storage','Plan after port validation:','1. Back up and confirm replacement','2. Remove the previous OS','3. Write and verify the native port','Locked: device port required.','No changes made.')
 out+=go(1320,'Choose another ISO','oschoose',green_iso='')+go(1530,'Overview','main')+finish_page('osmenu')
 return out+header('osmissing','File unavailable')+lines('Check storage and try again.')+go(720,'Back','osmenu')+finish_page('osmenu')

from panel import panel, text, box
def skin(b):
 # Keep variable names and filesystem paths used by the recovery engine.
 return re.sub(rb'(?<![/_])\b(?:Team Win Recovery Project|TWRP)\b',b'Recovery',b).replace(b'Recovery Recovery',b'Recovery')
def change(n,b):
 if n=='twres/portrait.xml':
  b=re.sub(rb'<page name="main2">.*?</page>',lambda m:(panel()+presets()).encode(),b,flags=re.S)
  b=re.sub(rb'<page name="installapp">.*?</page>',b'<page name="installapp"><action><actions><action function="set">tw_app_install_status=0</action><action function="page">%tw_back%</action></actions></action></page>',b,flags=re.S)
  b=re.sub(rb'<listitem name="\{@(?:reboot_install_app_hdr|uninstall_twrp_system_app|reboot_install_app_prompt_install|change_twrp_folder_btn)=.*?</listitem>',b'',b,flags=re.S)
  b=skin(b).replace(b'tw_action_param=Recovery<',b'tw_action_param=TWRP<')
 if n=='twres/languages/en.xml':
  b=skin(b)
 if n=='twres/splash.xml':
  splash='<page name="splash"><background color="#222222"/>'+text(310,817,'Green Recovery','#ECECEC','l')+box(310,920,430,7,'#69C848')+text(310,978,'Galaxy A30  /  SM-A305FN','#60BBD2')+'</page>'
  b=re.sub(rb'<page name="splash">.*?</page>',splash.encode(),b,flags=re.S).replace(b'<title>TWRP</title>',b'<title>Green Recovery</title>')
 if n=='twres/ui.xml':
  b=b.replace(b'<fill color="%accent_color%">\n\t\t\t\t<placement x="0" y="0" w="%screen_width%" h="%header_height%"',b'<fill color="#303030">\n\t\t\t\t<placement x="0" y="0" w="%screen_width%" h="%header_height%"').replace(b'<text>%tw_version%</text>',b'<text>Green 0.5</text>')
 if n.endswith('.xml') and n.startswith('twres/'):
  b=b.replace(b'#0090CA',b'#428FA5').replace(b'#1A1A1A',b'#222222').replace(b'#76FF03',b'#69C848')
  if n in ('twres/portrait.xml','twres/ui.xml','twres/splash.xml','twres/languages/en.xml'):ET.fromstring(b)
 if n in ('twres/images/logo.png','twres/images/splashlogo.png','twres/images/splashteamwin.png'):
  im=Image.new('RGBA',Image.open(io.BytesIO(b)).size)
  draw=ImageDraw.Draw(im)
  draw.rounded_rectangle((36,100,148,212),18,outline='#69C848',width=6)
  draw.line([(64,130),(91,156),(64,182)],fill='#EEEEEE',width=7)
  draw.line([(92,182),(123,182)],fill='#60BBD2',width=7)
  f=io.BytesIO();im.save(f,'PNG');b=f.getvalue()
 if n.startswith('twres/images/main_button') and n.endswith('.png'):
  im=Image.new('RGBA',Image.open(io.BytesIO(b)).size)
  w,h=im.size
  ImageDraw.Draw(im).rounded_rectangle((10,10,w-11,h-11),12,fill='#285B6A',outline='#498CA1',width=3)
  f=io.BytesIO();im.save(f,'PNG');b=f.getvalue()
 return b
# Add a regular file before the archive trailer.
name='twres/layout.sh'
raw=name.encode()+bytes(1)
head=b'070701'+b''.join(('%08x'%v).encode() for v in [0x77ee01,0o100644,0,0,1,0,0,0,0,0,0,len(raw),0])+raw
E.insert(-1,(name,head+bytes(-len(head)%4),P('layout.sh').read_bytes()))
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
P('Green-A30-05.img').write_bytes(out)
print(len(out),hashlib.sha256(out).hexdigest())
