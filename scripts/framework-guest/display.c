// Guest-only headless control. No rendering or physical displays.
// Use the stable NDK Binder C ABI from the pinned GSI without host Android headers.
typedef struct AIBinder Binder;
typedef struct AIBinder_Class Class;
typedef struct AParcel Parcel;
extern Class *AIBinder_Class_define(const char *, void *(*)(void *), void (*)(void *),
                                   int (*)(Binder *, unsigned, const Parcel *, Parcel *));
extern Binder *AIBinder_new(const Class *, void *);
extern int AServiceManager_addService(Binder *, const char *);
extern void ABinderProcess_joinThreadPool(void);
extern int __android_log_print(int, const char *, const char *, ...);
#ifdef R9_COMPOSITION
extern int AParcel_writeInt32(Parcel *, int);
static Binder *aidl;
#endif
static void *create(void *arg) { return arg; }
static void destroy(void *arg) { (void)arg; }
#ifdef R9_VIRTUAL
#include "virtual-display.h"
#include "tunnel.h"
#include "backlight.h"
#include "layers.h"
#ifndef R9_HOST
#include "display-probe.h"
#endif
#endif
static int transact(Binder *b, unsigned code, const Parcel *in, Parcel *out) {
#ifdef R9_COMPOSITION
#ifdef R9_VIRTUAL
    if (b == aidl && (code == POWER_MODE || code == BRIGHTNESS_SUPPORT || code == SET_BRIGHTNESS))
        return backlight_call(code, in, out);
    if (b == aidl && code == 3) {
        WORDS(0);
        return write_handle(out, client_class);
    }
    if (b == aidl && (code == ADD_TUNNEL || code == REMOVE_TUNNEL))
        return tunnel_call(code, in, out);
    if (b == aidl && code != 34) return display_call(code, out);
#endif
    // Pinned GSI libgui: BpSurfaceComposer::getCompositionPreference (34)
    // and getPhysicalDisplayIds (6). Never answer legacy calls as AIDL.
    if (b == aidl && (code == 34 || code == 6)) {
        // No exception, non-null parcelable, byte size, two sRGB/RGBA_8888 pairs.
        // The display list uses only the first two words (status and zero length).
        const int words[] = {0, code == 34, 20, 0x08810000, 1, 0x08810000, 1};
        __android_log_print(4, "R9Display", "headless metadata %u", code);
        for (int i = 0; i < (code == 34 ? 7 : 2); ++i) {
            int rc = AParcel_writeInt32(out, words[i]);
            if (rc) return rc;
        }
        return 0;
    }
#endif
    (void)b;
    (void)in;
    (void)out;
    __android_log_print(4, "R9Display", "unsupported transaction %u", code);
    return -74; // STATUS_UNKNOWN_TRANSACTION
}
static void publish(const char *descriptor, const char *name) {
    Class *cls = AIBinder_Class_define(descriptor, create, destroy, transact);
    Binder *service = AIBinder_new(cls, 0);
#ifdef R9_COMPOSITION
    if (!aidl) aidl = service; // AIDL is published first, before joining the pool.
#endif
    int status = AServiceManager_addService(service, name);
    __android_log_print(4, "R9Display", "%s registration %d", name, status);
}
void _start(void) {
#ifdef R9_VIRTUAL
#ifndef R9_HOST
    if (getenv("R9_DISPLAY_PROBE")) run_probe();
#endif
    struct pollfd fd = {.events = 1};
    if (ABinderProcess_setupPolling(&fd.fd)) __builtin_trap();
    client_class = AIBinder_Class_define("android.gui.ISurfaceComposerClient", create, destroy, layer_call);
    layer_class = AIBinder_Class_define("r9.display.Layer", create, destroy, transact);
    tunnel_class = AIBinder_Class_define(TUNNEL_INTERFACE, create, destroy, transact);
    events = AIBinder_Class_define("android.gui.IDisplayEventConnection", create, release, connection);
    token = AIBinder_new(AIBinder_Class_define("r9.display.Token", create, destroy, transact), 0);
#endif
    publish("android.gui.ISurfaceComposer", "SurfaceFlingerAIDL");
    publish("android.ui.ISurfaceComposer", "SurfaceFlinger");
#ifdef R9_VIRTUAL
    for (;;) {
        int rc = poll(&fd, 1, frame_timeout(now_ns()));
        if (rc < 0 && errno != 4) break;
        if (rc > 0 && ABinderProcess_handlePolledCommands()) break;
    }
#else
    ABinderProcess_joinThreadPool();
#endif
    __builtin_trap();
}
