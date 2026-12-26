// Isolated ARM64 guest only. Publish the pinned GSI's reference implementation.
// The GSI ships no C++ headers. These nontrivial return types model its libc++
// shared_ptr and NDK SpAIBinder ABI. Keep both owners alive until process exit.
struct Binder;
struct StrongBinder {
    Binder *binder;
    ~StrongBinder() {}
};
struct Interface {
    virtual ~Interface() = default;
    virtual StrongBinder asBinder() = 0;
};
struct Device {
    Interface *object;
    void *owner;
    ~Device() {}
};
namespace aidl::android::hardware::security::keymint {
enum class SecurityLevel : int { SOFTWARE = 0 };
Device CreateKeyMintDevice(SecurityLevel);
}

extern "C" int AServiceManager_addService(Binder *, const char *);
extern "C" void ABinderProcess_joinThreadPool();
extern "C" int __android_log_print(int, const char *, const char *, ...);
extern "C" [[noreturn]] void _exit(int);

extern "C" void _start() {
    using namespace aidl::android::hardware::security::keymint;
    Device device = CreateKeyMintDevice(SecurityLevel::SOFTWARE);
    if (!device.object) _exit(1);
    StrongBinder service = device.object->asBinder();
    if (!service.binder) _exit(2);
    int status = AServiceManager_addService(service.binder,
        "android.hardware.security.keymint.IKeyMintDevice/default");
    __android_log_print(4, "R9KeyMint", "software registration status=%d", status);
    if (status) _exit(3);
    ABinderProcess_joinThreadPool();
    _exit(4);
}
