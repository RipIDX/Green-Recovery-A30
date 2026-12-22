// Copies Xvfb's 24-bit XWD to the Exynos framebuffer. No GPU or virtual
// terminal.
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <linux/input.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
typedef struct _XDisplay Display;
extern Display *XOpenDisplay(const char *);
extern int XFlush(Display *);
extern int XTestFakeMotionEvent(Display *, int, int, int, unsigned long);
extern int XTestFakeButtonEvent(Display *, unsigned, int, unsigned long);
static Display *display;
static int fb = -1;
static struct fb_var_screeninfo v;
static struct fb_fix_screeninfo f;
static unsigned char *mem;
enum { W = 540, H = 1170, DEVICES = 32 };
static unsigned char *source;
static uint32_t colors[4][256];
static uint32_t chan(unsigned c, struct fb_bitfield b) {
  if (!b.length || b.length > 8 || b.offset + b.length > 32)
    return 0;
  return (c >> (8 - b.length)) << b.offset;
}
static int load_xwd(char *path) {
  int fd = open(path, O_RDONLY | O_CLOEXEC);
  uint32_t head[25];
  struct stat st;
  if (fd < 0 || fstat(fd, &st) || read(fd, head, sizeof head) != sizeof head)
    return 0;
  for (int i = 0; i < 25; i++)
    head[i] = ntohl(head[i]);
  if (head[1] != 7 || head[2] != 2 || head[3] != 24 || head[4] != W ||
      head[5] != H || head[7] != 0 || head[11] != 32 || head[12] != W * 4 ||
      head[14] != 0xff0000 || head[15] != 0xff00 || head[16] != 0xff ||
      head[0] > 8192 || head[19] > 256)
    return 0;
  size_t off = head[0] + head[19] * 12;
  if (st.st_size != (off_t)(off + 4 * W * H))
    return 0;
  void *base = mmap(NULL, st.st_size, PROT_READ, MAP_SHARED, fd, 0);
  close(fd);
  if (base == MAP_FAILED)
    return 0;
  source = (unsigned char *)base + off;
  return 1;
}
static int prepare(void) {
  if (v.xres != W * 2 || v.yres != H * 2 ||
      (v.bits_per_pixel != 32 && v.bits_per_pixel != 16) ||
      ((uint64_t)v.xres + v.xoffset) * (v.bits_per_pixel / 8) > f.line_length ||
      ((uint64_t)v.yres + v.yoffset) * f.line_length > f.smem_len)
    return 0;
  for (int i = 0; i < 256; i++) {
    colors[0][i] = chan(i, v.blue);
    colors[1][i] = chan(i, v.green);
    colors[2][i] = chan(i, v.red);
    colors[3][i] = chan(i, v.transp);
  }
  return 1;
}
static void copy_frame(void) {
  int n = v.bits_per_pixel / 8;
  unsigned char row[W * 8];
  for (int y = 0; y < H; y++) {
    const unsigned char *s = source + 4 * y * W;
    for (int x = 0; x < W; x++, s += 4) {
      uint32_t c =
          colors[0][s[0]] | colors[1][s[1]] | colors[2][s[2]] | colors[3][255];
      for (int j = 0; j < 2; j++)
        memcpy(row + (2 * x + j) * n, &c, n);
    }
    unsigned char *p =
        mem + (y * 2 + v.yoffset) * f.line_length + v.xoffset * n;
    memcpy(p, row, 2 * W * n);
    memcpy(p + f.line_length, row, 2 * W * n);
  }
  if (fb >= 0)
    ioctl(fb, FBIOPAN_DISPLAY, &v);
}
static pid_t keyboard;
static void toggle_keyboard(void) {
  if (keyboard > 0 && waitpid(keyboard, NULL, WNOHANG) == 0) {
    kill(keyboard, SIGTERM);
    return;
  }
  keyboard = fork();
  if (!keyboard) {
    execl("/usr/bin/matchbox-keyboard", "matchbox-keyboard", (char *)NULL);
    _exit(127);
  }
}
struct touch {
  struct input_absinfo x, y;
  int slot, down, sent, px, py, dirty;
};
static int position(int value, struct input_absinfo axis, int limit) {
  long range = (long)axis.maximum - axis.minimum;
  if (range <= 0)
    return 0;
  long pos = ((long)value - axis.minimum) * (limit - 1) / range;
  return pos < 0 ? 0 : pos >= limit ? limit - 1 : (int)pos;
}
static void event(struct touch *p, struct input_event e) {
  if (e.type == EV_KEY && e.code == KEY_VOLUMEDOWN && e.value == 1)
    toggle_keyboard();
  if (e.type == EV_ABS) {
    if (e.code == ABS_MT_SLOT)
      p->slot = e.value;
    if (p->slot != 0)
      return;
    if (e.code == ABS_MT_TRACKING_ID)
      p->down = e.value >= 0;
    else if (e.code == ABS_MT_POSITION_X)
      p->px = position(e.value, p->x, W);
    else if (e.code == ABS_MT_POSITION_Y)
      p->py = position(e.value, p->y, H);
    else
      return;
    p->dirty = 1;
  }
  if (e.type == EV_SYN && e.code == SYN_REPORT && p->dirty) {
    p->dirty = 0;
    if (p->down)
      XTestFakeMotionEvent(display, 0, p->px, p->py, 0);
    if (p->sent != p->down)
      XTestFakeButtonEvent(display, 1, p->down, 0);
    p->sent = p->down;
    XFlush(display);
  }
}
// Request/response over a binary adb shell. No TCP listener on the phone.
extern unsigned char XKeysymToKeycode(Display *, unsigned long);
extern int XTestFakeKeyEvent(Display *, unsigned, int, unsigned long);
#ifdef GREEN_V4
// Each reply occupies one line. Escape LF and ESC so stray diagnostics
// cannot permanently shift the following frames. zlib verifies Adler-32.
extern int compress2(unsigned char *, unsigned long *, const unsigned char *,
                     unsigned long, int);
