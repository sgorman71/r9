// Guest-only entry points from the SHA-pinned Google ARM64 libvintf.
#include <string>
extern "C" int dprintf(int, const char *, ...);
#define VINTF "_ZN7android5vintf11VintfObject"
// Retain returned shared_ptr objects for this single-process guest's lifetime.
struct Shared { void *object,*owner; ~Shared() {} };
extern Shared instance() asm(VINTF "11GetInstanceEv");
extern Shared device(void *) asm(VINTF "20getDeviceHalManifestEv");
extern Shared framework(void *) asm(VINTF "23getFrameworkHalManifestEv");
extern Shared device_matrix(void *) asm(VINTF "28getDeviceCompatibilityMatrixEv");
extern Shared framework_matrix(void *) asm(VINTF "31getFrameworkCompatibilityMatrixEv");
extern bool matches(void *,void *,std::string *,unsigned)
    asm("_ZNK7android5vintf11HalManifest18checkCompatibilityERKNS0_19CompatibilityMatrixEPNSt3__112basic_stringIcNS5_11char_traitsIcEENS5_9allocatorIcEEEENS0_10CheckFlags4TypeE");
extern int check(void *,std::string *,unsigned)
    asm(VINTF "18checkCompatibilityEPNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEENS0_10CheckFlags4TypeE");

extern "C" void _start() {
    auto obj=instance().object;
    auto dm=device(obj), fm=framework(obj), dc=device_matrix(obj), fc=framework_matrix(obj);
    if (dm.object && fm.object && dc.object && fc.object) {
        std::string forward,reverse,error;
        // Exclude RuntimeInfo. The guest kernel is unrelated to the R9 kernel.
        // Flag bit 2 enables the manifest kernel test when a version is present.
        constexpr unsigned kernel=4;
        bool a=matches(dm.object,fc.object,&forward,kernel);
        bool b=matches(fm.object,dc.object,&reverse,kernel);
        int rc=check(obj,&error,kernel);
        dprintf(1,"device vs framework %d %s\nframework vs device %d %s\ncombined %d %s\n",
                a,forward.c_str(),b,reverse.c_str(),rc,error.c_str());
        dprintf(1,"VINTF result %d %d %d\n",a,b,rc);
    } else {
        dprintf(2,"VINTF missing inputs (device, framework, device matrix, framework matrix): %d %d %d %d\n",
                !dm.object,!fm.object,!dc.object,!fc.object);
    }
    asm volatile("mov x8,#142; ldr x0,=0xfee1dead; ldr x1,=0x28121969; ldr x2,=0x4321fedc; svc 0" ::: "x0","x1","x2","x8");
    __builtin_unreachable();
}
