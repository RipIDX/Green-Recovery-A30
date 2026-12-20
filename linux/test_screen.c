#define main pid_one
#include "init.c"
#undef main
#include <assert.h>

int main(void) {
    for(unsigned depth=16; depth<=32; depth+=8) {
        v.xres=1080; v.yres=2340; v.bits_per_pixel=depth;
        v.red.length=5; v.green.length=6; v.blue.length=5;
        v.red.offset=11; v.green.offset=5; v.blue.offset=0;
        v.yoffset=2340;
        f.line_length=1080*(depth/8)+32;
        mem=calloc(4680,f.line_length);
        assert(mem);
        count=80; page=0; diagnostics=1;
        fb=99999; /* invalid host fd, FBIOPAN_DISPLAY returns EBADF */
        strcpy(lines[0],"SYSTEM");
        draw();
        assert(pages>1 && page==0);
        handle(0,(struct input_event){.type=EV_KEY,.code=KEY_VOLUMEUP,.value=1});
        assert(up && page==1);
        handle(0,(struct input_event){.type=EV_KEY,.code=KEY_VOLUMEUP,.value=0});
        assert(!up);
        ax[1].maximum=1080; ay[1].maximum=2340;
        handle(1,(struct input_event){.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=10});
        handle(1,(struct input_event){.type=EV_ABS,.code=ABS_MT_POSITION_X,.value=230});
        handle(1,(struct input_event){.type=EV_ABS,.code=ABS_MT_POSITION_Y,.value=2040});
        handle(1,(struct input_event){.type=EV_SYN,.code=SYN_REPORT});
        assert(page==0);
        assert(mem[0]==0 && mem[2340*f.line_length]!=0);
        tap(100,50);
        assert(!diagnostics && selection==0);
        tap(100,460);
        assert(!strcmp(choices[selection],"gnome"));
        tap(100,600);
        assert(!strcmp(choices[selection],"openbox"));
        shift(1);
        assert(!strcmp(choices[selection],"xfce"));
        tap(120,870);
        assert(diagnostics);
        free(mem);
    }
    puts("Host screen and input tests passed");
}
