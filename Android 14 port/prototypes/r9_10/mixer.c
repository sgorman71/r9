#define _GNU_SOURCE
// Only the disposable R9-10 guest loads this adapter. Keep the real tinyalsa.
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
static const char *names[] = {"CVD Version",
                              "App Type Config",
                              "AudStr 0 ChMixer Weight Ch 1",
                              "Audio Stream Capture 40 App Type Cfg",
                              "Audio Stream 0 App Type Cfg",
                              "Audio Stream 13 App Type Cfg",
                              "Playback Channel Map13",
                              "PRIM_MI2S_RX SampleRate",
                              "PRIM_MI2S_RX Format",
                              "PRIM_MI2S_RX Channels"};
static const unsigned counts[] = {100, 128, 8, 3, 3, 3, 8, 1, 1, 1};
#include <pthread.h>
static pthread_mutex_t mixer_lock = PTHREAD_MUTEX_INITIALIZER;
static long values[10][128];
static unsigned ncontrols = sizeof(names) / sizeof(*names);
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
    COPY(c->name, "sdm660-snd-card");
    COPY(c->driver, "R9Model");
    COPY(c->longname, "R9 guest synthetic card");
    puts("MODEL card sdm660-snd-card");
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
    e->count = counts[id - 1];
    e->access = SNDRV_CTL_ELEM_ACCESS_READ;
    if (id > 1) {
      e->type = SNDRV_CTL_ELEM_TYPE_INTEGER;
      e->access |= SNDRV_CTL_ELEM_ACCESS_WRITE;
      e->value.integer.min = -2147483647;
      e->value.integer.max = 2147483647;
    }
    return 0;
  }
  case SNDRV_CTL_IOCTL_ELEM_WRITE:
  case SNDRV_CTL_IOCTL_ELEM_READ: {
    struct snd_ctl_elem_value *v = arg;
    unsigned i = v->id.numid - 1;
    if (i >= ncontrols)
      return fail(ENOENT);
    if (i) {
      pthread_mutex_lock(&mixer_lock);
      long *data = v->value.integer.value;
      if (req == SNDRV_CTL_IOCTL_ELEM_WRITE) {
        memcpy(values[i], data, counts[i] * sizeof(long));
        printf("MODEL mixer %s first=%ld\n", names[i], data[0]);
      } else
        memcpy(data, values[i], counts[i] * sizeof(long));
      pthread_mutex_unlock(&mixer_lock);
      return 0;
    }
    if (req == SNDRV_CTL_IOCTL_ELEM_WRITE)
      return fail(EACCES);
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
    extern int feedback(unsigned, unsigned, void *);
    if (!strcmp(target, "/dev/snd/pcmC0D40c"))
      return feedback(40, request, arg);
    if (!strcmp(target, "/dev/snd/pcmC0D0p"))
      return feedback(0, request, arg);
    extern int pcm_model(unsigned, void *);
    if (!strcmp(target, "/dev/snd/pcmC0D13p"))
      return pcm_model(request, arg);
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
  int rc = real(t, out);
  if (d.dli_fname && strstr(d.dli_fname, "cirrus"))
    printf("SPK join valid=%d rc=%d\n", !!t, rc);
  return rc;
}
// ARM32 nontrivial sp<IPower> return uses a hidden pointer. The guest
// has no HIDL service manager. Report absence of this optional service.
void _ZN7android8hardware5power4V1_26IPower10getServiceERKNSt3__112basic_stringIcNS4_11char_traitsIcEENS4_9allocatorIcEEEEb(
    void **out, const void *name, int stub) {
  puts("MODEL IPower unavailable");
  *out = NULL;
}
#include <sys/mman.h>
void *mmap(void *a, size_t size, int prot, int flags, int fd, off_t off) {
  void *(*real)(void *, size_t, int, int, int, off_t) =
      dlsym(RTLD_NEXT, "mmap");
  if (fd >= 0 && ((unsigned)off == SNDRV_PCM_MMAP_OFFSET_STATUS ||
                  (unsigned)off == SNDRV_PCM_MMAP_OFFSET_CONTROL)) {
    errno = ENODEV;
    return MAP_FAILED;
  }
  return real(a, size, prot, flags, fd, off);
}
