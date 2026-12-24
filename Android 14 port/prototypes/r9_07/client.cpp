#include <cstdio>
#include <fcntl.h>
#include <fmq/EventFlag.h>
#include <fmq/MessageQueue.h>
#include <hidl/HidlBinderSupport.h>
#include <hwbinder/IPCThreadState.h>
#include <hwbinder/ProcessState.h>
#include <unistd.h>
using namespace android;
using namespace android::hardware;
#define CHECK6(x)                                                              \
  do {                                                                         \
    if (!(x)) {                                                                \
      printf("FAIL line %d %s\n", __LINE__, #x);                               \
      _exit(2);                                                                \
    }                                                                          \
  } while (0)
#define OK6(x) CHECK6((x) == 0)
#include <atomic>
#include <cstring>
#include <dirent.h>
#include <memory>
#include <thread>
constexpr char DEVICE[] = "android.hardware.audio@6.0::IDevice",
               STREAM[] = "android.hardware.audio@6.0::IStream",
               OUT[] = "android.hardware.audio@6.0::IStreamOut";
struct Fixture {
  int handle, flags;
  uint8_t addr[48], bus[32], sub[32], config[88];
  unsigned n;
  uint8_t tracks[24];
};
static const Fixture cases[] = {
#include "fixtures.inc"
};
struct Address {
  uint8_t head[16];
  hidl_string bus, sub;
};
struct Track {
  int usage;
  unsigned content;
  float gain;
};
struct Reply {
  int result, cmd;
  uint64_t bytes, sec, nsec;
};
struct Info {
  int64_t pid, tid;
};
static_assert(sizeof(Address) == 48 && sizeof(Track) == 12 &&
              sizeof(Reply) == 32);
template <class T> using Q = MessageQueue<T, kSynchronizedReadWrite>;
template <class T> size_t put(Parcel &p, const T &value) {
  size_t h;
  OK6(p.writeBuffer(&value, sizeof(T), &h));
  return h;
}
template <class T> const T &get(const Parcel &p, size_t &h) {
  const void *v;
  OK6(p.readBuffer(sizeof(T), &h, &v));
  return *static_cast<const T *>(v);
}
void result(Parcel &p, int rc) {
  OK6(writeToParcel(Status::ok(), &p));
  OK6(p.writeInt32(rc));
}
int call(sp<IBinder> b, int id, Parcel &p, Parcel &r) {
  OK6(b->transact(id, p, &r));
  Status s;
  OK6(readFromParcel(&s, r));
  CHECK6(s.isOk());
  int rc;
  OK6(r.readInt32(&rc));
  return rc;
}
template <class T> void sendQ(Parcel &p, Q<T> &q) {
  auto &d = *q.getDesc();
  size_t h = put(p, d);
  OK6(writeEmbeddedToParcel(d, &p, h, 0));
}
template <class T> std::unique_ptr<Q<T>> recvQ(const Parcel &p, size_t count) {
  using D = typename Q<T>::Descriptor;
  size_t h;
  auto &d = get<D>(p, h);
  OK6(readEmbeddedFromParcel(const_cast<D &>(d), p, h, 0));
  CHECK6(d.handle() && d.handle()->numFds == 1);
  auto q = std::make_unique<Q<T>>(d, false);
  CHECK6(q->isValid() && q->getQuantumCount() == count);
  CHECK6(q->getDesc()->handle()->data[0] != d.handle()->data[0]);
  return q;
}
struct Pipes {
  std::unique_ptr<Q<int>> cmd;
  std::unique_ptr<Q<uint8_t>> data;
  std::unique_ptr<Q<Reply>> status;
  EventFlag *ef = nullptr;
  void init() {
    CHECK6(cmd->isValid() && data->isValid() && status->isValid());
    OK6(EventFlag::createEventFlag(data->getEventFlagWord(), &ef));
  }
  ~Pipes() {
    if (ef)
      OK6(EventFlag::deleteEventFlag(&ef));
  }
  void wait(uint32_t mask) {
    uint32_t state = 0;
    OK6(ef->wait(mask, &state, 5000000000LL, true));
    CHECK6(state & mask);
  }
};

// Signed 24-bit numeric test vectors, normalized into float32 stereo frames.
float sample(unsigned epoch, unsigned position) {
  uint32_t v = (epoch * 3907u + position * 104729u) & 0xffffff;
  return (int(v) - 8388608) / 8388608.0f;
}
int descriptors() {
  DIR *d = opendir("/proc/self/fd");
  CHECK6(d);
  int n = 0;
  while (auto e = readdir(d))
    if (e->d_name[0] != '.')
      ++n;
  closedir(d);
  return n - 1;
}
constexpr unsigned cycles = 25, writes = 100;
sp<IBinder> openStream(sp<IBinder> remote, const Fixture &f) {
  Parcel p, r;
  OK6(p.writeInterfaceToken(DEVICE));
  OK6(p.writeInt32(f.handle));
  Address a;
  memcpy(a.head, f.addr, 16);
  a.bus = reinterpret_cast<const char *>(f.bus);
  a.sub = reinterpret_cast<const char *>(f.sub);
  size_t h = put(p, a);
  OK6(writeEmbeddedToParcel(a.bus, &p, h, 16));
  OK6(writeEmbeddedToParcel(a.sub, &p, h, 32));
  put(p, f.config);
  OK6(p.writeInt32(f.flags));
  hidl_vec<Track> m;
  m.resize(f.n);
  if (f.n)
    memcpy(m.data(), f.tracks, f.n * 12);
  h = put(p, m);
  size_t child;
  OK6(writeEmbeddedToParcel(m, &p, h, 0, &child));
  OK6(call(remote, 17, p, r));
  sp<IBinder> s;
  OK6(r.readStrongBinder(&s));
  CHECK6(s && s->remoteBinder());
  CHECK6(!memcmp(get<uint8_t[88]>(r, h), f.config, 88));
  return s;
}
void prepare(sp<IBinder> s, Pipes &q) {
  Parcel p, r;
  OK6(p.writeInterfaceToken(OUT));
  OK6(p.writeUint32(1));
  OK6(p.writeUint32(4096));
  OK6(call(s, 30, p, r));
  q.cmd = recvQ<int>(r, 1);
  q.data = recvQ<uint8_t>(r, 4096);
  q.status = recvQ<Reply>(r, 1);
  q.init();
  size_t h;
  auto &i = get<Info>(r, h);
  CHECK6(i.pid != getpid() && i.tid != i.pid && i.tid > 0);
  static bool first = true;
  if (first)
    printf("prepare server=%lld worker=%lld\n", (long long)i.pid,
           (long long)i.tid);
  first = false;
}
int control(sp<IBinder> s, int id) {
  Parcel p, r;
  OK6(p.writeInterfaceToken(STREAM));
  return call(s, id, p, r);
}
int main() {
  setbuf(stdout, nullptr);
  printf("API 34 ARM64 client pid=%d bits=%zu\n", getpid(), 8 * sizeof(void *));
  auto remote = ProcessState::self()->getContextObject(nullptr);
  CHECK6(remote && remote->remoteBinder());
  for (unsigned epoch = 1; epoch <= 2; epoch++) {
    auto f = cases[0];
    unsigned rate = epoch == 1 ? 44100 : 96000;
    memcpy(f.config, &rate, 4);
    auto s = openStream(remote, f);
    puts("open OK");
    Pipes q;
    prepare(s, q);
    unsigned pos = 0;
    for (unsigned j = 0; j < 10; j++) {
      float data[1024];
      size_t n = 4096 - 8 * j;
      for (unsigned i = 0; i < n / 4; i++)
        data[i] = sample(epoch, pos + i);
      int cmd = 0;
      CHECK6(q.cmd->write(&cmd) &&
             q.data->write(reinterpret_cast<uint8_t *>(data), n));
      OK6(q.ef->wake(1));
      q.wait(2);
      Reply r;
      CHECK6(q.status->read(&r) && !r.result && !r.cmd && r.bytes == n);
      pos += r.bytes / 4;
      if (j == 4)
        OK6(control(s, 16));
    }
    OK6(control(s, 26));
    CHECK6(control(s, 26) == 3);
    printf("PASS rate=%u bytes=%u\n", rate, pos * 4);
  }
  return 0;
}
