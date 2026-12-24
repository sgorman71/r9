// Guest-only diagnostics. No successful hardware or mixer calls are fabricated.
#include <dlfcn.h>
#include <errno.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/system_properties.h>
#include <unistd.h>
static char keys[256][128], values[256][PROP_VALUE_MAX];
static int count;
__attribute__((constructor)) static void load_props(void) {
  FILE *f = fopen("/audio.props", "r");
  if (!f)
    return;
  char line[256];
  while (fgets(line, sizeof(line), f)) {
    char *eq = strchr(line, '=');
    if (!eq || count == 256)
      _exit(61);
    *eq++ = 0;
    eq[strcspn(eq, "\r\n")] = 0;
    if (strlen(line) >= 128 || strlen(eq) >= PROP_VALUE_MAX)
      _exit(62);
    strcpy(keys[count], line);
    strcpy(values[count++], eq);
  }
  fclose(f);
  printf("TRACE loaded %d property defaults\n", count);
}
static const char *lookup(const char *key) {
  for (int i = count - 1; i >= 0; --i)
    if (!strcmp(key, keys[i]))
      return values[i];
  return NULL;
}
int property_get(const char *key, char *value, const char *fallback) {
  const char *v = lookup(key);
  int n;
  if (v) {
    strcpy(value, v);
    n = strlen(v);
  } else {
    int (*next)(const char *, char *, const char *) =
        dlsym(RTLD_NEXT, "property_get");
    if (!next)
      _exit(63);
    n = next(key, value, fallback);
  }
  printf("PROP %s %s=%s\n", v ? "beta" : "fallback", key, n > 0 ? value : "");
  return n;
}
int8_t property_get_bool(const char *key, int8_t fallback) {
  const char *v = lookup(key);
  int8_t b;
  if (v && (!strcmp(v, "true") || !strcmp(v, "1")))
    b = 1;
  else if (v && (!strcmp(v, "false") || !strcmp(v, "0")))
    b = 0;
  else {
    int8_t (*next)(const char *, int8_t) =
        dlsym(RTLD_NEXT, "property_get_bool");
    if (!next)
      _exit(64);
    b = next(key, fallback);
  }
  printf("BOOL %s %s=%d\n", v ? "beta" : "fallback", key, b);
  return b;
}
int32_t property_get_int32(const char *key, int32_t fallback) {
  const char *v = lookup(key);
  int32_t a;
  if (v)
    a = strtol(v, NULL, 0);
  else {
    int32_t (*next)(const char *, int32_t) =
        dlsym(RTLD_NEXT, "property_get_int32");
    if (!next)
      _exit(65);
    a = next(key, fallback);
  }
  printf("INT %s %s=%d\n", v ? "beta" : "fallback", key, a);
  return a;
}
static _Atomic unsigned hits[32];
int __open_2(const char *path, int flags) {
  int (*next)(const char *, int) = dlsym(RTLD_NEXT, "__open_2");
  if (!next)
    _exit(66);
  int fd = next(path, flags), saved = errno;
  unsigned card;
  if (sscanf(path, "/dev/snd/controlC%u", &card) == 1 && card < 32) {
    unsigned i = ++hits[card];
    if (i == 1 || i % 40 == 0)
      printf("ALSA %s n=%u fd=%d errno=%d\n", path, i, fd, fd < 0 ? saved : 0);
  } else if (!strncmp(path, "/dev/snd/", 9))
    printf("ALSA %s fd=%d\n", path, fd);
  errno = saved;
  return fd;
}
void *dlopen(const char *name, int mode) {
  void *(*next)(const char *, int) = dlsym(RTLD_NEXT, "dlopen");
  if (!next)
    _exit(67);
  void *h = next(name, mode);
  int saved = errno;
  static _Atomic unsigned n;
  if (++n <= 70)
    printf("DLOPEN %s %s\n", name ? name : "self", h ? "loaded" : "failed");
  errno = saved;
  return h;
}
