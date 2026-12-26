// ARM64 Android 14 guest only. ViewRootImpl draws through the original Skia
// software Canvas. Only Surface buffer acquisition and posting live here.
#include <stdint.h>
typedef void *Object;
typedef void **Table;
typedef Table *Env;
typedef struct { const char *name, *signature; void *function; } Method;
typedef struct {
    int width, height, stride, format;
    uint32_t *bits;
    unsigned reserved[6];
} Buffer;
extern void *ACanvas_getNativeHandleFromJava(Env, Object);
extern int ACanvas_setBuffer(void *, const Buffer *, int);
extern void ANativeWindow_acquire(void *);
extern int ANativeWindow_getWidth(void *);
extern int ANativeWindow_getHeight(void *);
extern int __android_log_print(int, const char *, const char *, ...);
extern void *calloc(unsigned long, unsigned long);
extern void free(void *);
extern const char *getprogname(void);
extern int open(const char *, int, ...);
extern long read(int, void *, unsigned long);
extern int close(int);
extern int pthread_create(unsigned long *, const void *, void *(*)(void *), void *);
extern int pthread_detach(unsigned long);
extern int usleep(unsigned);
extern int strcmp(const char *, const char *);
#define LOG(...) __android_log_print(4, "R9Canvas", __VA_ARGS__)
// Stable JNI 1.6 function table indices (the guest build has no JDK headers).
#define JNI(index, result, ...) ((result (*)(Env, __VA_ARGS__))(*env)[index])
static Object rect_set;
static struct frame { void *window; Buffer buffer; } frames[12];
static int guard;
// The Java handle is a Surface*, not the ANativeWindow subobject.
// Pinned ARM64 libgui Surface::hook_query adjusts its window back by 16 bytes.
static void *native_window(int64_t surface) {
    return (void *)((uintptr_t)surface + 16);
}
static void enter(void) { while (__atomic_test_and_set(&guard, __ATOMIC_ACQUIRE)) {} }
static void leave(void) { __atomic_clear(&guard, __ATOMIC_RELEASE); }

static int64_t lock_canvas(Env env, Object cls, int64_t surface, Object canvas, Object dirty) {
    (void)cls;
    void *window = native_window(surface);
    int w = ANativeWindow_getWidth(window), h = ANativeWindow_getHeight(window);
    if (w <= 0 || h <= 0 || w > 2048 || h > 2048) {
        LOG("unsupported size %dx%d", w, h);
        return 0;
    }
    enter();
    struct frame *slot = 0;
    for (unsigned i = 0; i < 12; ++i) {
        if (!frames[i].window) { slot = frames + i; slot->window = window; break; }
    }
    leave();
    if (!slot) return 0;
    Buffer *b = &slot->buffer;
    *b = (Buffer){w, h, w, 1, calloc((unsigned long)w * h, 4), {0}};
    if (!b->bits) { enter(); slot->window = 0; leave(); return 0; }
    // A new backing store needs a full repaint, including on partial invalidations.
    if (dirty) JNI(61, void, Object, Object, ...)(env, dirty, rect_set, 0, 0, w, h);
    ANativeWindow_acquire(window); // Surface.unlockSwCanvasAndPost calls nativeRelease
    ACanvas_setBuffer(ACanvas_getNativeHandleFromJava(env, canvas), b, 0x08810000);
    return surface;
}

// Copy only a launcher thumbnail before returning the drawing thread.
// Pace the serial preview to avoid flooding logd during system startup.
struct preview { unsigned frame; uint32_t pixels[180][320]; };
static void *send_preview(void *opaque) {
    struct preview *image = opaque;
    for (int pass = 0; pass < 2; ++pass) {
        for (int y = 0; y < 180; ++y) {
            char row[1921];
            for (int x = 0; x < 320; ++x) {
                unsigned pixel = image->pixels[y][x];
                for (int c = 0; c < 3; ++c, pixel >>= 8) {
                    row[6*x+2*c] = "0123456789abcdef"[(pixel >> 4) & 15];
                    row[6*x+2*c+1] = "0123456789abcdef"[pixel & 15];
                }
            }
            row[1920] = 0;
            __android_log_print(4, "R9Frame", "frame=%u row=%d %s", image->frame, y, row);
            usleep(60000);
        }
    }
    free(image);
    return 0;
}

