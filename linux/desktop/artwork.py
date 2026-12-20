"""Generate the desktop wallpaper and the framebuffer session menu."""
import io, math
from PIL import Image, ImageDraw, ImageFont

def artwork(font, directory):
    w,h=540,1170
    im=Image.new("RGB",(w,h))
    dr=ImageDraw.Draw(im)
    for y in range(h):
        t=y/h
        col=tuple(round(a+(b-a)*t) for a,b in zip((47,16,75),(251,78,43)))
        dr.line((0,y,w,y),col)
    dr.polygon([(0,0),(331,0),(0,362)],'#39184e')
    dr.polygon([(540,0),(540,483),(302,213)],'#541855')
    dr.polygon([(0,520),(186,775),(0,837)],'#b52c52')
    dr.ellipse((320,637,485,802),'#ffb25d')
    for shade,points in [
        ('#f47640',[(0,813),(115,727),(248,790),(357,711),(405,736),(540,656)]),
        ('#cc3b4e',[(0,718),(62,775),(149,759),(301,844),(540,735)]),
        ('#a32150',[(0,883),(192,819),(277,856),(417,766),(540,854)]),
        ('#7b2057',[(0,784),(255,971),(540,810)]),
        ('#511747',[(0,983),(112,887),(389,1000),(540,944)]),
        ('#2f123e',[(0,944),(185,1052),(540,927)])]:
        dr.polygon(points+[(w,h),(0,h)],shade)
    im.save(directory/'horizon.png')
    # 2x supersampled typography and controls.
    base=im.resize((w*2,h*2))
    dr=ImageDraw.Draw(base)
    def box(x,y,r,b,rad,color):
        dr.rounded_rectangle((x*2,y*2,r*2,b*2),rad*2,fill=color)
    def label(x,y,size,t,c='#ffffff',anchor='lm'):
        f=ImageFont.truetype(io.BytesIO(font),size*2)
        dr.text((x*2,y*2),t,font=f,fill=c,anchor=anchor)
    label(42,94,19,'GREEN LINUX    /    A30','#ffb79c')
    label(42,163,43,'Choose a desktop')
    label(42,216,20,'Alpine Linux   •   ARM64','#f7d8ee')
    box(28,271,512,702,22,'#251d2b')
    for i,(name,desc,col) in enumerate([('Xfce','Light desktop with a dock','#509bdd'),('GNOME','Full desktop • uses more RAM','#886bd7'),('Openbox','Minimal window manager','#27a39b')]):
        y=279+138*i
        box(50,y+33,116,y+99,15,col)
        if i==0:
            box(60,y+49,106,y+79,4,'white')
            box(64,y+54,102,y+75,2,col)
            box(75,y+82,91,y+85,1,'white')
        elif i==1:
            for a in range(3):
                for b in range(3):
                    box(68+12*a,y+51+12*b,74+12*a,y+57+12*b,2,'white')
        else:
            box(63,y+47,94,y+77,3,'white')
            box(73,y+56,105,y+86,4,col)
            box(76,y+59,102,y+83,3,'white')
        label(138,y+49,26,name)
        label(138,y+85,18,desc,'#d7cfd9')
        if not i:
            box(209,y+35,285,y+63,12,'#713b2b')
            label(247,y+49,15,'Default','#ffd5bf','mm')
        if i<2: box(52,y+134,488,y+135,0,'#443a4a')
    box(29,746,511,822,16,'#e95420')
    label(270,784,23,'Start desktop',anchor='mm')
    box(29,849,511,918,16,'#302236')
    label(270,883,20,'Hardware diagnostics',anchor='mm')
    label(270,1044,18,'Volume keys to choose   •   Power to start','#f8e4f8','mm')
    label(270,1088,17,'Only one desktop runs at a time.','#cab5d3','mm')
    screen=base.resize((w,h),Image.Resampling.LANCZOS)
    output=bytearray()
    for r,g,b in screen.getdata():
        output+=((r>>3)<<11 | (g>>2)<<5 | b>>3).to_bytes(2,'little')
    (directory/'chooser.rgb').write_bytes(output)
