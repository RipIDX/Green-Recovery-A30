// A30 early userspace. Diagnostics and a chooser for an optional read-only desktop root.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <linux/input.h>
#include <linux/reboot.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "font.h"

static struct fb_var_screeninfo v;
static struct fb_fix_screeninfo f;
static int fb = -1;
static unsigned char *mem;
static unsigned scale;
static int page, pages;
static char lines[192][45];
static int count;
static unsigned channel(unsigned value, struct fb_bitfield bits) {
    if (!bits.length || bits.length>8 || bits.offset+bits.length>32) return 0;
    return (value>>(8-bits.length))<<bits.offset;
}
static uint32_t color(unsigned rgb) {
    return channel(rgb>>16,v.red) | channel(rgb>>8 & 255,v.green) |
           channel(rgb & 255,v.blue) | channel(255,v.transp);
}
static void rect(unsigned x,unsigned y,unsigned w,unsigned h,unsigned rgb) {
    if (x>=v.xres || y>=v.yres) return;
    if (w>v.xres-x) w=v.xres-x;
    if (h>v.yres-y) h=v.yres-y;
    unsigned bpp=v.bits_per_pixel/8;
    uint32_t pixel=color(rgb);
    for (unsigned row=y;row<y+h;row++) {
        unsigned char *p=mem+(size_t)(row+v.yoffset)*f.line_length+(x+v.xoffset)*bpp;
        for(unsigned i=0;i<w;i++,p+=bpp) memcpy(p,&pixel,bpp);
    }
}
static void label(unsigned x,unsigned y,const char *s,unsigned rgb) {
    for (;*s && x+12*scale<=v.xres;s++,x+=12*scale) {
        unsigned c=(unsigned char)*s;
        if (c<32 || c>126) c='?';
        for(unsigned j=0;j<24;j++)
            for(unsigned i=0;i<12;i++)
                if (glyph[c-32][j] & (1u<<i))
                    rect(x+i*scale,y+j*scale,scale,scale,rgb);
    }
}
static void parse(FILE *in) {
    char buf[256];
    count=0;
    while(count<192 && fgets(buf,sizeof buf,in)) {
        buf[strcspn(buf,"\r\n")]=0;
        for(char *p=buf;*p;p++) if (*p=='\t') *p=' ';
        snprintf(lines[count++],45,"%.42s",buf);
    }
}
static void draw(void) {
    unsigned w=v.xres,h=v.yres;
    scale=w/540;
    if (!scale) scale=1;
    unsigned pad=14*scale, row=36*scale, y=h/10;
    int rows=(int)((h*78/100-y)/row);
    if (rows<1) rows=1;
    pages=count ? (count+rows-1)/rows : 1;
    page=(page+pages)%pages;
    rect(0,0,w,h,0x222222);
    rect(0,0,w,y,0x292929);
    label(pad,y/2,"<  Desktops    /    Hardware",0xf4f4f4);
    rect(0,y-3,w,3,0x65b552);
    for(int i=page*rows;i<count && i<(page+1)*rows;i++,y+=row) {
        int header=!strcmp(lines[i],"SYSTEM") || !strcmp(lines[i],"DISPLAY AND INPUT") ||
                   !strcmp(lines[i],"STORAGE") || !strcmp(lines[i],"END");
        if(header) rect(0,y,w,row,0x303030);
        rect(pad,y+row-1,w-pad*2,1,0x414141);
        label(pad,y+6*scale,lines[i],header?0x8dd976:0xdddddd);
    }
    char info[64];
    snprintf(info,sizeof info,"RAM only   /   %d of %d   /   Vol - or +",page+1,pages);
    label(pad,h*80/100,info,0x7cc4d6);
    rect(pad,h*85/100,w/2-pad-4*scale,h/14,0x286c80);
    rect(w/2+4*scale,h*85/100,w/2-pad-4*scale,h/14,0x286c80);
    label(w/4-48*scale,h*85/100+h/28-12*scale,"Previous",0xffffff);
    label(3*w/4-24*scale,h*85/100+h/28-12*scale,"Next",0xffffff);
    label(pad,h*94/100,"Hold Vol + and Vol - 3s for Recovery",0xbbbbbb);
    if (fb>=0) ioctl(fb,FBIOPAN_DISPLAY,&v);
}
#include "desktop/chooser.h"
#ifdef PREVIEW
int main(void) {
    v.xres=1080; v.yres=2340; v.bits_per_pixel=32;
    v.red.length=v.green.length=v.blue.length=8; v.green.offset=8; v.blue.offset=16;
    f.line_length=v.xres*4;
    mem=calloc(v.yres,f.line_length);
    parse(stdin); if(getenv("DIAGNOSTICS"))draw();else chooser();
    fwrite(mem,f.line_length,v.yres,stdout);
    free(mem);
}
#else
static void logmsg(const char *msg) {
    int fd=open("/dev/kmsg",O_WRONLY|O_CLOEXEC);
    if(fd>=0) { dprintf(fd,"<5>green-init: %s\n",msg); close(fd); }
}
static int screen(void) {
    fb=open("/dev/graphics/fb0",O_RDWR|O_CLOEXEC);
    if(fb<0) fb=open("/dev/fb0",O_RDWR|O_CLOEXEC);
    if(fb<0) return 0;
    if(ioctl(fb,FBIOGET_VSCREENINFO,&v)<0 || ioctl(fb,FBIOGET_FSCREENINFO,&f)<0 ||
       v.xres<540 || v.xres>4096 || v.yres<900 || v.yres>8192 ||
       (v.bits_per_pixel!=32 && v.bits_per_pixel!=16 && v.bits_per_pixel!=24) ||
       ((uint64_t)v.xres+v.xoffset)*(v.bits_per_pixel/8)>f.line_length ||
       ((uint64_t)v.yres+v.yoffset)*f.line_length>f.smem_len) goto fail;
    mem=mmap(NULL,f.smem_len,PROT_READ|PROT_WRITE,MAP_SHARED,fb,0);
    if(mem==MAP_FAILED) goto fail;
    ioctl(fb,FBIOBLANK,FB_BLANK_UNBLANK);
    return 1;
fail:
    close(fb); fb=-1; return 0;
}
static void report(void) {
    int fd=open("/run/hardware.txt",O_CREAT|O_TRUNC|O_WRONLY,0600);
    if(fd<0) return;
    pid_t pid=fork();
    if(pid==0) {
        dup2(fd,1); close(fd);
        execl("/bin/sh","sh","/report.sh",(char *)NULL);
        _exit(127);
    }
    close(fd);
    int status=0;
    if(pid<0 || waitpid(pid,&status,0)<0 || status) logmsg("report failed");
    FILE *in=fopen("/run/hardware.txt","r");
    if(in) { parse(in); fclose(in); }
    if(!count) strcpy(lines[count++],"Alpine shell failed to start");
}
static long now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return t.tv_sec*1000+t.tv_nsec/1000000;
}
#define N 32
static struct pollfd dev[N];
static struct input_absinfo ax[N],ay[N];
static int x[N],y[N],slot[N],pressed[N];
static void scan(void) {
    for(int i=0;i<N;i++) if(dev[i].fd<0) {
        char path[80];
        snprintf(path,sizeof path,"/dev/input/event%d",i);
        int fd=open(path,O_RDONLY|O_NONBLOCK|O_CLOEXEC);
        if(fd<0) continue;
        dev[i]=(struct pollfd){.fd=fd,.events=POLLIN};
        ioctl(fd,EVIOCGABS(ABS_MT_POSITION_X),&ax[i]);
        ioctl(fd,EVIOCGABS(ABS_MT_POSITION_Y),&ay[i]);
    }
}
static void shift(int d) {
    if(session || fb<0)return;
    if(diagnostics){page+=d;draw();}
    else {selection=(selection+d+3)%3;notice=NULL;chooser();}
}
static int up,down;
static void handle(int i,struct input_event e) {
    if(e.type==EV_KEY && e.value!=2) {
        if(e.code==KEY_POWER && e.value==1 && !session && fb>=0){
            if(diagnostics){diagnostics=0;chooser();}else launch();
        }
        if(e.code==KEY_VOLUMEUP) { up=e.value; if(up) shift(1); }
        if(e.code==KEY_VOLUMEDOWN) { down=e.value; if(down) shift(-1); }
    }
    if(e.type==EV_ABS) {
        if(e.code==ABS_MT_SLOT) slot[i]=e.value;
        if(slot[i]!=0) return;
        if(e.code==ABS_MT_TRACKING_ID) pressed[i]=(e.value>=0);
        if(e.code==ABS_MT_POSITION_X) x[i]=e.value;
        if(e.code==ABS_MT_POSITION_Y) y[i]=e.value;
    }
    if(e.type==EV_SYN && e.code==SYN_REPORT && pressed[i]) {
        pressed[i]=0;
        long rx=(long)ax[i].maximum-ax[i].minimum;
        long ry=(long)ay[i].maximum-ay[i].minimum;
        if(rx>0 && ry>0)tap(((long)x[i]-ax[i].minimum)*539/rx,((long)y[i]-ay[i].minimum)*1169/ry);
    }
}
int main(void) {
    if(getpid()!=1) return 1;
    umask(022);
    mount("devtmpfs","/dev","devtmpfs",MS_NOSUID,NULL);
    mkdir("/dev/pts",0755);
    mount("devpts","/dev/pts","devpts",MS_NOSUID|MS_NOEXEC,NULL);
    mount("proc","/proc","proc",MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL);
    mount("sysfs","/sys","sysfs",MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL);
    mount("tmpfs","/run","tmpfs",MS_NOSUID|MS_NODEV,"size=4m");
    sethostname("a30",3);
    logmsg("Alpine ARM64 init started");
    for(int i=0;i<N;i++) dev[i].fd=-1;
    long next=0,held=0;
    for(;;) {
        long t=now();
        session_check();
        if(t>=next) {
            scan();
            int opened=(fb<0 && screen());
            if(!session && (opened||diagnostics))report();
            if(opened)chooser();
            else if(fb>=0 && diagnostics && !session)draw();
            next=t+(fb<0 ? 2000:10000);
        }
        if(up && down) {
            if(!held) held=t;
            if(t-held>=3000) {
                logmsg("reboot to recovery requested");
                syscall(SYS_reboot,LINUX_REBOOT_MAGIC1,LINUX_REBOOT_MAGIC2,
                        LINUX_REBOOT_CMD_RESTART2,"recovery");
                held=t;
            }
        } else held=0;
        if(poll(dev,N,150)<=0) continue;
        for(int i=0;i<N;i++) {
            if(dev[i].revents&(POLLHUP|POLLERR|POLLNVAL)) {
                close(dev[i].fd); dev[i].fd=-1; up=down=0;
            } else if(dev[i].revents&POLLIN) {
                struct input_event ev;
                while(read(dev[i].fd,&ev,sizeof ev)==sizeof ev) handle(i,ev);
            }
        }
    }
}
#endif
