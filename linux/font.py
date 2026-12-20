"""Generate printable ASCII glyphs from the reference ramdisk's monospace font."""
from PIL import Image,ImageDraw,ImageFont
import io
def generate(data,path):
    font=ImageFont.truetype(io.BytesIO(data),19)
    with path.open('w') as dest:
        print('static const unsigned short glyph[95][24]={',file=dest)
        for i in range(32,127):
            im=Image.new('L',(12,24))
            ImageDraw.Draw(im).text((0,0),chr(i),fill=255,font=font)
            rows=[sum(1<<x for x in range(12) if im.getpixel((x,y))>85) for y in range(24)]
            print('{'+','.join(map(str,rows))+'},',file=dest)
        print('};',file=dest)
