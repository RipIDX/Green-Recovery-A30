// Run a trusted, hash-checked ext4 image under the existing recovery kernel.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/loop.h>
#include <sched.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#define ROOT "/tmp/green-a30-root"
#define IMG "/data/green-linux-dev03/GreenLinux-A30.img"
#define TEMP (MS_NODEV | MS_NOSUID)
static void fail(const char *msg) {
  perror(msg);
  _exit(1);
}
static void attach(void) {
  int img = open(IMG, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
  struct stat st;
  if (img < 0 || fstat(img, &st) || flock(img, LOCK_EX | LOCK_NB))
    fail(IMG);
  if (!S_ISREG(st.st_mode) || st.st_size != 1344LL * 1024 * 1024) {
    fprintf(stderr, "Unexpected system image\n");
    exit(1);
  }
  char path[64];
  for (int i = 0; i < 32; i++) {
    snprintf(path, sizeof path, "/dev/%sloop%d", i < 16 ? "block/" : "",
             i % 16);
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0)
      continue;
    if (ioctl(fd, LOOP_SET_FD, img) < 0) {
      close(fd);
      continue;
    }
    struct loop_info64 info = {.lo_flags =
                                   LO_FLAGS_READ_ONLY | LO_FLAGS_AUTOCLEAR};
    if (ioctl(fd, LOOP_SET_STATUS64, &info) < 0) {
      ioctl(fd, LOOP_CLR_FD, 0);
      fail("loop status");
    }
    if (mount(path, ROOT, "ext4", MS_RDONLY | TEMP, "noload"))
      fail("read-only ext4");
    close(fd);
    fprintf(stderr, "Mounted read-only system via %s\n", path);
    return;
  }
  fprintf(stderr, "No available loop device\n");
  exit(1);
}
static void tmp(const char *path, const char *options) {
  if (mount("tmpfs", path, "tmpfs", TEMP, options))
    fail(path);
}
static int node(const char *name, int optional) {
  char dest[128];
  snprintf(dest, sizeof dest, ROOT "%s", name);
  struct stat st;
  if (stat(name, &st) < 0 && optional)
    return 0;
  if (stat(name, &st) < 0 || !S_ISCHR(st.st_mode))
    fail(name);
  if (mknod(dest, S_IFCHR | 0600, st.st_rdev) || chown(dest, 1000, 1000) ||
      chmod(dest, optional ? 0600 : 0666))
    fail(dest);
  return 1;
}
static void devices(int phone) {
  if (mount("tmpfs", ROOT "/dev", "tmpfs", MS_NOSUID, "mode=755,size=2m"))
    fail("dev");
  node("/dev/null", 0);
  node("/dev/zero", 0);
  node("/dev/random", 0);
  node("/dev/urandom", 0);
  node("/dev/tty", 0);
  if (mkdir(ROOT "/dev/pts", 0755) || mkdir(ROOT "/dev/shm", 0755))
    fail("mkdir");
  if (mount("devpts", ROOT "/dev/pts", "devpts", MS_NOSUID | MS_NOEXEC,
            "newinstance,mode=0620,ptmxmode=0666")) {
    // Older Android kernels have no CONFIG_DEVPTS_MULTIPLE_INSTANCES.
    if (mount("/dev/pts", ROOT "/dev/pts", NULL, MS_BIND, NULL))
      fail("devpts");
    node("/dev/ptmx", 0);
  } else if (symlink("pts/ptmx", ROOT "/dev/ptmx"))
    fail("ptmx");
  if (symlink("/proc/self/fd", ROOT "/dev/fd"))
    fail("fd");
  tmp(ROOT "/dev/shm", "mode=1777,size=64m");
  if (!phone)
    return;
  if (mkdir(ROOT "/dev/graphics", 0755) || mkdir(ROOT "/dev/input", 0755))
    fail("graphics");
  if (!node("/dev/graphics/fb0", 1) && !node("/dev/fb0", 1))
    fail("No framebuffer. Try --usb");
  for (int i = 0; i < 32; i++) {
    char name[64];
    snprintf(name, sizeof name, "/dev/input/event%d", i);
    node(name, 1);
  }
}
#define STORAGE "/data/green-linux-dev03"
#define EMBED(sym, path)                                                       \
  __asm__(".pushsection .rodata\n" #sym ":\n.incbin \"" path "\"\n" #sym       \
          "_end:\n.popsection\n");                                             \
  extern const unsigned char sym[], sym##_end[]
EMBED(bridge_data, "out/bridge4");
EMBED(session_data, "desktop/session.sh");

