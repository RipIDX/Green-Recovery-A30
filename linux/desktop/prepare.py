"""Populate a *staging* Alpine tree. Does not operate on a running system."""
from pathlib import Path
import os, shutil,sys,subprocess
os.umask(0o022)
from xml.etree import ElementTree as ET
root=Path(sys.argv[1]).resolve()
if root==Path('/') or not (root/'etc/apk/arch').read_text().strip()=='aarch64':
    sys.exit('Expected a separate ARM64 Alpine staging directory')
def run(*a):subprocess.run(a,check=True)
root.chmod(0o755)
(root/'etc').chmod(0o755)
def append(file, rows):
    p=root/file
    text=p.read_text()
    for row in rows:
        if not any(x.split(':')[0]==row.split(':')[0] for x in text.splitlines()):
            text+=row+'\n'
    p.write_text(text)
append('etc/passwd',['messagebus:x:81:81:D-Bus:/:/sbin/nologin','green:x:1000:1000:Green Linux:/home/green:/bin/sh'])
append('etc/group',['messagebus:x:81:','green:x:1000:'])
for p in (root/'etc/busybox-paths.d/busybox').read_text().splitlines():
    dest=root/p.lstrip('/')
    if not os.path.lexists(dest):
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.symlink_to('/bin/busybox')
mid=root/'etc/machine-id'
if not os.path.lexists(mid):mid.symlink_to('/run/machine-id')
base=root/'opt/green'
base.mkdir(parents=True,exist_ok=True)
for path in ['system.sh','session.sh']:
    shutil.copy('desktop/'+path,base/path)
    (base/path).chmod(0o755)
run(os.environ.get('ZIG','zig'),'cc','-target','aarch64-linux-musl','-Wall','-Werror','-Os','-s','desktop/bridge.c',root/'usr/lib/libX11.so.6',root/'usr/lib/libXtst.so.6','-Wl,--allow-shlib-undefined','-o',base/'bridge')
(base/'bridge').chmod(0o755)
shutil.copy('out/horizon.png',base/'horizon.png')
(base/'horizon.png').chmod(0o644)
schemas=root/'usr/share/glib-2.0/schemas'
wall='file:///opt/green/horizon.png'
(schemas/'95_green.gschema.override').write_text(f"""[org.gnome.desktop.interface]
enable-animations=false
color-scheme='prefer-dark'
[org.gnome.desktop.background]
picture-uri='{wall}'
picture-uri-dark='{wall}'
[org.gnome.shell]
favorite-apps=['org.gnome.Nautilus.desktop','xfce4-terminal.desktop','org.gnome.Settings.desktop']
""")
run('glib-compile-schemas',schemas)
run('update-mime-database',root/'usr/share/mime')
# Use the standard XFCE panel schema, keeping a single top panel and a vertical dock.
xf=base/'xfce4'
conf=xf/'xfconf/xfce-perchannel-xml'
conf.mkdir(parents=True,exist_ok=True)
src=root/'etc/xdg/xfce4'
xs=(src/'xfconf/xfce-perchannel-xml/xsettings.xml').read_text()
(conf/'xsettings.xml').write_text(xs.replace('Greybird','Adwaita-dark').replace('Faenza','Adwaita'))
(conf/'xfwm4.xml').write_text('<channel name="xfwm4" version="1.0"><property name="general" type="empty"><property name="use_compositing" type="bool" value="false"/></property></channel>')
panel=ET.parse(src/'panel/default.xml')
for i,ids in [(1,[1,2,3,12,14]),(2,[18,17,19,20,15])]:
    node=panel.find(f".//property[@name='panel-{i}']")
    def setting(key,val,kind='uint'):
        item=node.find(f"property[@name='{key}']")
        if item is None:item=ET.SubElement(node,'property',name=key,type=kind)
        item.set('value',str(val))
    setting('size',44 if i==1 else 52)
    setting('icon-size',28 if i==1 else 36)
    if i==2:
        setting('position','p=5;x=0;y=590')
        setting('mode',1)
        setting('autohide-behavior',0)
    plugins=node.find("property[@name='plugin-ids']")
    for child in list(plugins):plugins.remove(child)
    for n in ids:ET.SubElement(plugins,'value',type='int',value=str(n))
for idx,app in [(17,'xfce4-terminal'),(18,'thunar'),(19,'xfce-settings-manager')]:
    panel.find(f".//property[@name='plugin-{idx}']/property/value").set('value',app+'.desktop')
ET.SubElement(panel.find(".//property[@name='plugin-14']"),'property',name='appearance',type='uint',value='0')
ET.SubElement(panel.find(".//property[@name='plugin-14']"),'property',name='items',type='array').append(ET.Element('value',type='string',value='+logout'))
panel.find(".//property[@name='plugin-20']/property/value").set('value','green-keyboard.desktop')
keyboard=root/'usr/share/applications/green-keyboard.desktop'
keyboard.write_text("[Desktop Entry]\nType=Application\nName=Keyboard\nExec=matchbox-keyboard\nIcon=input-keyboard\nCategories=Utility;\n")
keyboard.chmod(0o644)
panel.write(conf/'xfce4-panel.xml')
(cfg:=xf/'panel').mkdir(exist_ok=True)
shutil.copy(conf/'xfce4-panel.xml',cfg/'default.xml')
back=ET.Element('channel',name='xfce4-desktop',version='1.0')
def empty(parent,name):return ET.SubElement(parent,'property',name=name,type='empty')
s=empty(empty(back,'backdrop'),'screen0')
for monitor in ['monitor0','monitorscreen']:
    ws=empty(empty(s,monitor),'workspace0')
    ET.SubElement(ws,'property',name='last-image',type='string',value='/opt/green/horizon.png')
    ET.SubElement(ws,'property',name='image-style',type='int',value='5')
ET.ElementTree(back).write(conf/'xfce4-desktop.xml')
for dirpath,dirs,files in os.walk(base):
    Path(dirpath).chmod(0o755)
    for n in files:
        p=Path(dirpath)/n
        p.chmod(0o755 if os.access(p,os.X_OK) else 0o644)
for name in 'xfce4-session xfce4-panel xfwm4 xfdesktop gnome-session gnome-shell openbox tint2 Xvfb xauth xkbcomp xdpyinfo dbus-run-session xfce4-terminal matchbox-keyboard'.split():
    if not os.access(root/'usr/bin'/name,os.X_OK):sys.exit('missing '+name)
for folder in [schemas,root/'usr/share/mime']:
    for p in folder.rglob('*'):
        if not p.is_symlink():p.chmod(0o755 if p.is_dir() else 0o644)
xkb=root/'var/lib/xkb'
if not os.path.lexists(xkb):xkb.symlink_to('/run/xkb')