static int send_frame(int force) {
  static unsigned char snapshot[W * H * 4], rgb[W * H * 3];
  static unsigned char zipped[sizeof rgb + 4096], wire[2 * sizeof zipped + 8];
  static int valid;
  if (!force && valid && !memcmp(snapshot, source, sizeof snapshot))
    return fputs("GA4=\n", stdout) < 0 || fflush(stdout);
  memcpy(snapshot, source, sizeof snapshot);
  valid = 1;
  for (int i = 0; i < W * H; i++) {
    rgb[3 * i] = snapshot[4 * i + 2];
    rgb[3 * i + 1] = snapshot[4 * i + 1];
    rgb[3 * i + 2] = snapshot[4 * i];
  }
  unsigned long n = sizeof zipped;
  if (compress2(zipped, &n, rgb, sizeof rgb, 1))
    return 1;
  memcpy(wire, "GA4:", 4);
  size_t end = 4;
  for (unsigned long i = 0; i < n; i++) {
    unsigned char c = zipped[i];
    if (c == 10 || c == 27) {
      wire[end++] = 27;
      c ^= 32;
    }
    wire[end++] = c;
  }
  wire[end++] = '\n';
  return fwrite(wire, 1, end, stdout) != end || fflush(stdout);
}
#endif
static int usb(void) {
#ifndef GREEN_V4
  static unsigned char pixels[W * H * 3];
#endif
  char cmd[96];
  while (fgets(cmd, sizeof cmd, stdin)) {
    int a, b;
#ifdef GREEN_V4
    if (!strcmp(cmd, "frame\n") || !strcmp(cmd, "refresh\n")) {
      if (send_frame(cmd[0] == 'r'))
        return 1;
#else
    if (!strcmp(cmd, "frame\n")) {
      for (int i = 0; i < W * H; ++i) {
        pixels[i * 3] = source[i * 4 + 2];
        pixels[i * 3 + 1] = source[i * 4 + 1];
        pixels[i * 3 + 2] = source[i * 4];
      }
      if (fwrite(pixels, 1, sizeof pixels, stdout) != sizeof pixels ||
          fflush(stdout))
        return 1;
#endif
    } else if (sscanf(cmd, "move %d %d", &a, &b) == 2 && a >= 0 && a < W &&
               b >= 0 && b < H)
      XTestFakeMotionEvent(display, 0, a, b, 0);
    else if (sscanf(cmd, "button %d %d", &a, &b) == 2 && a > 0 && a <= 5)
      XTestFakeButtonEvent(display, a, !!b, 0);
    else if (sscanf(cmd, "key %d %d", &a, &b) == 2 && a > 0) {
      unsigned key = XKeysymToKeycode(display, a);
      if (key)
        XTestFakeKeyEvent(display, key, !!b, 0);
    } else if (!strcmp(cmd, "quit\n"))
      break;
    XFlush(display);
  }
  return 0;
}

int main(int argc, char **argv) {
  if (argc < 2 || !load_xwd(argv[1]))
    return 2;
  if (argc == 3 && !strcmp(argv[2], "--test")) {
    v.xres = 2 * W;
    v.yres = 2 * H;
    v.bits_per_pixel = 32;
    v.red.length = v.green.length = v.blue.length = 8;
    v.red.offset = 16;
    v.green.offset = 8;
    f.line_length = W * 8;
    f.smem_len = f.line_length * 2 * H;
    mem = calloc(1, f.smem_len);
    if (!mem || !prepare())
      return 3;
    copy_frame();
    printf("%02x%02x%02x\n", mem[2], mem[1], mem[0]);
    free(mem);
    return 0;
  }
  display = XOpenDisplay(NULL);
  if (!display)
    return 4;
  if (argc == 3 && !strcmp(argv[2], "--usb"))
    return usb();
  fb = open("/dev/graphics/fb0", O_RDWR | O_CLOEXEC);
  if (fb < 0)
    fb = open("/dev/fb0", O_RDWR | O_CLOEXEC);
  if (fb < 0 || ioctl(fb, FBIOGET_VSCREENINFO, &v) ||
      ioctl(fb, FBIOGET_FSCREENINFO, &f) || !prepare())
    return 5;
  mem = mmap(NULL, f.smem_len, PROT_READ | PROT_WRITE, MAP_SHARED, fb, 0);
  if (mem == MAP_FAILED)
    return 6;
  struct pollfd dev[DEVICES] = {0};
  struct touch t[DEVICES] = {0};
  int touches = 0;
  for (int i = 0; i < DEVICES; i++) {
    char name[64];
    snprintf(name, sizeof name, "/dev/input/event%d", i);
    dev[i].fd = open(name, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
    dev[i].events = POLLIN;
    if (dev[i].fd < 0)
      continue;
    ioctl(dev[i].fd, EVIOCGABS(ABS_MT_POSITION_X), &t[i].x);
    ioctl(dev[i].fd, EVIOCGABS(ABS_MT_POSITION_Y), &t[i].y);
    if (t[i].x.maximum > t[i].x.minimum && t[i].y.maximum > t[i].y.minimum) {
      // Do not pass touches through to the underlying recovery.
      if (ioctl(dev[i].fd, EVIOCGRAB, 1) < 0) {
        perror("Cannot grab touchscreen");
        return 7;
      }
      touches++;
    }
  }
  if (!touches) {
    fprintf(stderr, "No multitouch input, use USB display.\n");
    return 8;
  }
  int active = 30;
  for (;;) {
    copy_frame();
    int n = poll(dev, DEVICES, active ? 65 : 300);
    if (active)
      active--;
    if (n <= 0)
      continue;
    for (int i = 0; i < DEVICES; i++) {
      if (dev[i].revents & (POLLHUP | POLLERR | POLLNVAL)) {
        if (t[i].x.maximum > t[i].x.minimum)
          return 9;
        close(dev[i].fd);
        dev[i].fd = -1;
      } else if (dev[i].revents & POLLIN) {
        struct input_event e;
        while (read(dev[i].fd, &e, sizeof e) == sizeof e)
          event(&t[i], e);
        active = 15;
      }
    }
  }
}
