"""Start the A30 live desktop from a trusted PC and an idle, rooted recovery."""
import argparse
import hashlib
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess as sp
import sys
import time
import threading
import zlib

HERE = Path(__file__).resolve().parent
IMG = "GreenLinux-A30.img"
DATA = "/data/green-linux-dev03"
RUN = "/tmp/green-a30-run"
ADB = []
TOOLS_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
WIN_FILES = ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll")


def find_adb(windows, env):
    exe = "adb.exe" if windows else "adb"
    folders = [HERE / "platform-tools", HERE]
    for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if env.get(key):
            folders.append(Path(env[key]) / "platform-tools")
    if windows and env.get("LOCALAPPDATA"):
        folders.append(Path(env["LOCALAPPDATA"]) / "Android" / "Sdk" / "platform-tools")
    found = shutil.which(exe)
    if found:
        folders.append(Path(found).parent)
    for folder in folders:
        if windows and not all((folder / f).is_file() for f in WIN_FILES):
            continue
        if (folder / exe).is_file() and os.access(folder / exe, os.X_OK):
            return str((folder / exe).resolve())
    return None


def install_tools():
    import tempfile
    import urllib.request
    import zipfile
    dest = HERE / "platform-tools"
    require(not dest.exists(), f"Check the incomplete folder {dest}. Extract the full Google ZIP there.")
    print("Downloading Android Platform Tools from Google...")
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        archive = Path(tmp) / "tools.zip"
        with urllib.request.urlopen(TOOLS_URL, timeout=60) as response, archive.open("wb") as file:
            require(response.geturl().startswith("https://"), "Expected HTTPS from Google.")
            shutil.copyfileobj(response, file)
        try:
            with zipfile.ZipFile(archive) as z:
                for name in WIN_FILES + ("NOTICE.txt", "source.properties"):
                    require("platform-tools/" + name in z.namelist(), "Incomplete Platform Tools ZIP.")
                z.extractall(tmp)
        except zipfile.BadZipFile:
            sys.exit("Invalid download. Extract the official Platform Tools ZIP manually.")
        (Path(tmp) / "platform-tools").rename(dest)


def setup_adb():
    windows = sys.platform == "win32"
    path = find_adb(windows, os.environ)
    if not path and windows:
        print("adb.exe or its DLLs are missing. Official Windows download:", TOOLS_URL)
        if sys.stdin.isatty() and not (HERE / "platform-tools").exists():
            choice = input("Download Google Platform Tools into this folder? [y/N] ")
            if choice.strip().lower() in ("y", "yes", "д", "да"):
                install_tools()
                path = find_adb(True, os.environ)
    require(path, f"ADB missing. Extract the complete Platform Tools folder into {HERE} or add it to PATH.")
    print("Using ADB:", path)
    ADB[:] = [path]


def shell(cmd):
    return sp.check_output(ADB + ["shell", "-T", cmd], timeout=240, text=True).strip()


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def identify():
    serial = sp.check_output(ADB + ["get-serialno"], text=True).strip()
    require(serial and serial != "unknown", "Connect one authorized A30 in recovery.")
    ADB.extend(["-s", serial])
    features = sp.check_output(ADB + ["features"], text=True).replace(",", " ").split()
    require("shell_v2" in features, "Recovery must support adb shell v2.")
    require(shell("id -u") == "0", "Root adb is required in recovery.")
    require(shell("getprop init.svc.zygote") != "running", "Leave Android and boot recovery.")
    require(shell("getprop ro.bootmode") == "recovery" or
            shell("test -x /sbin/recovery && echo yes || echo no") == "yes",
            "Boot a compatible recovery first.")
    loader = shell("getprop ro.bootloader")
    require(re.fullmatch(r"A305FN[A-Za-z0-9._-]+", loader),
            "Bootloader does not confirm SM-A305FN. Stopping.")
    print("SM-A305FN", loader)


def verify_local(name):
    lines = (HERE / "SHA256SUMS.txt").read_text().splitlines()
    expected, = [line.split()[0] for line in lines if line.split()[-1] == name]
    h = hashlib.sha256()
    with (HERE / name).open("rb") as f:
        for buf in iter(lambda: f.read(2**20), b""):
            h.update(buf)
    require(expected == h.hexdigest(), "Local checksum mismatch for " + name)
    return expected


def check():
    """Inspect recovery without mounting, copying or changing device files."""
    print("Inspecting recovery without writing to the phone.")
    print(shell("""uname -m
uname -r
df -k /data
for tool in sha256sum stat; do command -v "$tool" || echo "Missing $tool"; done
for path in /dev/graphics/fb0 /dev/fb0 /dev/input/event* /dev/block/loop* /dev/loop*; do
    if test -e "$path"; then echo "$path"; fi
done
if test -r /sys/class/graphics/fb0/virtual_size; then
    cat /sys/class/graphics/fb0/virtual_size
fi
echo "Probe complete" """))
    check_mount()
    verify_local(IMG)
    verify_local("green-run")
    print("Local hashes match. Root adb, model and writable data mount confirmed.")
    print("This does not test loop mounting, launching programs, display or touch.")


