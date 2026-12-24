#include <cstdio>
#include <hidl/HidlBinderSupport.h>
#include <hwbinder/ProcessState.h>
#include <unistd.h>
using namespace android;
using namespace android::hardware;
#define REQUIRE(x)                                                             \
  do {                                                                         \
    if (!(x)) {                                                                \
      printf("client error line %d\n", __LINE__);                              \
      return 1;                                                                \
    }                                                                          \
  } while (0)
int main() {
  if (access("/r9-08-guest", F_OK))
    return 64;
  setbuf(stdout, nullptr);
  auto f = ProcessState::self()->getContextObject(nullptr);
  REQUIRE(f && f->remoteBinder());
  printf("ARM64 pid=%d calling factory transaction 2\n", getpid());
  Parcel p, r;
  Status st;
  int rc;
  REQUIRE(
      !p.writeInterfaceToken("android.hardware.audio@6.0::IDevicesFactory"));
  int t = f->transact(2, p, &r);
  printf("factory transport=%d\n", t);
  REQUIRE(!t);
  REQUIRE(!readFromParcel(&st, r) && st.isOk() && !r.readInt32(&rc));
  sp<IBinder> d;
  REQUIRE(!r.readNullableStrongBinder(&d));
  printf("openPrimaryDevice Result=%d device=%d\n", rc, !!d);
  REQUIRE((rc == 0) == bool(d));
  if (d) {
    Parcel a, b;
    REQUIRE(!a.writeInterfaceToken("android.hardware.audio@6.0::IDevice"));
    REQUIRE(!d->transact(1, a, &b) && !readFromParcel(&st, b) && st.isOk() &&
            !b.readInt32(&rc));
    printf("initCheck Result=%d\n", rc);
  }
  return 0;
}
