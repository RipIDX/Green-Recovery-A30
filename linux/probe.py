"""Read a minimal report over USB from existing recovery. No push or flashing."""
from pathlib import Path
import shutil
import subprocess
import sys

def main():
    adb=shutil.which("adb")
    if not adb:
        sys.exit("Install Android platform-tools and add adb to PATH.")
    script=Path(__file__).with_name("report.sh").read_text(encoding="utf-8")
    try:
        p=subprocess.run([adb,"shell","sh"],input=script.encode(),
                         capture_output=True,timeout=25)
    except subprocess.TimeoutExpired:
        sys.exit("No response from recovery. Check USB and adb devices.")
    data=p.stdout.decode("utf-8","replace").replace("\r","")
    if p.returncode or not data.startswith("SYSTEM\n") or not data.endswith("END\n"):
        sys.exit("Incomplete report. Connect a single device in recovery and check adb devices.\n"+
                 p.stderr.decode("utf-8","replace"))
    path=Path("a30-report.txt")
    with path.open("x",encoding="utf-8") as file:
        file.write(data)
    print(data)
    print("Saved locally:",path.resolve())
if __name__=="__main__":
    main()