def check_mount():
    require(any(len(row) >= 4 and row[1] == "/data" and row[2] in ("ext4", "f2fs")
                and "rw" in row[3].split(",")
                for row in map(str.split, shell("cat /proc/mounts").splitlines())),
            "Mount and decrypt /data in recovery. Do not format it.")


def upload():
    check_mount()
    image_hash = verify_local(IMG)
    run_hash = verify_local("green-run")
    shell(f"umask 077; test ! -L {DATA} && (test -d {DATA} || mkdir {DATA}) && "
          f'test "$(stat -c %u:%a {DATA})" = 0:700')
    dest = f"{DATA}/{IMG}"
    present = shell(f"if test -e {dest} || test -L {dest}; then echo yes; else echo no; fi")
    if present == "no":
        free = shell("df -k /data").splitlines()[-1].split()
        require(len(free) >= 5 and int(free[-3]) >= 1600 * 1024, "Need 1600 MiB free in /data.")
        shell(f"test ! -e {dest}.part && test ! -L {dest}.part")
        sp.check_call(ADB + ["push", str(HERE / IMG), dest + ".part"])
        require(shell(f"sha256sum {dest}.part").split()[0] == image_hash,
                "Transfer incomplete. Inspect the .part file in " + DATA)
        shell(f"chmod 600 {dest}.part && mv {dest}.part {dest}")
    else:
        shell(f"test -f {dest} && test ! -L {dest}")
        require(shell(f"sha256sum {dest}").split()[0] == image_hash,
                "Existing image differs. Left unchanged.")
    shell("rm -f /tmp/green-a30.stop")
    shell(f"test ! -L {RUN} && test ! -d {RUN}")
    sp.check_call(ADB + ["push", str(HERE / "green-run"), RUN])
    require(shell("sha256sum " + RUN).split()[0] == run_hash, "Runner checksum mismatch.")
    shell("chmod 700 " + RUN)


def install():
    name = "Start-Xfce-04.zip"
    checksum = verify_local(name)
    upload()
    # Publish only a fully verified launcher in internal storage.
    dest = "/data/media/0/" + name
    shell("test -d /data/media/0 && test ! -L /data/media/0")
    present = shell(f"if test -e {dest} || test -L {dest}; then echo yes; else echo no; fi")
    if present == "no":
        shell(f"test ! -e {dest}.part && test ! -L {dest}.part")
        sp.check_call(ADB + ["push", str(HERE / name), dest + ".part"])
        require(shell(f"sha256sum {dest}.part").split()[0] == checksum,
                "Launcher transfer failed.")
        shell(f"mv {dest}.part {dest}")
    shell(f"test -f {dest} && test ! -L {dest}")
    require(shell(f"sha256sum {dest}").split()[0] == checksum,
            "Existing Recovery launcher differs. Left unchanged.")
    print("Image and launcher verified. In Green Recovery choose Install ZIP > Internal Storage >", name)
    print("This leaves LineageOS boot intact. Log out of Xfce to return to Recovery.")


def backup_boot():
    """Only read the single A30 BOOT device. Never overwrite an earlier copy."""
    target = HERE / "Lineage-boot.img"
    require(not target.exists(), f"Already exists: {target}")
    path = shell("""for p in /dev/block/by-name/BOOT /dev/block/by-name/boot /dev/block/platform/*/by-name/BOOT /dev/block/platform/*/by-name/boot; do
    if test -b "$p"; then readlink -f "$p"; break; fi
done""")
    require(re.fullmatch(r"/dev/block/(mmcblk[0-9]+p[0-9]+|sd[a-z][0-9]+)", path),
            "No unambiguous A30 BOOT partition found.")
    size = int(shell(f"blockdev --getsize64 {path}"))
    require(4096 < size <= 128*1024*1024, "Unexpected BOOT size.")
    data = sp.check_output(ADB + ["shell", "-T", f"cat {path}"], timeout=180)
    require(len(data) == size and data.startswith(b"ANDROID!"), "Invalid Android boot image.")
    digest = hashlib.sha256(data).hexdigest()
    require(shell(f"sha256sum {path}").split()[0] == digest, "BOOT data did not match.")
    with target.open("xb") as file:
        file.write(data)
    print("Verified backup on PC:", target, digest)


FRAME = 540*1170*3


