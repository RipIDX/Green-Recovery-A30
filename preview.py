"""Approximate XML render with illustrative live values."""
from verify import pages, data, Path
from PIL import Image,ImageDraw,ImageFont
import io
start=data.index(b'twres/fonts/RobotoCondensed-Regular.ttf\0')
font=data[(start+len(b'twres/fonts/RobotoCondensed-Regular.ttf\0')+3)&~3:]
samples={'%tw_battery%':'82%', '%tw_time%':'14:32','%tw_storage_display_name%':'Internal Storage','%tw_cpu_temp%':'34','%tw_storage_free_size%':'18432'}
for key in ('main2','linux00','windows11','tools','osmenu','dropdownDisks'):
 im=Image.new('RGB',(1080,1920),'#222222')
 dr=ImageDraw.Draw(im)
 for node in (list(pages['main2']) if key=='dropdownDisks' else [])+list(pages[key]):
  if node.tag not in ('fill','text','button'):continue
  pt=node.find('placement')
  x,y,w,h=[int(pt.get(k,0)) for k in 'xywh']
  if node.tag!='text':
   col=node.get('color') if node.tag=='fill' else node.find('fill').get('color')
   dr.rectangle((x,y,x+w-1,y+h-1),col)
   if node.tag=='fill':continue
  f=node.find('font')
  ft=ImageFont.truetype(io.BytesIO(font),dict(font_s=36,font_m=42,font_l=54)[f.get('resource')])
  label=node.findtext('text')
  for var,value in samples.items():label=label.replace(var,value)
  dr.text((x+w//2,y+h//2),label,fill=f.get('color') or node.get('color'),font=ft,anchor='mm' if w else 'lt')
 im.resize((540,960),Image.Resampling.LANCZOS).save(key+'.png')
