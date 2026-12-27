// Guest-only ARM64 ABI declarations for the exact binaries in runtime.sha256.
#include <functional>
extern "C" {
int dprintf(int,const char *,...);
int fork(), pipe(int *), dup2(int,int), close(int), kill(int,int), waitpid(int,int*,int);
long read(int,void *,unsigned long);
int execve(const char *, const char *const *, const char *const *);
[[noreturn]] void _exit(int);
}
#define CHECK(x) do { if (!(x)) { dprintf(2,"client failure %d: %s\n",__LINE__,#x); _exit(1); } } while (0)
#define HW "_ZN7android8hardware"
#define MANAGER "_ZN7android4hidl7manager4V1_018BpHwServiceManager"
#define AUDIO HW "5audio4V6_0"
struct Ref { void *ptr; ~Ref() {} }; // Indirect ABI. Guest pins references until exit.
struct String { const char *text; unsigned length; unsigned owner; };
template<unsigned N> static String str(const char (&s)[N]) { return {s,N-1,0}; }
struct Proxy { alignas(16) char storage[1024]; };
struct Result { int exception; char status[36]; void *value; };
static_assert(__builtin_offsetof(Result,value)==40);
extern Ref process() asm(HW "12ProcessState4selfEv");
extern Ref proxy(void *,int) asm(HW "12ProcessState23getStrongProxyForHandleEi");
extern void manager(Proxy *,const Ref &) asm(MANAGER "C1ERKNS_2spINS_8hardware7IBinderEEE");
extern Result lookup(Proxy *,const String &,const String &) asm(MANAGER "3getERKNS_8hardware11hidl_stringES7_");
extern Ref binder(void *) asm(HW "10IInterface8asBinderEPKS1_");

struct Scalar { int exception; char status[32]; unsigned value; };
static_assert(__builtin_offsetof(Scalar,value)==36);
using Open=std::function<void(int,const Ref &)>;
static_assert(sizeof(Open)==48);
#define FACTORY AUDIO "18BpHwDevicesFactory"
extern void factory(Proxy *,const Ref &) asm(FACTORY "C1ERKNS_2spINS0_7IBinderEEE");
extern Result open_device(Proxy *,const String &,Open)
    asm(FACTORY "10openDeviceERKNS0_11hidl_stringENSt3__18functionIFvNS2_6ResultERKNS_2spINS2_7IDeviceEEEEEE");
extern Result open_primary(Proxy *,Open)
    asm(FACTORY "17openPrimaryDeviceENSt3__18functionIFvNS2_6ResultERKNS_2spINS2_14IPrimaryDeviceEEEEEE");
extern Scalar volume(void *,float) asm(AUDIO "10BpHwDevice15setMasterVolumeEf");
extern Scalar mute(void *,bool) asm(AUDIO "17BpHwPrimaryDevice13setMasterMuteEb");

struct Address { unsigned fields[4]; String bus,submix; };
struct Config { alignas(8) unsigned fields[22]; };
struct Metadata { const unsigned *tracks; unsigned count,owner; };
static_assert(sizeof(Address)==48 && sizeof(Config)==88 && sizeof(Metadata)==16);
using StreamCallback=std::function<void(int,const Ref &,const Config &)>;
extern Result output(void *,int,const Address &,const Config &,int,const Metadata &,StreamCallback)
    asm(AUDIO "10BpHwDevice16openOutputStreamEiRKNS1_6common4V6_013DeviceAddressERKNS5_11AudioConfigEiRKNS5_14SourceMetadataENSt3__18functionIFvNS2_6ResultERKNS_2spINS2_10IStreamOutEEESB_EEE");
extern Result input(void *,int,const Address &,const Config &,int,const Metadata &,StreamCallback)
    asm(AUDIO "17BpHwPrimaryDevice15openInputStreamEiRKNS1_6common4V6_013DeviceAddressERKNS5_11AudioConfigEiRKNS5_12SinkMetadataENSt3__18functionIFvNS2_6ResultERKNS_2spINS2_9IStreamInEEESB_EEE");
extern Scalar output_rate(void *) asm(AUDIO "13BpHwStreamOut13getSampleRateEv");
extern Scalar input_rate(void *) asm(AUDIO "12BpHwStreamIn13getSampleRateEv");
extern Scalar output_close(void *) asm(AUDIO "13BpHwStreamOut5closeEv");
extern Scalar input_close(void *) asm(AUDIO "12BpHwStreamIn5closeEv");

