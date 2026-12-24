#define _GNU_SOURCE
// Only the disposable R9-09 guest loads this adapter. Keep the real tinyalsa.
#include <dlfcn.h>
#include <errno.h>
#include <sound/asound.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>
static void copystr(void *dest, size_t n, const char *text) {
  snprintf(dest, n, "%s", text);
}
#define COPY(dst, text) copystr(dst, sizeof(dst), text)
static int fail(int err) {
  errno = err;
  return -1;
}
static const char *names[] = {"CVD Version", "App Type Config",
                              "AudStr 0 ChMixer Weight Ch 1"};
static unsigned ncontrols = 1;
static void setid(struct snd_ctl_elem_id *id, unsigned n) {
  memset(id, 0, sizeof(*id));
  id->numid = n;
  id->iface = SNDRV_CTL_ELEM_IFACE_MIXER;
  COPY(id->name, names[n - 1]);
}
static int ctl(unsigned req, void *arg) {
  switch (req) {
  case SNDRV_CTL_IOCTL_CARD_INFO: {
    struct snd_ctl_card_info *c = arg;
    memset(c, 0, sizeof(*c));
    COPY(c->id, "R9Guest");
    COPY(c->name, "sdm660-tavil-snd-card");
    COPY(c->driver, "R9Model");
    COPY(c->longname, "R9 guest synthetic card");
    puts("MODEL card sdm660-tavil-snd-card");
    return 0;
  }
  case SNDRV_CTL_IOCTL_ELEM_LIST: {
    struct snd_ctl_elem_list *l = arg;
    l->count = ncontrols;
    l->used = 0;
    for (unsigned k = 0; k < l->space && l->offset + k < ncontrols; k++) {
      setid(&l->pids[k], l->offset + k + 1);
      l->used++;
    }
    return 0;
  }
  case SNDRV_CTL_IOCTL_ELEM_INFO: {
    struct snd_ctl_elem_info *e = arg;
    unsigned id = e->id.numid;
    if (!id || id > ncontrols)
      return fail(ENOENT);
    memset(e, 0, sizeof(*e));
    setid(&e->id, id);
    e->type = SNDRV_CTL_ELEM_TYPE_BYTES;
    e->count = 100;
    e->access = SNDRV_CTL_ELEM_ACCESS_READ;
    return 0;
  }
  case SNDRV_CTL_IOCTL_ELEM_READ: {
    struct snd_ctl_elem_value *v = arg;
    if (v->id.numid != 1)
      return fail(ENOENT);
    memset(v->value.bytes.data, 0, 100);
    memcpy(v->value.bytes.data, "2.1", 3);
    puts("MODEL CVD Version read 2.1");
    return 0;
  }
  default:
    printf("MODEL unknown mixer ioctl %#x\n", req);
    return fail(ENOTTY);
  }
}
int ioctl(int fd, int request, ...) {
  va_list args;
  va_start(args, request);
  void *arg = va_arg(args, void *);
  va_end(args);
  char path[64], target[128];
  snprintf(path, sizeof path, "/proc/self/fd/%d", fd);
  ssize_t n = readlink(path, target, sizeof(target) - 1);
  if (n > 0) {
    target[n] = 0;
    extern int calibration(unsigned, const void *);
    if (!strcmp(target, "/dev/msm_audio_cal"))
      return calibration(request, arg);
    if (!strcmp(target, "/dev/snd/controlC0"))
      return ctl(request, arg);
  }
  int (*next)(int, int, ...) = dlsym(RTLD_NEXT, "ioctl");
  return next(fd, request, arg);
}
FILE *fopen(const char *path, const char *mode) {
  FILE *(*next)(const char *, const char *) = dlsym(RTLD_NEXT, "fopen");
  if (!strcmp(path, "/sys/devices/soc0/hw_platform") ||
      !strcmp(path, "/sys/devices/system/soc/soc0/hw_platform")) {
    printf("MODEL %s -> MTP\n", path);
    return next("/platform", mode);
  }
  return next(path, mode);
}
#include <pthread.h>
int pthread_join(pthread_t t, void **out) {
  int (*real)(pthread_t, void **) = dlsym(RTLD_NEXT, "pthread_join");
  Dl_info d = {0};
  void *a = __builtin_return_address(0);
  if (dladdr(a, &d))
    printf("MODEL join valid_id=%d caller=%s+%#x\n", !!t, d.dli_fname,
           (unsigned)((char *)a - (char *)d.dli_fbase));
  return real(t, out);
}
