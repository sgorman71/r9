#include <atomic>
#include <cstdio>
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
static unsigned epoch, pos;
static ssize_t writePCM(audio_stream_out *, const void *b, size_t n) {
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
  pos += n / 4;
  return n;
}
int main() {
  setbuf(stdout, nullptr);
  printf("R9 ARM32 host pid=%d bits=%zu open=%zu write=%zu\n", getpid(),
         sizeof(void *) * 8, offsetof(audio_hw_device, open_output_stream),
         offsetof(audio_stream_out, write));
  dev.common.version = AUDIO_DEVICE_API_VERSION_3_0;
  dev.common.close = [](hw_device_t *) { return 0; };
  dev.open_output_stream = [](audio_hw_device *, audio_io_handle_t h,
                              audio_devices_t d, audio_output_flags_t flags,
                              audio_config *c, audio_stream_out **out,
                              const char *) {
    printf("sink open caller=%d rate=%u mask=%u format=%u device=%u\n",
           IPCThreadState::self()->getCallingPid(), c->sample_rate,
           c->channel_mask, c->format, d);
    epoch++;
    pos = 0;
    *out = &sink;
    return 0;
  };
  dev.close_output_stream = [](audio_hw_device *, audio_stream_out *) {
    printf("sink close samples=%u\n", pos);
  };
  sink.common.standby = [](audio_stream *) {
    puts("sink standby");
    return 0;
  };
  sink.write = writePCM;
  sink.update_source_metadata = [](audio_stream_out *,
                                   const source_metadata *m) {
    printf("metadata %zu\n", m->track_count);
  };
  auto ps = ProcessState::self();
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
