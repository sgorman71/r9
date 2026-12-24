// Diagnostic build only. The name is a hypothesis from the binary, not a device
// observation.
#include <dlfcn.h>
#include <stdatomic.h>
#include <stdio.h>
#include <unistd.h>
static void *tiny(const char *symbol) {
  void *h = dlopen("libtinyalsa.so", RTLD_NOW | RTLD_NOLOAD);
  if (!h)
    _exit(70);
  void *fn = dlsym(h, symbol);
  if (!fn)
    _exit(71);
  dlclose(h);
  return fn;
}
const char *mixer_get_name(void *mixer) {
  static _Atomic int once;
  const char *(*real)(void *) = tiny("mixer_get_name");
  const char *original = real(mixer);
  if (!once++)
    printf("MODEL card name %s -> sdm660-tavil-snd-card\n", original);
  return "sdm660-tavil-snd-card";
}
