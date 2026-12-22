"""Check ARM binaries and runtime dependency closure in the staged root."""
from pathlib import Path
import os,subprocess,re,sys
root=Path(sys.argv[1]).resolve()
db=(root/'lib/apk/db/installed').read_text()
versions=re.findall('^P:(.*)\nV:(.*)$',db,re.M)
for line in db.splitlines():
    if line.startswith('F:'):folder=root/line[2:]
    if line.startswith('R:') and not os.path.lexists(folder/line[2:]):
        raise ValueError(f'Missing {folder}/{line[2:]}')
libs=[root/p for p in ('lib','usr/lib','usr/lib/mutter-15','usr/lib/gnome-shell')]
queue=[root/'usr/bin'/name for name in 'xfce4-session xfdesktop xfsettingsd xfce4-panel xfwm4 gnome-shell Xvfb matchbox-keyboard openbox tint2 xkbcomp xfce4-terminal thunar dbus-daemon'.split()]
queue.extend([root/'usr/libexec/gnome-session-binary',root/'opt/green/bridge',root/'usr/lib/xorg/modules/dri/swrast_dri.so'])
# GNOME Shell loads Gdm through GObject introspection, not DT_NEEDED.
if not (root/'usr/lib/girepository-1.0/Gdm-1.0.typelib').is_file():
    raise ValueError('GNOME Shell requires the Gdm typelib')
queue.append(root/'usr/lib/libgdm.so.1')
seen=set()
while queue:
    p=queue.pop().resolve()
    if p in seen:continue
    seen.add(p)
    assert p.is_relative_to(root),p
    with p.open('rb') as binary:assert binary.read(20)[18:]==b'\xb7\0',p
    for name in re.findall(r'\(NEEDED\).*?\[(.*?)\]',subprocess.check_output(['readelf','-d',str(p)],text=True)):
        if name in ('libc.so','libc.musl-aarch64.so.1'):name='ld-musl-aarch64.so.1'
        lib=next((d/name for d in libs if (d/name).exists()),None)
        if not lib:raise ValueError((p,name))
        queue.append(lib)
print(len(versions),'packages,',len(seen),'AArch64 ELF files in dependency check')
Path('desktop/versions.txt').write_text(''.join(f'{name}={v}\n' for name,v in sorted(versions)))
