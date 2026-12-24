#define _GNU_SOURCE
#include <errno.h>
#include <sound/asound.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#define INTERVAL(p, k)                                                         \
  ((p)->intervals[SNDRV_PCM_HW_PARAM_##k - SNDRV_PCM_HW_PARAM_FIRST_INTERVAL])
static unsigned packets, rate;
static int invalid(void) {
  puts("PCM invalid");
  errno = EINVAL;
  return -1;
}
int pcm_model(unsigned req, void *arg) {
  switch (req) {
  case SNDRV_PCM_IOCTL_INFO: {
    struct snd_pcm_info *i = arg;
    memset(i, 0, sizeof(*i));
    i->device = 13;
    i->subdevices_count = 1;
    return 0;
  }
  case SNDRV_PCM_IOCTL_HW_PARAMS: {
    struct snd_pcm_hw_params *p = arg;
    printf("PCM params channels=%u rate=%u formatMask=%x period=%u count=%u\n",
           INTERVAL(p, CHANNELS).min, INTERVAL(p, RATE).min,
           p->masks[SNDRV_PCM_HW_PARAM_FORMAT].bits[0],
           INTERVAL(p, PERIOD_SIZE).min, INTERVAL(p, PERIODS).min);
    rate = INTERVAL(p, RATE).min;
    if (INTERVAL(p, CHANNELS).min != 4 || INTERVAL(p, CHANNELS).max != 4 ||
        INTERVAL(p, RATE).max != rate ||
        p->masks[SNDRV_PCM_HW_PARAM_FORMAT].bits[0] !=
            (1u << SNDRV_PCM_FORMAT_S16_LE) ||
        INTERVAL(p, PERIOD_SIZE).min != 1920 || INTERVAL(p, PERIODS).min != 2)
      return invalid();
    INTERVAL(p, PERIOD_SIZE).integer = INTERVAL(p, PERIODS).integer = 1;
    INTERVAL(p, PERIOD_SIZE).max = INTERVAL(p, PERIOD_SIZE).min;
    return 0;
  }
  case SNDRV_PCM_IOCTL_TTSTAMP:
  case SNDRV_PCM_IOCTL_SW_PARAMS:
  case SNDRV_PCM_IOCTL_PREPARE:
  case SNDRV_PCM_IOCTL_DROP:
    printf("PCM state %x\n", req);
    return 0;
  case SNDRV_PCM_IOCTL_SYNC_PTR:
    ((struct snd_pcm_sync_ptr *)arg)->s.status.state = SNDRV_PCM_STATE_PREPARED;
    return 0;
  case SNDRV_PCM_IOCTL_WRITEI_FRAMES: {
    struct snd_xferi *w = arg;
    const uint8_t *buf = w->buf;
    printf("PCM frames=%lu\n",w->frames);
    if (!buf)
      return invalid();
    if (w->frames == 7680) {
      unsigned nz = 0;
      for (unsigned i = 0; i < 7680 * 8; i++)
        nz += buf[i] != 0;
      printf("PCM prefix frames=7680 nonzero=%u\n", nz);
    } else {
      if (w->frames != 512 || packets >= 96)
        return invalid();
      unsigned epoch = packets / 32 + 1, base = (packets % 32) * 1024, errors = 0;
      if (rate != (epoch == 2 ? 96000 : 44100))
        return invalid();
      for (unsigned i = 0; i < 1024; i++) {
        uint32_t raw;
        memcpy(&raw, buf + 4 * i, 4);
        int32_t x =
            (int32_t)((3907u * epoch + 104729u * (base + i)) & 0xffffff) -
            8388608;
        if (raw != (uint32_t)(x * 256))
          errors++;
      }
      printf("PCM verify packet=%u rate=%u samples=1024 mismatches=%u\n",
             ++packets, rate, errors);
      if (errors)
        return invalid();
    }
    w->result = w->frames;
    return 0;
  }
  default:
    printf("PCM unknown %x\n", req);
    errno = ENOTTY;
    return -1;
  }
}