#ifdef R9_PLAYBACK
#include "writer.h"
#endif

static void stream(void *dev,bool capture) {
    Address address={{capture ? 0x80000004u : 2u},str(""),str("")};
    Config config={{capture ? 44100u : 48000u,capture ? 12u : 3u,1}};
    alignas(8) unsigned track[16]={1,0,0};
    Metadata metadata={track,1,0};
    int calls=0;
    StreamCallback check=[&](int result,const Ref &ref,const Config &returned) {
        CHECK(!result && ref.ptr && returned.fields[0]==config.fields[0]);
        auto rate=capture ? input_rate(ref.ptr) : output_rate(ref.ptr);
        CHECK(!rate.exception && rate.value==config.fields[0]);
#ifdef R9_PLAYBACK
        static unsigned pass=0;
        if (!capture) playback(ref.ptr,++pass);
#endif
        auto closed=capture ? input_close(ref.ptr) : output_close(ref.ptr);
        CHECK(!closed.exception && !closed.value);
        ++calls;
    };
    auto result=capture ? input(dev,42,address,config,0,metadata,check)
                        : output(dev,41,address,config,0,metadata,check);
    CHECK(!result.exception && calls==1);
}

#ifdef R9_PRIMARY
#include "primary-probe.h"
#endif

static void devices(const Ref &remote) {
    Proxy f{};
    factory(&f,remote);
    int callbacks=0;
    bool mismatch=false;
    auto first=open_device(&f,str("primary"),[&](int result,const Ref &dev) {
        CHECK(!result && dev.ptr);
        auto set=volume(dev.ptr,0.375f);
        CHECK(!set.exception);
        mismatch=set.value==3;
        if (!mismatch) {
            CHECK(!set.value);
            stream(dev.ptr,false);
#ifdef R9_PLAYBACK
            stream(dev.ptr,false);
            dprintf(1,"PCM reject, recovery, close and reopen PASS\n");
#endif
        }
        ++callbacks;
    });
    CHECK(!first.exception && callbacks==1);
    if (mismatch) {
        dprintf(1,"Untranslated volume rejected by mock\n");
        return;
    }
    auto second=open_primary(&f,[&](int result,const Ref &dev) {
        CHECK(!result && dev.ptr);
        auto set=mute(dev.ptr,true);
        CHECK(!set.exception && !set.value);
#ifdef R9_PRIMARY
        primary_probe(dev);
#endif
        stream(dev.ptr,true);
        ++callbacks;
    });
    CHECK(!second.exception && callbacks==2);
    dprintf(1,"Generated openDevice and openPrimaryDevice PASS\n");
}

static int launch(const char *path) {
    int ready[2];
    CHECK(!pipe(ready));
    int pid=fork();
    CHECK(pid>=0);
    if (!pid) {
        close(ready[0]);
        CHECK(dup2(ready[1],9)==9);
        const char *args[]={path,nullptr};
        const char *env[]={"LD_LIBRARY_PATH=/apex/com.android.runtime/lib/bionic:/system/lib",nullptr};
        execve(path,args,env);
        _exit(3);
    }
    close(ready[1]);
    char signal;
    CHECK(read(ready[0],&signal,1)==1 && signal=='R');
    close(ready[0]);
    return pid;
}

extern "C" void _start() {
    int registry=launch("/registry"), service=launch("/factory");
    Ref state=process();
    Ref context=proxy(state.ptr,0);
    CHECK(context.ptr);
    Proxy mgr{};
    manager(&mgr,context);
    auto name=str("android.hardware.audio@6.0::IDevicesFactory");
    auto miss=lookup(&mgr,name,str("missing"));
    CHECK(!miss.exception && !miss.value);
    auto found=lookup(&mgr,name,str("default"));
    CHECK(!found.exception && found.value);
    // BpHwBase uses its IInterface subobject at +8 on this pinned ABI.
    Ref remote=binder(static_cast<char *>(found.value)+8);
    CHECK(remote.ptr && remote.ptr!=context.ptr);
    dprintf(1,"Generated IServiceManager::get PASS\n");
    devices(remote);
    for (int pid : {service,registry}) {
        int status;
        CHECK(!kill(pid,15) && waitpid(pid,&status,0)==pid && status==15);
    }
    dprintf(1,"R9 GUEST PASS\n");
    asm volatile("mov x8,#142; ldr x0,=0xfee1dead; ldr x1,=0x28121969; ldr x2,=0x4321fedc; svc 0" ::: "x0","x1","x2","x8");
    _exit(1);
}
