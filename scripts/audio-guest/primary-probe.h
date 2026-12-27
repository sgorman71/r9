// Independent wire check on the guest factory's returned IPrimaryDevice.
// Use the pinned guest ABI, never a system service or context-manager handle.
struct Parcel {
    alignas(16) char bytes[512];
    Parcel() asm(HW "6ParcelC1Ev");
    ~Parcel() asm(HW "6ParcelD1Ev");
};
extern int token(Parcel *,const char *) asm(HW "6Parcel19writeInterfaceTokenEPKc");
extern int put(Parcel *,unsigned) asm(HW "6Parcel11writeUint32Ej");
extern int get(Parcel *,int *) asm("_ZNK7android8hardware6Parcel9readInt32EPi");
extern unsigned long remaining(Parcel *) asm("_ZNK7android8hardware6Parcel9dataAvailEv");
extern int transact(void *,unsigned,const Parcel &,Parcel *,unsigned,std::function<void(Parcel &)>)
    asm(HW "10BpHwBinder8transactEjRKNS0_6ParcelEPS2_jNSt3__18functionIFvRS2_EEE");

#include "stock-control.h"

// Exercise the source overlay's parcel codec on the pinned guest Binder ABI.
namespace wire {
using int32_t = int;
constexpr int OK = 0;
template<class T> using sp = T*;
namespace hardware {
struct Parcel : ::Parcel {
    int writeInterfaceToken(const char *s) { return token(this,s); }
    int writeUint32(unsigned n) { return put(this,n); }
    int readInt32(int *n) { return get(this,n); }
    unsigned long dataAvail() { return remaining(this); }
};
struct IBinder {
    void *remote;
    int transact(unsigned op,const Parcel &req,Parcel *reply,unsigned flags,
                 std::function<void(::Parcel &)> cb) {
        return ::transact(remote,op,req,reply,flags,cb);
    }
};
}
#include "stock-hidl.h"
}

static void primary_probe(const Ref &dev) {
    Ref remote=binder(static_cast<char *>(dev.ptr)+8);
    CHECK(remote.ptr);
    const unsigned trace[][3] = {
        {2,0,0},{4,4,0},{3,2,0},{4,2,0},{4,4,0},
        {4,2,0},{4,4,0},{2,1,0},{4,4,1},{4,2,0},
        {4,2,0},{4,4,1},{2,0,0},{4,4,0},{4,2,0}
    };
    for (auto &op:trace) {
        Parcel req,reply;
        CHECK(!token(&req,"android.hardware.audio@6.0::IDevice"));
        CHECK(!put(&req,op[1]));
        if (op[0]==3) for (int i=0;i<3;++i) CHECK(!put(&req,0));
        CHECK(!transact(remote.ptr,op[0],req,&reply,0,{}));
        int word;
        CHECK(!get(&reply,&word) && !word && !get(&reply,&word) && !word);
        if (op[0]==4) {
            CHECK(!get(&reply,&word) && word==(int)op[2]);
            for (int i=0;i<2;++i) CHECK(!get(&reply,&word) && !word);
        }
        CHECK(!remaining(&reply));
    }
    wire::hardware::IBinder handle{remote.ptr};
    auto call=[&](unsigned op,unsigned arg){return wire::r9Call(&handle,op,arg);};
    CHECK(r9::apply({1,0},call));
    CHECK(r9::apply({0,0},call));
    CHECK(call(4,4)==0);
    dprintf(1,"R9 primary device DAC and gain PASS\n");
}
