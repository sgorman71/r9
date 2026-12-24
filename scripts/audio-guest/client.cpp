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
    for (int pid : {service,registry}) {
        int status;
        CHECK(!kill(pid,15) && waitpid(pid,&status,0)==pid && status==15);
    }
    dprintf(1,"R9 GUEST PASS\n");
    asm volatile("mov x8,#142; ldr x0,=0xfee1dead; ldr x1,=0x28121969; ldr x2,=0x4321fedc; svc 0" ::: "x0","x1","x2","x8");
    _exit(1);
}
