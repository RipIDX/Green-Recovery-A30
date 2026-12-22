"""Build the small upgrade around the existing dev03 ext4 image."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import sys

image = Path(sys.argv[1])
digest = sha256()
with image.open('rb') as f:
    for block in iter(lambda: f.read(2**20), b''):
        digest.update(block)
img = digest.hexdigest()
runner = Path("out/green-run4").read_bytes()
script = Path("live/update-binary").read_text().replace("@RUN@", sha256(runner).hexdigest()).replace("@IMAGE@", img)
launcher = Path("out/Start-Xfce-04.zip")
with ZipFile(launcher, 'w', ZIP_DEFLATED) as z:
    z.writestr("META-INF/com/google/android/update-binary", script)
    z.writestr("META-INF/com/google/android/updater-script", "# Green Linux launcher\n")
    z.writestr("green-run", runner)
files = {"green-run": runner, launcher.name: launcher.read_bytes()}
for name in ["start.py", "README.md"]:
    files[name] = (Path('live')/name).read_bytes()
for action, flag in [('Install','--install'), ('Start-USB','--usb'), ('Backup-Boot','--backup-boot'), ('Stop','--stop')]:
    cmd = Path('live/Start-USB.cmd').read_text().replace('--usb',flag)
    if action!='Start-USB':
        cmd=cmd.replace('if errorlevel 1 pause','pause')
    files[action+'.cmd'] = cmd.replace('\n','\r\n').encode()
checks = f"{img}  GreenLinux-A30.img\n"
for name, data in files.items():
    checks += f"{sha256(data).hexdigest()}  {name}\n"
files['SHA256SUMS.txt'] = checks.encode()
with ZipFile("out/Green-A30-dev04.zip", "w", ZIP_DEFLATED) as z:
    for name, data in files.items():
        z.writestr(name, data)