static void overlay_file(const char *file, const unsigned char *data,
                         size_t len) {
  char src[160], dest[160];
  snprintf(src, sizeof src, ROOT "/run/%s", file);
  snprintf(dest, sizeof dest, ROOT "/opt/green/%s", file);
  int fd = open(src, O_WRONLY | O_EXCL | O_CREAT, 0755);
  if (fd < 0 || write(fd, data, len) != (ssize_t)len || close(fd) ||
      mount(src, dest, NULL, MS_BIND, NULL))
    fail(file);
}
static void persistent_home(void) {
  struct stat st;
  const char *path = STORAGE "/home";
  if (mkdir(path, 0755) && errno != EEXIST)
    fail(path);
  if (lstat(path, &st) || !S_ISDIR(st.st_mode) || st.st_uid != 0 ||
      (st.st_mode & 0022))
    fail("unsafe home");
  if (mkdir(STORAGE "/home/green", 0700) && errno != EEXIST)
    fail("green");
  if (lstat(STORAGE "/home/green", &st) || !S_ISDIR(st.st_mode) ||
      (st.st_uid != 1000 && st.st_uid != 0))
    fail("unsafe user directory");
  if (mount(path, ROOT "/home", NULL, MS_BIND, NULL) ||
      mount(NULL, ROOT "/home", NULL, MS_BIND | MS_REMOUNT | TEMP | MS_NOEXEC,
            NULL))
    fail(path);
}

static int supervise(char *desktop, char *mode) {
  if (prctl(PR_SET_PDEATHSIG, SIGKILL))
    fail("pdeathsig");
  if (mount("proc", ROOT "/proc", "proc", TEMP | MS_NOEXEC | MS_RDONLY, NULL))
    fail("proc");
  if (mount("sysfs", ROOT "/sys", "sysfs", TEMP | MS_RDONLY | MS_NOEXEC, NULL))
    fail("sysfs");
  tmp(ROOT "/run", "mode=755,size=64m");
  tmp(ROOT "/tmp", "mode=1777,size=128m");
  persistent_home();
  overlay_file("bridge", bridge_data, bridge_data_end - bridge_data);
  overlay_file("session.sh", session_data, session_data_end - session_data);
  devices(!strcmp(mode, "phone"));
  if (chdir(ROOT) || chroot(".") || chdir("/"))
    fail("chroot");
  if (clearenv() || setenv("GREEN_DISPLAY", mode, 1))
    fail("environment");
  pid_t app = fork();
  if (app < 0)
    fail("fork");
  if (!app) {
    execl("/bin/sh", "sh", "/opt/green/system.sh", desktop, (char *)NULL);
    fail("exec");
  }
  int status;
  for (;;) {
    pid_t pid = wait(&status);
    if (pid == app)
      return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
    if (pid < 0 && errno != EINTR)
      fail("wait");
  }
}
static volatile sig_atomic_t stopped;
static void stop(int sig) { stopped = sig; }
int main(int argc, char **argv) {
  if (geteuid() != 0 || argc != 3 ||
      (strcmp(argv[1], "xfce") && strcmp(argv[1], "gnome") &&
       strcmp(argv[1], "openbox")) ||
      (strcmp(argv[2], "phone") && strcmp(argv[2], "usb")))
    return 2;
  umask(022);
  if (unshare(CLONE_NEWNS | CLONE_NEWPID | CLONE_NEWNET | CLONE_NEWUTS) ||
      mount(NULL, "/", NULL, MS_PRIVATE | MS_REC, NULL))
    fail("private namespaces");
  if (sethostname("green-a30", 9))
    fail("hostname");
  if (mkdir(ROOT, 0700) && errno != EEXIST)
    fail(ROOT);
  struct stat st;
  if (lstat(ROOT, &st) || !S_ISDIR(st.st_mode) || st.st_uid != 0 ||
      (st.st_mode & 0077))
    fail(ROOT);
  attach();
  pid_t child = fork();
  if (child < 0)
    fail("fork");
  if (!child)
    return supervise(argv[1], argv[2]);
  signal(SIGHUP, stop);
  signal(SIGINT, stop);
  signal(SIGTERM, stop);
  int status;
  for (;;) {
    pid_t pid = waitpid(child, &status, WNOHANG);
    if (pid == child)
      return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
    if (pid < 0 && errno != EINTR)
      fail("waitpid");
    if (stopped || access("/tmp/green-a30.stop", F_OK) == 0) {
      kill(child, SIGKILL);
      waitpid(child, &status, 0);
      return 0;
    }
    usleep(250000);
  }
}
