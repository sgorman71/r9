// PID 1 for an isolated, disposable guest. Never run on a phone.
#include <fcntl.h>
#include <linux/android/binderfs.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/wait.h>
#include <unistd.h>
static pid_t start(char *mode) {
  pid_t p = fork();
  if (!p) {
    setenv("LD_LIBRARY_PATH", mode[0] == 's' ? "/system/lib" : "/system/lib64",
           1);
    execl(mode[0] == 's' ? "/server" : "/client", mode, NULL);
    perror("exec");
    _exit(127);
  }
  return p;
}
int main(void) {
  if (getpid() != 1)
    return 1;
  mount("proc", "/proc", "proc", 0, NULL);
  mount("sysfs", "/sys", "sysfs", 0, NULL);
  mknod("/dev/console", S_IFCHR | 0600, makedev(5, 1));
  mknod("/dev/null", S_IFCHR | 0666, makedev(1, 3));
  mknod("/dev/urandom", S_IFCHR | 0666, makedev(1, 9));
  mknod("/dev/ttyS0", S_IFCHR | 0600, makedev(4, 64));
  mknod("/dev/kmsg", S_IFCHR | 0600, makedev(1, 11));
  int fd = open("/dev/kmsg", O_WRONLY);
  if (fd >= 0)
    for (int i = 0; i < 3; i++)
      dup2(fd, i);
  setbuf(stdout, NULL);
  if (fd > 2)
    close(fd);
  puts("R9-07 guest");
  FILE *fp = fopen("/proc/misc", "r");
  char name[128];
  int minor;
  while (fp && fscanf(fp, "%d %127s", &minor, name) == 2) {
    if (strstr(name, "binder") || !strcmp(name, "ashmem")) {
      char path[160];
      snprintf(path, sizeof path, "/dev/%s", name);
      printf("%s %d\n", path, minor);
      mknod(path, S_IFCHR | 0600, makedev(10, minor));
    }
  }
  if (fp)
    fclose(fp);
  mkdir("/dev/binderfs", 0755);
  if (mount("binder", "/dev/binderfs", "binder", 0, NULL))
    perror("binderfs");
  int control = open("/dev/binderfs/binder-control", O_RDWR);
  struct binderfs_device dev = {.name = "hwbinder"};
  if (access("/dev/binderfs/hwbinder", F_OK) &&
      ioctl(control, BINDER_CTL_ADD, &dev))
    perror("BINDER_CTL_ADD");
  close(control);
  symlink("/dev/binderfs/hwbinder", "/dev/hwbinder");
  mkdir("/linkerconfig", 0755);
  close(open("/linkerconfig/ld.config.txt", O_CREAT | O_WRONLY, 0644));
  setenv("LD_LIBRARY_PATH", "/system/lib64", 1);
  for (int trial = 1; trial <= 1; ++trial) {
    unlink("/ready");
    pid_t server = start("server");
    int status = 1, ss = 1;
    if (server < 0)
      break;
    for (int i = 0; i < 500 && access("/ready", F_OK); ++i)
      usleep(10000);
    if (!access("/ready", F_OK)) {
      pid_t client = start("client");
      if (client > 0)
        waitpid(client, &status, 0);
    }
    kill(server, SIGTERM);
    waitpid(server, &ss, 0);
    printf("trial=%d client status=%d service status=%d\n", trial, status, ss);
    if (status || ss)
      break;
  }
  reboot(RB_POWER_OFF);
  return 0;
}
