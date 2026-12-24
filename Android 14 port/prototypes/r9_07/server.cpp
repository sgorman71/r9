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
// Complete-object constructors from the hash-pinned R9 firmware.
extern "C" void deviceCtor(void *, audio_hw_device *) asm(
    "_ZN7android8hardware5audio4V6_014implementation6DeviceC1EP15audio_hw_"
    "device");
extern "C" void binderCtor(void *, const void *) asm(
    "_ZN7android8hardware5audio4V6_010BnHwDeviceC1ERKNS_2spINS2_7IDeviceEEE");
static audio_hw_device dev{};
static audio_stream_out sink{};
static unsigned epoch;
static std::atomic<unsigned> pos, calls;
static std::atomic<bool> standby;
static_assert(sizeof(audio_config::frame_count) == 4);
static_assert(offsetof(audio_hw_device, open_output_stream) == 108);
static_assert(offsetof(audio_stream_out, write) == 64);
static void origin(const void *addr, const char *expected) {
  Dl_info info{};
  if (!dladdr(addr, &info) || !info.dli_fname ||
      !strstr(info.dli_fname, expected))
    _exit(27);
  printf("resolved %s\n", info.dli_fname);
}
static ssize_t writePCM(audio_stream_out *, const void *b, size_t n) {
  if (!pos && (epoch == 1 || epoch == 21))
    origin(__builtin_return_address(0), "android.hardware.audio@6.0-impl.so");
  if (epoch == 708)
    _exit(42);
  unsigned j = calls++;
  if (epoch == 1 && j == 49) {
    close(open("/writing", O_CREAT | O_WRONLY, 0600));
    for (int k = 0; k < 3000 && !standby; k++)
      usleep(1000);
    if (!standby)
      _exit(22);
    puts("PASS standby during write");
  }
  if (j == 50 && !standby)
    _exit(23);
  if (!n || n % 8 || n > 4096)
    _exit(24);
  if (!pos)
    printf("write tid=%d size=%zu\n", gettid(), n);
  for (unsigned i = 0; i < n / 4; i++) {
    float v;
    memcpy(&v, (const char *)b + 4 * i, 4);
    int val = int((epoch * 3907u + (pos + i) * 104729u) & 0xffffff) - 8388608;
    if (v != val / 8388608.0f) {
      printf("PCM mismatch %u\n", pos + i);
      _exit(10);
    }
  }
  if (j == 17)
    n /= 2;
  pos += n / 4;
  return n;
}
int main() {
  if (access("/r9-07-guest", F_OK))
    return 64;
  setbuf(stdout, nullptr);
  origin(reinterpret_cast<void *>(deviceCtor),
         "android.hardware.audio@6.0-impl.so");
  origin(reinterpret_cast<void *>(binderCtor), "android.hardware.audio@6.0.so");
  printf("R9 ARM32 host pid=%d bits=%zu open=%zu write=%zu\n", getpid(),
         sizeof(void *) * 8, offsetof(audio_hw_device, open_output_stream),
         offsetof(audio_stream_out, write));
  dev.common.version = AUDIO_DEVICE_API_VERSION_3_0;
  dev.common.close = [](hw_device_t *) { return 0; };
  dev.open_output_stream = [](audio_hw_device *, audio_io_handle_t h,
                              audio_devices_t d, audio_output_flags_t flags,
                              audio_config *c, audio_stream_out **out,
                              const char *addr) {
    printf("handle=%d flags=%u address=%s frames=%u\n", h, flags, addr,
           c->frame_count);
    printf("sink open caller=%d rate=%u mask=%u format=%u device=%u\n",
           IPCThreadState::self()->getCallingPid(), c->sample_rate,
           c->channel_mask, c->format, d);
    if (h >= 1001 && (d != 2 || c->sample_rate != ((h % 2) ? 44100u : 96000u) ||
                      c->channel_mask != 3 || c->format != 5))
      _exit(26);
    if (h == 707)
      return -EINVAL;
    epoch = h >= 1001 ? unsigned(h - 1000) : unsigned(h);
    calls = 0;
    standby = false;
    pos = 0;
    *out = &sink;
    return 0;
  };
  dev.close_output_stream = [](audio_hw_device *, audio_stream_out *) {
    if (epoch >= 1 && epoch <= 21 && calls &&
        (calls != 100 || pos != 53550 || !standby))
      _exit(25);
    printf("sink close samples=%u\n", pos.load());
  };
  sink.common.standby = [](audio_stream *) {
    standby = true;
    puts("sink standby");
    return 0;
  };
  sink.write = writePCM;
  sink.update_source_metadata = [](audio_stream_out *,
                                   const source_metadata *m) {
    printf("metadata %zu\n", m->track_count);
  };
  auto ps = ProcessState::self();
  // These opaque, overallocated objects live for the life of this guest host.
  // C1 receives a pointer to the one-pointer sp<IDevice> representation.
  // Only use with the pinned ARM32 libraries and their matching layouts.
  void *device = ::operator new(4096);
  deviceCtor(device, &dev);
  puts("Device ready");
  void *binder = ::operator new(4096);
  binderCtor(binder, &device);
  puts("BnHwDevice ready");
  IPCThreadState::self()->setTheContextObject(static_cast<BHwBinder *>(binder));
  ps->becomeContextManager();
  close(open("/ready", O_CREAT | O_WRONLY, 0600));
  IPCThreadState::self()->joinThreadPool();
}
