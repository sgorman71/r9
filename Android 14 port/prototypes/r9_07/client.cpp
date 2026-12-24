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
#define CHECK7(x)                                                              \
  do {                                                                         \
    if (!(x)) {                                                                \
      printf("FAIL line %d %s\n", __LINE__, #x);                               \
      _exit(2);                                                                \
    }                                                                          \
  } while (0)
#define OK7(x) CHECK7((x) == 0)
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
  OK7(p.writeBuffer(&value, sizeof(T), &h));
  return h;
}
template <class T> const T &get(const Parcel &p, size_t &h) {
  const void *v;
  OK7(p.readBuffer(sizeof(T), &h, &v));
  return *static_cast<const T *>(v);
}
int call(sp<IBinder> b, int id, Parcel &p, Parcel &r) {
  OK7(b->transact(id, p, &r));
  Status s;
  OK7(readFromParcel(&s, r));
  CHECK7(s.isOk());
  int rc;
  OK7(r.readInt32(&rc));
  return rc;
}
template <class T> std::unique_ptr<Q<T>> recvQ(const Parcel &p, size_t count) {
  using D = typename Q<T>::Descriptor;
  size_t h;
  auto &d = get<D>(p, h);
  OK7(readEmbeddedFromParcel(const_cast<D &>(d), p, h, 0));
  CHECK7(d.handle() && d.handle()->numFds == 1);
  auto q = std::make_unique<Q<T>>(d, false);
  CHECK7(q->isValid() && q->getQuantumCount() == count);
  CHECK7(q->getDesc()->handle()->data[0] != d.handle()->data[0]);
  return q;
}
struct Pipes {
  std::unique_ptr<Q<int>> cmd;
  std::unique_ptr<Q<uint8_t>> data;
  std::unique_ptr<Q<Reply>> status;
  EventFlag *ef = nullptr;
  void init() {
    CHECK7(cmd->isValid() && data->isValid() && status->isValid());
    OK7(EventFlag::createEventFlag(data->getEventFlagWord(), &ef));
  }
  ~Pipes() {
    if (ef)
      OK7(EventFlag::deleteEventFlag(&ef));
  }
  void wait(uint32_t mask) {
    uint32_t state = 0;
    OK7(ef->wait(mask, &state, 5000000000LL, true));
    CHECK7(state & mask);
  }
};

// Signed 24-bit numeric test vectors, normalized into float32 stereo frames.
float sample(unsigned epoch, unsigned position) {
  uint32_t v = (epoch * 3907u + position * 104729u) & 0xffffff;
  return (int(v) - 8388608) / 8388608.0f;
}
int descriptors(int pid = 0) {
  char path[64];
  snprintf(path, sizeof(path), "/proc/%d/fd", pid ? pid : getpid());
  DIR *d = opendir(path);
  CHECK7(d);
  int n = 0;
  while (auto e = readdir(d))
    if (e->d_name[0] != '.')
      ++n;
  closedir(d);
  return n - (pid ? 0 : 1);
}
constexpr unsigned cycles = 20, writes = 100;
sp<IBinder> openStream(sp<IBinder> remote, const Fixture &f, bool probe = false,
                       int expected = 0) {
  uint64_t frames;
  memcpy(&frames, f.config + 80, 8);
  if (frames > UINT32_MAX && !probe)
    return nullptr;
  Parcel p, r;
  OK7(p.writeInterfaceToken(DEVICE));
  OK7(p.writeInt32(f.handle));
  Address a;
  memcpy(a.head, f.addr, 16);
  a.bus = reinterpret_cast<const char *>(f.bus);
  a.sub = reinterpret_cast<const char *>(f.sub);
  size_t h = put(p, a);
  OK7(writeEmbeddedToParcel(a.bus, &p, h, 16));
  OK7(writeEmbeddedToParcel(a.sub, &p, h, 32));
  put(p, f.config);
  OK7(p.writeInt32(f.flags));
  hidl_vec<Track> m;
  m.resize(f.n);
  if (f.n)
    memcpy(m.data(), f.tracks, f.n * 12);
  h = put(p, m);
  size_t child;
  OK7(writeEmbeddedToParcel(m, &p, h, 0, &child));
  int rc = call(remote, 17, p, r);
  CHECK7(rc == expected);
  sp<IBinder> s;
  OK7(r.readNullableStrongBinder(&s));
  auto &got = get<uint8_t[88]>(r, h);
  if (expected) {
    CHECK7(!s);
    return nullptr;
  }
  CHECK7(s && s->remoteBinder());
  if (probe) {
    uint64_t replied;
    memcpy(&replied, got + 80, 8);
    printf("frameCount probe requested=%llu reply=%llu\n",
           (unsigned long long)frames, (unsigned long long)replied);
    CHECK7(replied == 16 && frames == 4294967312ULL &&
           !memcmp(got, f.config, 80));
  } else
    CHECK7(!memcmp(got, f.config, 88));
  return s;
}
int prepare(sp<IBinder> s, Pipes &q, bool repeat = false) {
  Parcel p, r;
  OK7(p.writeInterfaceToken(OUT));
  OK7(p.writeUint32(1));
  OK7(p.writeUint32(4096));
  int rc = call(s, 30, p, r);
  if (repeat) {
    CHECK7(rc == 3);
    return -1;
  }
  OK7(rc);
  q.cmd = recvQ<int>(r, 1);
  q.data = recvQ<uint8_t>(r, 4096);
  q.status = recvQ<Reply>(r, 1);
  q.init();
  size_t h;
  auto &i = get<Info>(r, h);
  CHECK7(i.pid != getpid() && i.tid != i.pid && i.tid > 0);
  static bool first = true;
  if (first)
    printf("prepare server=%lld worker=%lld\n", (long long)i.pid,
           (long long)i.tid);
  first = false;
  return i.pid;
}
int control(sp<IBinder> s, int id) {
  Parcel p, r;
  OK7(p.writeInterfaceToken(STREAM));
  return call(s, id, p, r);
}

