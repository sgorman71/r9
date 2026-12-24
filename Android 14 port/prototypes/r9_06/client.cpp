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
struct Service : BHwBinder {
  status_t onTransact(uint32_t code, const Parcel &in, Parcel *out, uint32_t,
                      TransactCallback cb) override {
    printf("service pid=%d caller=%d code=%u\n", getpid(),
           IPCThreadState::self()->getCallingPid(), code);
    CHECK6(in.enforceInterface("offline.r9") && in.readInt32() == 905);
    OK6(out->writeInt32(906));
    cb(*out);
    return 0;
  }
};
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
  Parcel in, out;
  OK6(in.writeInterfaceToken("offline.r9"));
  OK6(in.writeInt32(905));
  OK6(remote->transact(1, in, &out));
  CHECK6(out.readInt32() == 906);
  MessageQueue<uint8_t, kSynchronizedReadWrite> data(4096, true);
  CHECK6(data.isValid());
  EventFlag *e = nullptr;
  OK6(EventFlag::createEventFlag(data.getEventFlagWord(), &e));
  OK6(EventFlag::deleteEventFlag(&e));
  puts("PASS hwbinder and FMQ allocation");
  return 0;
}
