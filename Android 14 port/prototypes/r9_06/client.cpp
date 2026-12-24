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
struct Stream : BHwBinder {
  unsigned epoch;
  explicit Stream(unsigned i) : epoch(i) {}

  Pipes q;
  Info info{};
  std::atomic<bool> ready{false};
  std::thread worker;
  std::atomic<bool> stop{false};
  std::atomic<int> state{0};
  void run() {
    info.tid = gettid();
    ready = true;
    unsigned pos = 0, j = 0;
    while (true) {
      q.wait(1);
      if (stop)
        return;
      int code;
      CHECK6(q.cmd->read(&code) && code == 0);
      size_t n = q.data->availableToRead();
      if (epoch == cycles + 1)
        _exit(0); // Fault injected only in this test service.
      alignas(float) uint8_t buf[4096];
      CHECK6(n > 0 && n <= sizeof buf && q.data->read(buf, n));
      CHECK6(n % 8 == 0);
      for (unsigned i = 0; i < n / 4; i++) {
        float actual;
        memcpy(&actual, buf + 4 * i, 4);
        CHECK6(actual == sample(epoch, pos + i));
      }
      if (j == 50)
        CHECK6(state == 1);
      state = 2;
      size_t accepted = j == 17 ? n / 2 : n;
      ++j;
      pos += accepted / 4;
      Reply r{0, code, accepted, 0, 0};
      CHECK6(q.status->write(&r));
      OK6(q.ef->wake(2));
    }
  }
  status_t onTransact(uint32_t code, const Parcel &p, Parcel *out, uint32_t,
                      TransactCallback cb) override {
    CHECK6(p.enforceInterface(code == 30 ? OUT : STREAM));
    if (code == 30) {
      CHECK6(p.readUint32() == 1 && p.readUint32() == 4096 && state == 0);
      q.cmd = std::make_unique<Q<int>>(1, false);
      q.data = std::make_unique<Q<uint8_t>>(4096, true);
      q.status = std::make_unique<Q<Reply>>(1, false);
      q.init();
      state = 1;
      info.pid = getpid();
      worker = std::thread(&Stream::run, this);
      for (int i = 0; i < 3000 && !ready; ++i)
        usleep(1000);
      CHECK6(ready);
      result(*out, 0);
      sendQ(*out, *q.cmd);
      sendQ(*out, *q.data);
      sendQ(*out, *q.status);
      put(*out, info);
    } else if (code == 16) {
      CHECK6(state == 2);
      state = 1;
      result(*out, 0);
    } else {
      CHECK6(code == 26);
      if (state == 3) {
        result(*out, 3);
      } else {
        stop = true;
        if (worker.joinable()) {
          OK6(q.ef->wake(1));
          worker.join();
        }
        state = 3;
        result(*out, 0);
      }
    }
    cb(*out);
    return 0;
  }
};
struct Service : BHwBinder {
  unsigned index = 0;
  status_t onTransact(uint32_t code, const Parcel &p, Parcel *out, uint32_t,
                      TransactCallback cb) override {
    CHECK6(IPCThreadState::self()->getCallingPid() != getpid());
    // Private harness diagnostics are separate from the audio methods.
    if (code == 9006) {
      CHECK6(p.enforceInterface("test.r9.fd"));
      result(*out, descriptors());
      cb(*out);
      return 0;
    }
    CHECK6(code == 17 && p.enforceInterface(DEVICE));
    auto &f = cases[index++ % 5];
    CHECK6(p.readInt32() == f.handle);
    size_t h;
    auto &a = get<Address>(p, h);
    OK6(readEmbeddedFromParcel(a.bus, p, h, 16));
    OK6(readEmbeddedFromParcel(a.sub, p, h, 32));
    CHECK6(!memcmp(a.head, f.addr, 16) &&
           a.bus == reinterpret_cast<const char *>(f.bus) &&
           a.sub == reinterpret_cast<const char *>(f.sub));
    auto &c = get<uint8_t[88]>(p, h);
    CHECK6(!memcmp(c, f.config, 88) && p.readInt32() == f.flags);
    auto &m = get<hidl_vec<Track>>(p, h);
    size_t child;
    OK6(readEmbeddedFromParcel(m, p, h, 0, &child));
    CHECK6(m.size() == f.n && (!f.n || !memcmp(m.data(), f.tracks, f.n * 12)));
    result(*out, 0);
    sp<Stream> s = new Stream(index);
    OK6(out->writeStrongBinder(s));
    put(*out, c);
    cb(*out);
    return 0;
  }
};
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
int main(int argc, char **argv) {
  if (argc != 2 || (strcmp(argv[1], "server") && strcmp(argv[1], "client")))
    return 64;
  setbuf(stdout, nullptr);
  printf("start %s pid=%d\n", argv[1], getpid());
  auto ps = ProcessState::self();
  if (argv[1][0] == 's') {
    IPCThreadState::self()->setTheContextObject(new Service);
    int before = descriptors();
    {
      Q<uint8_t> first(16, true);
      CHECK6(first.isValid());
    }
    printf("server fds before and after first local FMQ allocation %d %d\n",
           before, descriptors());
    ps->becomeContextManager();
    close(open("/ready", O_CREAT | O_WRONLY, 0600));
    IPCThreadState::self()->joinThreadPool();
  }
  auto remote = ps->getContextObject(nullptr);
  CHECK6(remote && remote->remoteBinder());
  auto serverFD = [&] {
    Parcel p, r;
    OK6(p.writeInterfaceToken("test.r9.fd"));
    return call(remote, 9006, p, r);
  };
  int clientBase = descriptors(), serverBase = serverFD();
  printf("baseline fds client=%d server=%d\n", clientBase, serverBase);
  unsigned long total = 0;
  for (unsigned epoch = 1; epoch <= cycles; epoch++) {
    {
      auto s = openStream(remote, cases[(epoch - 1) % 5]);
      Pipes q;
      prepare(s, q);
      unsigned pos = 0;
      for (unsigned j = 0; j < writes; j++) {
        size_t n =
            j == 18 ? 2048 : (j == 17 ? 4096 : 4096 - 8 * (j * 37 % 503));
        float data[1024];
        for (unsigned i = 0; i < n / 4; i++)
          data[i] = sample(epoch, pos + i);
        int cmd = 0;
        CHECK6(!q.status->availableToRead() && !q.cmd->availableToRead() &&
               !q.data->availableToRead());
        CHECK6(q.cmd->write(&cmd) &&
               q.data->write(reinterpret_cast<uint8_t *>(data), n));
        OK6(q.ef->wake(1));
        q.wait(2);
        Reply r;
        CHECK6(q.status->read(&r) && !r.result && !r.cmd &&
               r.bytes == (j == 17 ? n / 2 : n));
        pos += r.bytes / 4;
        total += r.bytes;
        if (j == 49)
          OK6(control(s, 16));
      }
      OK6(control(s, 26));
      CHECK6(control(s, 26) == 3);
    }
    IPCThreadState::self()->flushCommands();
    int a = descriptors(), b = serverFD();
    // Binder strong-reference release can trail the transaction.
    for (int k = 0; k < 100 && b != serverBase; k++) {
      usleep(1000);
      b = serverFD();
    }
    if (epoch % 5 == 0 || a != clientBase || b != serverBase)
      printf("closed=%u fds client=%d server=%d\n", epoch, a, b);
    CHECK6(a == clientBase && b == serverBase);
  }
  printf("PASS streams=%u writes=%u accepted=%lu short=%u standby/resume=%u\n",
         cycles, writes * cycles, total, cycles, cycles);
  {
    auto s = openStream(remote, cases[0]);
    Pipes q;
    prepare(s, q);
    int cmd = 0;
    uint8_t frame[8] = {};
    CHECK6(q.cmd->write(&cmd) && q.data->write(frame, 8));
    OK6(q.ef->wake(1));
    uint32_t bits = 0;
    int rc = q.ef->wait(2, &bits, 250000000LL, true);
    CHECK6(rc == -ETIMEDOUT && !(bits & 2) && !q.status->availableToRead());
    Parcel p, r;
    OK6(p.writeInterfaceToken(STREAM));
    CHECK6(s->transact(26, p, &r) == DEAD_OBJECT);
  }
  CHECK6(descriptors() == clientBase);
  puts("PASS service death, bounded timeout, DEAD_OBJECT, client cleanup");
  return 0;
}
