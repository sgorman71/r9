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
struct Stream : BHwBinder {
  Pipes q;
  Info info{};
  std::atomic<bool> ready{false};
  std::thread worker;
  std::atomic<bool> stop{false};
  std::atomic<int> state{0};
  void run() {
    info.tid = gettid();
    ready = true;
    while (true) {
      q.wait(1);
      if (stop)
        return;
      int code;
      CHECK6(q.cmd->read(&code) && code == 0);
      size_t n = q.data->availableToRead();
      uint8_t buf[4096];
      CHECK6(n > 0 && n <= sizeof buf && q.data->read(buf, n));
      for (size_t i = 0; i < n; i++)
        CHECK6(buf[i] == (uint8_t)i);
      state = 2;
      Reply r{0, code, n, 0, 0};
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
      while (!ready)
        usleep(1000);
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
    sp<Stream> s = new Stream;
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
  printf("prepare server=%lld worker=%lld\n", (long long)i.pid,
         (long long)i.tid);
}
int control(sp<IBinder> s, int id) {
  Parcel p, r;
  OK6(p.writeInterfaceToken(STREAM));
  return call(s, id, p, r);
}
int main(int argc, char **argv) {
  setbuf(stdout, nullptr);
  printf("start %s pid=%d\n", argv[1], getpid());
  auto ps = ProcessState::self();
  if (argv[1][0] == 's') {
    IPCThreadState::self()->setTheContextObject(new Service);
    ps->becomeContextManager();
    close(open("/ready", O_CREAT | O_WRONLY, 0600));
    IPCThreadState::self()->joinThreadPool();
  }
  auto remote = ps->getContextObject(nullptr);
  CHECK6(remote && remote->remoteBinder());
  for (auto &f : cases) {
    auto s = openStream(remote, f);
    Pipes q;
    prepare(s, q);
    for (int j = 0; j < 12; j++) {
      uint8_t data[4096];
      for (int i = 0; i < 4096; i++)
        data[i] = i;
      int cmd = 0;
      size_t n = 4096 - 8 * j;
      CHECK6(q.cmd->write(&cmd) && q.data->write(data, n));
      OK6(q.ef->wake(1));
      q.wait(2);
      Reply r;
      CHECK6(q.status->read(&r) && r.result == 0 && r.cmd == 0 && r.bytes == n);
      if (j == 5)
        OK6(control(s, 16));
    }
    OK6(control(s, 26));
    CHECK6(control(s, 26) == 3);
  }
  puts("PASS five fixtures, FMQ and lifecycle");
  return 0;
}
