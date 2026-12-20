// Fixed RGB565 artwork is read by scanline. No second full-size RGBA buffer.
static int selection = 0;
#ifndef PREVIEW
static int diagnostics = 0;
static pid_t session = 0;
#endif
static const char *notice = NULL;
#ifndef PREVIEW
static const char *choices[] = {"xfce", "gnome", "openbox"};
#endif
static void chooser(void) {
#ifdef PREVIEW
  FILE *src = fopen("out/chooser.rgb", "rb");
#else
  FILE *src = fopen("/chooser.rgb", "rb");
#endif
  if (!src) {
    draw();
    return;
  }
  uint16_t rgb[540];
  for (unsigned row = 0; row < 1170; row++) {
    if (fread(rgb, 2, 540, src) != 540)
      break;
    unsigned ty = row * v.yres / 1170, by = (row + 1) * v.yres / 1170;
    for (unsigned x = 0; x < 540;) {
      unsigned next = x + 1;
      while (next < 540 && rgb[x] == rgb[next])
        next++;
      unsigned p = rgb[x],
               col = ((p & 0xf800) << 8) | ((p & 0x7e0) << 5) | ((p & 31) << 3);
      rect(x * v.xres / 540, ty, next * v.xres / 540 - x * v.xres / 540,
           by - ty, col);
      x = next;
    }
  }
  fclose(src);
  scale = v.xres / 540;
  for (int i = 0; i < 3; i++) {
    unsigned y = (344 + 138 * i) * v.yres / 1170;
    unsigned x = 458 * v.xres / 540;
    unsigned c = i == selection ? 0xff672f : 0x827786;
    rect(x, y - 12 * scale, 24 * scale, 24 * scale, c);
    rect(x + 2 * scale, y - 10 * scale, 20 * scale, 20 * scale, 0x251d2b);
    if (i == selection)
      rect(x + 6 * scale, y - 6 * scale, 12 * scale, 12 * scale, c);
  }
  if (notice) {
    rect(0, v.yres * 82 / 100, v.xres, 50 * scale, 0x302236);
    label(18 * scale, v.yres * 82 / 100 + 10 * scale, notice, 0xffc7a6);
  }
  if (fb >= 0)
    ioctl(fb, FBIOPAN_DISPLAY, &v);
}
#ifndef PREVIEW
static void launch(void) {
  if (session || fb < 0)
    return;
  notice = "Checking desktop partition...";
  chooser();
  pid_t pid = fork();
  if (pid == 0) {
    int fd = open("/run/desktop.log", O_CREAT | O_TRUNC | O_WRONLY, 0600);
    if (fd >= 0) {
      dup2(fd, 1);
      dup2(fd, 2);
      if (fd > 2)
        close(fd);
    }
    execl("/bin/sh", "sh", "/desktop.sh", choices[selection], (char *)NULL);
    _exit(127);
  }
  if (pid > 0)
    session = pid;
  else {
    notice = "Failed to start session";
    chooser();
  }
}
static void session_check(void) {
  int status;
  pid_t child;
  while ((child = waitpid(-1, &status, WNOHANG)) > 0) {
    if (child != session)
      continue;
    session = 0;
    int code = WIFEXITED(status) ? WEXITSTATUS(status) : -1;
    notice = code == 4   ? "GREENLINUX partition not found"
             : code == 5 ? "Desktop image checksum mismatch"
             : code == 0 ? "Session ended. Reboot for next session."
                         : "Startup failed. Check /run/desktop.log";
    if (fb >= 0)
      chooser();
  }
}
static void tap(int tx, int ty) {
  if (session || fb < 0)
    return;
  if (diagnostics) {
    if (ty >= 994 && ty <= 1080) {
      page += tx < 270 ? -1 : 1;
      draw();
    } else if (ty < 128) {
      diagnostics = 0;
      chooser();
    }
    return;
  }
  if (tx < 28 || tx >= 512)
    return;
  if (ty >= 279 && ty < 693) {
    selection = (ty - 279) / 138;
    notice = NULL;
    chooser();
  } else if (ty >= 746 && ty < 822)
    launch();
  else if (ty >= 849 && ty < 918) {
    diagnostics = 1;
    draw();
  }
}
#endif