def decode_frame(line):
    if line == b"GA4=\n":
        return b""
    if not line.startswith(b"GA4:") or not line.endswith(b"\n"):
        raise ValueError("Invalid frame")
    compressed = line[4:-1].replace(b"\x1b*", b"\n").replace(b"\x1b;", b"\x1b")
    stream = zlib.decompressobj()
    rgb = stream.decompress(compressed, FRAME+1)
    if len(rgb) != FRAME or not stream.eof or stream.unused_data:
        raise ValueError("Incomplete frame")
    return rgb


def viewer(proc, tk):
    root = tk.Tk()
    root.title("Green Linux · SM-A305FN")
    scale = 2 if root.winfo_screenheight() < 1250 else 1
    canvas = tk.Canvas(root, width=540//scale, height=1170//scale, highlightthickness=0)
    canvas.pack()
    item = canvas.create_image(0, 0, anchor="nw")
    pending = queue.Queue(maxsize=2)
    lock = threading.Lock()

    def send(msg):
        with lock:
            proc.stdin.write((msg + "\n").encode("ascii"))
            proc.stdin.flush()

    def read_frames():
        request = "refresh"
        bad = 0
        try:
            while True:
                send(request)
                line = proc.stdout.readline(2*FRAME+10000)
                if not line:
                    break
                try:
                    frame = decode_frame(line)
                except (ValueError, zlib.error):
                    bad += 1
                    if bad >= 8:
                        print("Frame stream damaged. Stop and reconnect USB.", file=sys.stderr)
                        break
                    request = "refresh"
                    continue
                request = "frame"
                bad = 0
                if frame:
                    pending.put(frame)
                time.sleep(0.026 if frame else 0.06)
        except (BrokenPipeError, OSError):
            pass
        finally:
            pending.put(None)

    def update():
        if not pending.empty():
            frame = pending.get()
            if frame is None:
                root.destroy()
                return
            img = tk.PhotoImage(data=b"P6\n540 1170\n255\n"+frame, format="PPM")
            new = img if scale == 1 else img.subsample(scale, scale)
            canvas.itemconfig(item, image=new)
            canvas.img = new
        root.after(12, update)

    def pointer(event):
        send(f"move {event.x*scale} {event.y*scale}")

    def click(event, down):
        pointer(event)
        send(f"button {event.num} {down}")

    def scroll(button):
        send(f"button {button} 1\nbutton {button} 0")

    canvas.bind("<Motion>", pointer)
    for n in (1, 2, 3):
        canvas.bind(f"<ButtonPress-{n}>", lambda e: click(e, 1))
        canvas.bind(f"<ButtonRelease-{n}>", lambda e: click(e, 0))
    canvas.bind("<Button-4>", lambda e: scroll(4))
    canvas.bind("<Button-5>", lambda e: scroll(5))
    canvas.bind("<MouseWheel>", lambda e: scroll(4 if e.delta > 0 else 5))
    root.bind("<KeyPress>", lambda e: send(f"key {e.keysym_num} 1"))
    root.bind("<KeyRelease>", lambda e: send(f"key {e.keysym_num} 0"))
    canvas.focus_set()
    threading.Thread(target=read_frames, daemon=True).start()
    update()
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop", choices=["xfce", "gnome", "openbox"], nargs="?", default="xfce")
    parser.add_argument("--usb", action="store_true", help="Display on PC using Tk")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--install", action="store_true", help="Install persistent image and Recovery launcher")
    actions.add_argument("--backup-boot", action="store_true", help="Read current Lineage boot image into a new PC file")
    actions.add_argument("--check", action="store_true", help="Read device status without uploading files")
    actions.add_argument("--stop", action="store_true", help="End the live session")
    args = parser.parse_args()
    if not args.stop and not args.backup_boot:
        for name in ("SHA256SUMS.txt", IMG, "green-run"):
            require((HERE / name).is_file(), f"Missing {HERE / name}. Extract the launcher beside {IMG}.")
    setup_adb()
    identify()
    if args.install:
        install()
        return
    if args.backup_boot:
        backup_boot()
        return
    if args.check:
        check()
        return
    if args.stop:
        shell("touch /tmp/green-a30.stop")
        return
    if args.usb:
        import tkinter as tk
    upload()
    mode = "usb" if args.usb else "phone"
    print("Starting", args.desktop, "on", mode, "— keep USB connected. Ctrl+C to stop.")
    proc = sp.Popen(ADB + ["shell", "-T", RUN, args.desktop, mode],
                    stdin=sp.PIPE if args.usb else sp.DEVNULL,
                    stdout=sp.PIPE if args.usb else None)
    try:
        if args.usb:
            viewer(proc, tk)
        else:
            proc.wait()
    except KeyboardInterrupt:
        pass
    finally:
        if proc.poll() is None:
            shell("touch /tmp/green-a30.stop")
            proc.wait(timeout=12)
    require(proc.returncode == 0, "Session failed. Check recovery permissions and try --usb.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, sp.SubprocessError) as err:
        sys.exit(str(err))
