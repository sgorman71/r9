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
    setenv("LD_LIBRARY_PATH",
           mode[0] == 's' ? "/system/lib:/vendor/lib:/vendor/lib/soundfx"
                          : "/system/lib64",
           1);
    if (mode[0] == 's' && !access("/trace.so", F_OK))
      setenv("LD_PRELOAD", "/trace.so", 1);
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
  puts("R9-08 guest");
  close(open("/r9-08-guest", O_CREAT | O_WRONLY, 0600));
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
  if (!access("/usb-test", F_OK)) {
    const char *node = "/sys/class/sound/controlC0/dev";
    for (int i = 0; i < 400 && access(node, F_OK); i++)
      usleep(10000);
    FILE *c = fopen(node, "r");
    int ma, mi;
    if (!c || fscanf(c, "%d:%d", &ma, &mi) != 2) {
      puts("control device absent");
      reboot(RB_POWER_OFF);
      return 1;
    }
    fclose(c);
    mkdir("/dev/snd", 0755);
    mknod("/dev/snd/controlC0", S_IFCHR | 0600, makedev(ma, mi));
    printf("guest controlC0 %d:%d\n", ma, mi);
    c = fopen("/proc/asound/cards", "r");
    char line[256];
    if (c) {
      while (fgets(line, sizeof line, c))
        printf("guest card %s", line);
      fclose(c);
    }
  }
  pid_t server = start("server");
  int status = 1, ss = 1;
  if (server <= 0)
    goto done;
  for (int i = 0; i < 500 && access("/ready", F_OK); i++)
    usleep(10000);
  if (access("/ready", F_OK))
    goto done;
  pid_t client = start("client");
  if (client <= 0)
    goto done;
  for (int i = 0; i < 4500; i++) {
    if (waitpid(client, &status, WNOHANG) == client) {
      printf("client wait status=%d\n", status);
      break;
    }
    if (waitpid(server, &ss, WNOHANG) == server) {
      printf("server exited status=%d\n", ss);
      goto done;
    }
    usleep(10000);
  }
  if (status == 1)
    puts("client timeout");
  // Give destruction of the remote device time to release server-side
  // resources.
  usleep(700000);
  if (waitpid(server, &ss, WNOHANG) == server) {
    printf("server exited after client status=%d\n", ss);
    goto done;
  }
  kill(server, SIGTERM);
  waitpid(server, &ss, 0);
done:
  printf("finished client=%d host=%d\n", status, ss);
  reboot(RB_POWER_OFF);
  return 0;
}
