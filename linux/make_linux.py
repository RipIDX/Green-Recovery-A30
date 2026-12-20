"""Build the A30 Alpine desktop bootstrap. Never opens a device or invokes a flasher."""
import gzip, hashlib, os, stat, struct, subprocess, tarfile
from pathlib import Path
from font import generate

OUT = Path("out")
SOURCE = Path("twrp-3.7.0_9-0-a30.img")
ALPINE = Path("alpine-minirootfs-3.21.10-aarch64.tar.gz")
TARGET = OUT/"a30-alpine-desktop-dev02.img"
def require(test,reason):
    if not test:
        raise ValueError(reason)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def align(n,size=4):
    return (n+size-1)//size*size

def read_archive(blob):
    cursor=0
    files={}
    while True:
        head=blob[cursor:cursor+110]
        require(head[:6]==b"070701","bad newc header")
        fields=[int(head[i:i+8],16) for i in range(6,110,8)]
        mode,size,n=fields[1],fields[6],fields[11]
        cursor+=110
        name=blob[cursor:cursor+n-1].decode()
        if name=="TRAILER!!!":
            return files
        cursor=align(cursor+n)
        require(name not in files and cursor+size<=len(blob),"duplicate or truncated file")
        files[name]=(mode,blob[cursor:cursor+size])
        cursor=align(cursor+size)

def archive(files):
    out=bytearray()
    for ino,(name,(mode,content)) in enumerate([*files.items(),("TRAILER!!!",(0,b""))],1):
        nb=name.encode()+b"\0"
        major,minor=(5,1) if name=="dev/console" else (0,0)
        values=(ino,mode,0,42 if name=="etc/shadow" else 0,2 if stat.S_ISDIR(mode) else 1,0,len(content),0,0,major,minor,len(nb),0)
        out+=b"070701"+b"".join(("%08x"%x).encode() for x in values)+nb
        out+=bytes(-len(out)%4)
        out+=content
        out+=bytes(-len(out)%4)
    out+=bytes(-len(out)%512)
    return bytes(out)

def rootfs():
    require(sha(ALPINE.read_bytes())=="fc957a820e80660eec7c1dde2b619385f153f1c04d0eb537449eb6b6c24ba107","wrong Alpine archive")
    files={}
    with tarfile.open(ALPINE) as tar:
        for item in tar:
            name=item.name.removeprefix("./")
            require(item.uid==0 and item.gid==(42 if name=="etc/shadow" else 0),"unexpected ownership")
            if name in ("","."):continue
            require(not name.startswith("/") and ".." not in name.split("/"),"invalid path")
            if item.isdir(): kind,content=stat.S_IFDIR,b""
            elif item.issym():kind,content=stat.S_IFLNK,item.linkname.encode()
            elif item.isfile():kind,content=stat.S_IFREG,tar.extractfile(item).read()
            else:raise ValueError(name)
            files[name]=(kind|item.mode,content)
    with (OUT/"green-desktops.ext4").open("rb") as image:
        digest=hashlib.sha256()
        while chunk:=image.read(1048576):
            digest.update(chunk)
        require(image.tell()==1344*1048576,"desktop filesystem length")
    files["desktop.digest"]=(0o100644,("1344 "+digest.hexdigest()+"\n").encode())
    files["desktop.sh"]=(0o100755,Path("desktop/enter.sh").read_bytes())
    files["chooser.rgb"]=(0o100644,(OUT/"chooser.rgb").read_bytes())
    files["init"]=(0o100755,(OUT/"init").read_bytes())
    files["report.sh"]=(0o100755,Path("report.sh").read_bytes())
    files["dev/console"]=(stat.S_IFCHR|0o600,b"")
    # The pinned archive has one special group, shadow (42).
    return dict(sorted(files.items()))