void submit(Pipes &q, unsigned epoch, unsigned pos, size_t n) {
  float data[1024];
  CHECK7(n <= sizeof(data) && !(n % 8) && !q.cmd->availableToRead() &&
         !q.data->availableToRead() && !q.status->availableToRead());
  for (unsigned i = 0; i < n / 4; i++)
    data[i] = sample(epoch, pos + i);
  int cmd = 0;
  CHECK7(q.cmd->write(&cmd) &&
         q.data->write(reinterpret_cast<uint8_t *>(data), n));
  OK7(q.ef->wake(1));
}
void marker(const char *path) {
  for (int i = 0; i < 3000 && access(path, F_OK); i++)
    usleep(1000);
  CHECK7(!access(path, F_OK));
}
int exercise(sp<IBinder> remote, unsigned epoch) {
  auto f = cases[0];
  unsigned rate = (epoch % 2) ? 44100 : 96000;
  memcpy(f.config, &rate, 4);
  f.handle = 1000 + epoch;
  auto s = openStream(remote, f);
  CHECK7(s);
  Pipes q;
  int pid = prepare(s, q);
  if (epoch == 1)
    prepare(s, q, true);
  unsigned pos = 0;
  for (unsigned j = 0; j < writes; j++) {
    size_t n = j == 18 ? 2048 : (j == 17 ? 4096 : 4096 - 8 * (j * 37 % 503));
    submit(q, epoch, pos, n);
    if (epoch == 1 && j == 49) {
      marker("/writing");
      OK7(control(s, 16));
    }
    q.wait(2);
    Reply r;
    CHECK7(q.status->read(&r) && !r.result && !r.cmd &&
           r.bytes == (j == 17 ? n / 2 : n));
    pos += r.bytes / 4;
    if (j == 49 && epoch != 1)
      OK7(control(s, 16));
  }
  CHECK7(pos == 53550);
  OK7(control(s, 26));
  CHECK7(control(s, 26) == 3);
  printf("PASS stream=%u rate=%u bytes=%u\n", epoch, rate, pos * 4);
  return pid;
}
sp<IBinder> primary(sp<IBinder> factory) {
  CHECK7(factory && factory->remoteBinder());
  Parcel p, r;
  OK7(p.writeInterfaceToken("android.hardware.audio@6.0::IDevicesFactory"));
  int rc = call(factory, 2, p, r);
  printf("factory openPrimaryDevice result=%d\n", rc);
  OK7(rc);
  sp<IBinder> d;
  OK7(r.readStrongBinder(&d));
  CHECK7(d && d->remoteBinder());
  return d;
}
int main() {
  if (access("/r9-07-guest", F_OK))
    return 64;
  setbuf(stdout, nullptr);
  printf("API 34 ARM64 client pid=%d bits=%zu\n", getpid(), 8 * sizeof(void *));
  auto ps = ProcessState::self();
  auto remote = primary(ps->getContextObject(nullptr));
  CHECK7(remote && remote->remoteBinder());
  for (unsigned i = 0; i < 5; i++) {
    auto f = cases[i];
    if (i == 1 || i == 2) {
      CHECK7(!openStream(remote, f));
      auto raw = openStream(remote, f, true);
      OK7(control(raw, 26));
      uint64_t valid = 512;
      memcpy(f.config + 80, &valid, 8);
    }
    auto s = openStream(remote, f);
    CHECK7(s);
    OK7(control(s, 26));
  }
  puts("PASS five fixtures and two overflow probes");
  auto reject = cases[0];
  reject.handle = 707;
  CHECK7(!openStream(remote, reject, false, 2));
  puts("PASS sink EINVAL, null stream");
  int clientBase = descriptors(), serverBase = -1, server = -1;
  for (unsigned epoch = 1; epoch <= cycles; epoch++) {
    int pid = exercise(remote, epoch);
    IPCThreadState::self()->flushCommands();
    CHECK7(descriptors() == clientBase);
    if (epoch == 1) {
      server = pid;
      usleep(50000);
      serverBase = descriptors(server);
    }
    CHECK7(pid == server);
    for (int k = 0; k < 200 && descriptors(server) != serverBase; k++)
      usleep(1000);
    CHECK7(descriptors(server) == serverBase);
  }
  printf("PASS %u writes fds client=%d server=%d\n", cycles * writes,
         clientBase, serverBase);
  {
    auto f = cases[0];
    f.handle = 708;
    auto dead = openStream(remote, f);
    CHECK7(dead);
    Pipes q;
    CHECK7(prepare(dead, q) == server);
    submit(q, 708, 0, 8);
    uint32_t bits = 0;
    CHECK7(q.ef->wait(2, &bits, 250000000LL, true) == -ETIMEDOUT &&
           !(bits & 2) && !q.status->availableToRead());
    marker("/ready");
    Parcel p, r;
    OK7(p.writeInterfaceToken(STREAM));
    CHECK7(dead->transact(26, p, &r) == DEAD_OBJECT);
    puts("PASS bounded timeout and stale Binder rejected");
  }
  remote.clear();
  IPCThreadState::self()->flushCommands();
  auto fresh = primary(ps->getContextObject(nullptr));
  CHECK7(fresh && fresh->remoteBinder());
  int next = exercise(fresh, cycles + 1);
  CHECK7(next != server && descriptors() == clientBase);
  printf("PASS reconnect client=%d old=%d new=%d\n", getpid(), server, next);
  return 0;
}
