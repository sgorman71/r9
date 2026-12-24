#include <android/log.h>
#include <atomic>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <fcntl.h>
#include <hardware/audio.h>
#include <hwbinder/Binder.h>
#include <hwbinder/IPCThreadState.h>
#include <hwbinder/ProcessState.h>
#include <unistd.h>
using namespace android;
using namespace android::hardware;

extern "C" void *HIDL_FETCH_IDevicesFactory(const char *);
extern "C" void binderCtor(void *, const void *) asm(
    "_ZN7android8hardware5audio4V6_018BnHwDevicesFactoryC1ERKNS_2spINS2_"
    "15IDevicesFactoryEEE");
static void origin(const void *addr, const char *expected) {
  Dl_info info{};
  if (!dladdr(addr, &info) || !info.dli_fname ||
      !strstr(info.dli_fname, expected))
    _exit(27);
  printf("resolved %s\n", info.dli_fname);
}
int main() {
  if (access("/r9-08-guest", F_OK))
    return 64;
  setbuf(stdout, nullptr);
  origin(reinterpret_cast<void *>(HIDL_FETCH_IDevicesFactory),
         "android.hardware.audio@6.0-impl.so");
  origin(reinterpret_cast<void *>(binderCtor), "android.hardware.audio@6.0.so");
  printf("R9 ARM32 host pid=%d bits=%zu open=%zu write=%zu\n", getpid(),
         sizeof(void *) * 8, offsetof(audio_hw_device, open_output_stream),
         offsetof(audio_stream_out, write));

  __android_log_set_minimum_priority(ANDROID_LOG_VERBOSE);
  __android_log_set_logger([](const __android_log_message *m) {
    printf("LOG %d %s %s\n", m->priority, m->tag ? m->tag : "",
           m->message ? m->message : "");
  });
  if (!access("/probe", F_OK)) {
    const char *file = "/vendor/lib/hw/audio.primary.sdm660.so";
    void *mod = dlopen(file, RTLD_NOW | RTLD_LOCAL);
    if (!mod) {
      printf("dlopen failed %s\n", dlerror());
      return 3;
    }
    auto h = (hw_module_t *)dlsym(mod, "HMI");
    if (!h || !h->methods || !h->methods->open || strcmp(h->id, "audio"))
      return 4;
    origin(reinterpret_cast<void *>(h->methods->open),
           "audio.primary.sdm660.so");
    printf("RTLD_NOW HMI id=%s name=%s version=%u\n", h->id, h->name,
           h->module_api_version);
  }
  auto ps = ProcessState::self();
  void *factory = HIDL_FETCH_IDevicesFactory("default");
  if (!factory)
    return 1;
  // The pinned constructor receives the address of a one-pointer sp.
  // Opaque overallocated storage lives until this test process exits.
  void *binder = ::operator new(4096);
  binderCtor(binder, &factory);
  puts("BnHwDevicesFactory ready");
  IPCThreadState::self()->setTheContextObject(static_cast<BHwBinder *>(binder));
  ps->becomeContextManager();
  close(open("/ready", O_CREAT | O_WRONLY, 0600));
  IPCThreadState::self()->joinThreadPool();
}
