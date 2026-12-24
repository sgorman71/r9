#define _GNU_SOURCE
#include <errno.h>
#include <sound/asound.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#define INTERVAL(p, k)                                                         \
  ((p)->intervals[SNDRV_PCM_HW_PARAM_##k - SNDRV_PCM_HW_PARAM_FIRST_INTERVAL])
int feedback(unsigned dev, unsigned req, void *arg) {
  switch (req) {
  case SNDRV_PCM_IOCTL_INFO: {
    struct snd_pcm_info *i = arg;
    memset(i, 0, sizeof(*i));
    i->device = dev;
    i->stream = !!dev;
    i->subdevices_count = 1;
    return 0;
  }
  case SNDRV_PCM_IOCTL_HW_PARAMS: {
    struct snd_pcm_hw_params *p = arg;
    if (INTERVAL(p, CHANNELS).min != (dev ? 2 : 8) ||
        INTERVAL(p, RATE).min != 48000 ||
        p->masks[SNDRV_PCM_HW_PARAM_FORMAT].bits[0] != (dev ? 4 : 0x400) ||
        INTERVAL(p, PERIOD_SIZE).min != 320 || INTERVAL(p, PERIODS).min != 4) {
      puts("SPK invalid");
      errno = EINVAL;
      return -1;
    }
    printf("SPK dev=%u channels=%u rate=%u format=%x period=%u count=%u\n", dev,
           INTERVAL(p, CHANNELS).min, INTERVAL(p, RATE).min,
           p->masks[SNDRV_PCM_HW_PARAM_FORMAT].bits[0],
           INTERVAL(p, PERIOD_SIZE).min, INTERVAL(p, PERIODS).min);
    INTERVAL(p, PERIOD_SIZE).integer = INTERVAL(p, PERIODS).integer = 1;
    INTERVAL(p, PERIOD_SIZE).max = INTERVAL(p, PERIOD_SIZE).min;
    return 0;
  }
  case SNDRV_PCM_IOCTL_TTSTAMP:
  case SNDRV_PCM_IOCTL_SW_PARAMS:
  case SNDRV_PCM_IOCTL_PREPARE:
  case SNDRV_PCM_IOCTL_START:
  case SNDRV_PCM_IOCTL_DROP:
    printf("SPK state dev=%u req=%x\n", dev, req);
    return 0;
  case SNDRV_PCM_IOCTL_SYNC_PTR:
    ((struct snd_pcm_sync_ptr *)arg)->s.status.state = SNDRV_PCM_STATE_PREPARED;
    return 0;
  default:
    printf("SPK unknown %x\n", req);
    errno = ENOTTY;
    return -1;
  }
}

// Only the throwaway guest has this file. Observe the beta calibration
// worker's exit. Do not change its return value or skip any joins.
#include <dlfcn.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdlib.h>
#include <unistd.h>
typedef void *(*worker)(void *);
struct launch {
  worker run;
  void *arg;
};
static void signal_done(void *unused) {
  puts("SPK calibration worker exiting");
  int fd = open("/worker-done", O_CREAT | O_WRONLY, 0600);
  if (fd >= 0)
    close(fd);
}
static void *observe(void *p) {
  struct launch job = *(struct launch *)p;
  free(p);
  void *result;
  pthread_cleanup_push(signal_done, NULL);
  result = job.run(job.arg);
  pthread_cleanup_pop(1);
  return result;
}
int pthread_create(pthread_t *id, const pthread_attr_t *attr, worker run,
                   void *arg) {
  int (*real)(pthread_t *, const pthread_attr_t *, worker, void *) =
      dlsym(RTLD_NEXT, "pthread_create");
  Dl_info d = {0};
  void *a = __builtin_return_address(0);
  if (!dladdr(a, &d) || !strstr(d.dli_fname, "libcirrusspkrprot.so"))
    return real(id, attr, run, arg);
  unsigned off = ((unsigned)((char *)a - (char *)d.dli_fbase)) & ~1u;
  struct launch *p = NULL;
  if (off == 0x2426) {
    p = malloc(sizeof *p);
    if (!p)
      return EAGAIN;
    *p = (struct launch){run, arg};
    run = observe;
    arg = p;
  }
  int rc = real(id, attr, run, arg);
  if (rc)
    free(p);
  printf("SPK create caller=%x rc=%d\n", off, rc);
  return rc;
}