static void post_canvas(Env env, Object cls, int64_t surface, Object canvas) {
    (void)cls;
    ACanvas_setBuffer(ACanvas_getNativeHandleFromJava(env, canvas), 0, 0);
    enter();
    Buffer b = {0};
    for (unsigned i = 0; i < 12; ++i) {
        if (frames[i].window == native_window(surface)) {
            b = frames[i].buffer;
            frames[i].window = 0;
            break;
        }
    }
    leave();
    if (!b.bits) return;
    static unsigned count, captures;
    unsigned n = __atomic_add_fetch(&count, 1, __ATOMIC_RELAXED);
    char name[128] = {0};
    int fd = open("/proc/self/cmdline", 0);
    if (fd >= 0) {
        if (read(fd, name, sizeof(name) - 1) <= 0) name[0] = 0;
        close(fd);
    }
    const char *app = name[0] ? name : getprogname();
    unsigned varied = 0;
    for (int y = 0; y < b.height; y += 8)
        for (int x = 0; x < b.width; x += 8)
            varied += b.bits[y*b.stride+x] != b.bits[0];
    if (n <= 8 || !(n % 60) || (varied > 100 && !strcmp(app, "com.android.launcher3") &&
                              __atomic_load_n(&captures, __ATOMIC_RELAXED) < 3))
        LOG("post app=%s frame=%u size=%dx%d varied=%u", app, n, b.width, b.height, varied);
    // Bounded, private serial preview of the disposable launcher's own pixels.
    if (!strcmp(app, "com.android.launcher3") && b.width >= 640 && b.height >= 360 &&
        varied > 100 && __atomic_fetch_add(&captures, 1, __ATOMIC_RELAXED) < 3) {
        struct preview *image = calloc(1, sizeof(*image));
        if (image) {
            image->frame = n;
            for (int y = 0; y < 180; ++y)
                for (int x = 0; x < 320; ++x)
                    image->pixels[y][x] = b.bits[((2*y+1)*b.height/360)*b.stride + (2*x+1)*b.width/640];
            unsigned long thread;
            if (pthread_create(&thread, 0, send_preview, image)) free(image);
            else pthread_detach(thread);
        }
    }
    free(b.bits);
}

int JNI_OnLoad(Env vm, void *reserved) {
    (void)reserved;
    Env env;
    if (((int (*)(Env, Env *, int))(*vm)[6])(vm, &env, 0x10006)) return -1;
    Object renderer = JNI(6, Object, const char *)(env, "android/view/ThreadedRenderer");
    Object surface = JNI(6, Object, const char *)(env, "android/view/Surface");
    Object rect = JNI(6, Object, const char *)(env, "android/graphics/Rect");
    if (!renderer || !surface || !rect) return -1;
    rect_set = JNI(33, Object, Object, const char *, const char *)(env, rect, "set", "(IIII)V");
    Object enabled = JNI(144, Object, Object, const char *, const char *)(env, renderer, "sRendererEnabled", "Z");
    if (!enabled || !rect_set) return -1;
    JNI(155, void, Object, Object, unsigned char)(env, renderer, enabled, 0);
    Method methods[] = {
        {"nativeLockCanvas", "(JLandroid/graphics/Canvas;Landroid/graphics/Rect;)J", lock_canvas},
        {"nativeUnlockCanvasAndPost", "(JLandroid/graphics/Canvas;)V", post_canvas},
    };
    int rc = JNI(215, int, Object, Method *, int)(env, surface, methods, 2);
    LOG("software Canvas registration=%d", rc);
    return rc ? -1 : 0x10006;
}
