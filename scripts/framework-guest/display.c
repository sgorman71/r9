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
static int transact(Binder *b, unsigned code, const Parcel *in, Parcel *out) {
#ifdef R9_COMPOSITION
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
    publish("android.gui.ISurfaceComposer", "SurfaceFlingerAIDL");
    publish("android.ui.ISurfaceComposer", "SurfaceFlinger");
    ABinderProcess_joinThreadPool();
    __builtin_trap();
}
