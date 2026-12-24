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
  if (access("/r9-07-guest", F_OK))
    return 64;
  setbuf(stdout, nullptr);
  origin(reinterpret_cast<void *>(HIDL_FETCH_IDevicesFactory),
         "android.hardware.audio@6.0-impl.so");
  origin(reinterpret_cast<void *>(binderCtor), "android.hardware.audio@6.0.so");
  printf("R9 ARM32 host pid=%d bits=%zu open=%zu write=%zu\n", getpid(),
         sizeof(void *) * 8, offsetof(audio_hw_device, open_output_stream),
         offsetof(audio_stream_out, write));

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