def parse(d):
    require(d[:8]==b"ANDROID!","image magic")
    ks,_,rs,_,second,_,_,page,ver=struct.unpack_from("<9I",d,8)
    size,dt,hs=struct.unpack_from("<IQI",d,1632)
    require((page,ver,hs,second)==(2048,1,1648,0),"expected A30 reference v1 header")
    off=page+align(ks,page)
    require(dt==off+align(rs,page) and len(d)==dt+align(size,page),"invalid offsets")
    require(d[dt:dt+4]==bytes.fromhex("d7b7ab1e"),"bad recovery overlay")
    h=hashlib.sha1()
    for piece in (d[page:page+ks],d[off:off+rs],b"",b"",d[dt:dt+size]):
        h.update(piece+struct.pack("<I",len(piece)))
    return off,rs,dt,size,h.digest()

def validate(d,ref):
    a,r,dt,ds,digest=parse(d)
    old,_,old_dt,_,_=parse(ref)
    require(d[576:596]==digest,"header digest")
    require(d[2048:a]==ref[2048:old] and d[dt:]==ref[old_dt:],"kernel or DTBO modified")
    require(len(d)<=len(ref),"image larger than source")
    files=read_archive(gzip.decompress(d[a:a+r]))
    require(files==rootfs(),"initramfs mismatch")
    for path in ("init","bin/busybox","lib/ld-musl-aarch64.so.1"):
        mode,elf=files[path]
        require(mode&0o111 and elf[:6]==b"\x7fELF\x02\x01" and elf[18:20]==b"\xb7\x00",path)
    require(files["bin/sh"][1]==b"/bin/busybox" and files["etc/alpine-release"][1].strip()==b"3.21.10","Alpine root")
    for path in ("bin/grep","bin/cat","bin/sed","bin/uname","usr/bin/head","usr/bin/tr","dev","proc","sys","run"):
        require(path in files,path)
    require(not any(x in files for x in ("init.rc","sbin/recovery","system/bin/init")),"old userspace")
    require(struct.unpack_from(">I",d,dt+16)[0]==3,"DTBO count")
    print("Validated",len(files),"entries and three device tree overlays")

def build():
    OUT.mkdir(exist_ok=True)
    ref=SOURCE.read_bytes()
    require(sha(ref)=="e6200d184ba677553a74fe70e204e86aa11902716e890d267c40f309f82203be","wrong recovery source")
    a,r,dt,_,digest=parse(ref)
    require(ref[576:596]==digest,"unexpected reference digest")
    tw=read_archive(gzip.decompress(ref[a:a+r]))
    from desktop.artwork import artwork
    artwork(tw["twres/fonts/RobotoCondensed-Regular.ttf"][1],OUT)
    generate(tw["twres/fonts/DroidSansMono.ttf"][1],OUT/"font.h")
    conf=gzip.decompress(ref.split(b"IKCFG_ST",1)[1].split(b"IKCFG_ED",1)[0])
    for key in ["ARM64","BLK_DEV_INITRD","RD_GZIP","BINFMT_ELF","DEVTMPFS","INPUT_EVDEV","FB","TMPFS","EXYNOS_DECON_LCD_EA8076_A30"]:
        require(("CONFIG_"+key+"=y").encode() in conf.splitlines(),key)
    (OUT/"kernel.config").write_bytes(conf)
    subprocess.run([os.environ.get("ZIG","zig"),"cc","-target","aarch64-linux-musl","-static","-Iout","-Wall","-Wextra","-Werror","-Os","-s","init.c","-o","out/init"],check=True)
    ram=gzip.compress(archive(rootfs()),compresslevel=9,mtime=0)
    d=bytearray(ref[:a])+ram
    d+=bytes(-len(d)%2048)
    struct.pack_into("<I",d,16,len(ram))
    struct.pack_into("<Q",d,1636,len(d))
    d+=ref[dt:]
    d[576:596]=parse(d)[4]
    validate(d,ref)
    TARGET.write_bytes(d)
    (OUT/"SHA256SUMS.txt").write_text(sha(d)+"  "+TARGET.name+"\n")
    print(TARGET,len(d),sha(d))
if __name__=="__main__":build()
