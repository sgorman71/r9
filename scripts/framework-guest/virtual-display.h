// Included only in the virtual profile. ABI pinned to UQ1A.231205.015 ARM64.
#include <stdint.h>
#define LOG(...) __android_log_print(4, "R9Display", __VA_ARGS__)
#define TRY(call) do { int result = (call); if (result) return result; } while (0)
#define WORDS(...) do { const int w[] = {__VA_ARGS__}; \
    for (unsigned j = 0; j < sizeof(w)/sizeof(*w); ++j) TRY(AParcel_writeInt32(out, w[j])); \
} while (0)

extern int AParcel_writeStrongBinder(Parcel *, Binder *);
extern int AParcel_readInt32(const Parcel *, int *);
extern void *platform(Parcel *) __asm__("_Z26AParcel_viewPlatformParcelP7AParcel");
extern int dup_fd(void *, int) __asm__("_ZN7android6Parcel22writeDupFileDescriptorEi");
extern void AIBinder_decStrong(Binder *);
extern void *AIBinder_getUserData(Binder *);
extern int ABinderProcess_setupPolling(int *);
extern int ABinderProcess_handlePolledCommands(void);
#ifndef R9_HOST
struct timespec { long tv_sec, tv_nsec; };
struct pollfd { int fd; short events, revents; };
extern int clock_gettime(int, struct timespec *);
extern int poll(struct pollfd *, unsigned long, int);
extern int socketpair(int, int, int, int *);
extern long send(int, const void *, unsigned long, int);
extern int close(int);
extern int *__errno(void);
#define errno (*__errno())
#endif

enum { PERIOD = 16666667, DISPLAY_ID = 1, PLUG = 0x706c7567, VSYNC = 0x7673796e };
struct timeline { int64_t id, deadline, expected; };
struct timing {
    int64_t interval;
    unsigned preferred, length;
    struct timeline lines[7];
};
struct event {
    unsigned type, pad;
    uint64_t display;
    int64_t timestamp;
    unsigned value, reserved;
    struct timing timing;
};
_Static_assert(sizeof(struct event) == 216, "Android 14 event size");
static int64_t now_ns(void) {
    struct timespec t;
    if (clock_gettime(1, &t)) __builtin_trap();
    return t.tv_sec * 1000000000L + t.tv_nsec;
}
static struct timing timing(int64_t t) {
    return (struct timing){PERIOD, 0, 1, {{t / PERIOD, t + PERIOD - 2000000, t + PERIOD}}};
}

// Binder polling serializes channel lifetime and frame delivery on one thread.
static struct channel {
    int used, tx;
    unsigned rate, once, sequence;
    int64_t next;
} channels[64];
static Class *events;
static Binder *token;

static void release(void *p) {
    struct channel *c = p;
    if (c->tx >= 0) close(c->tx);
    c->used = 0;
}
static int deliver(struct channel *c, unsigned type, int64_t t) {
    struct event e = {.type = type, .display = DISPLAY_ID, .timestamp = t, .value = 1};
    if (type == VSYNC) {
        e.value = ++c->sequence;
        e.timing = timing(t);
    }
    if (send(c->tx, &e, sizeof(e), 0x4000) != sizeof(e)) return -errno;
    if (type == PLUG || c->sequence == 1) LOG("sent %s id=1", type == PLUG ? "hotplug" : "vsync");
    return 0;
}
static int connection(Binder *b, unsigned code, const Parcel *in, Parcel *out) {
    struct channel *c = AIBinder_getUserData(b);
    if (code == 1) {
        if (c->tx >= 0) return -22;
        int pair[2];
        // AF_UNIX, SOCK_SEQPACKET | SOCK_NONBLOCK | SOCK_CLOEXEC.
        if (socketpair(1, 5 | 04000 | 02000000, 0, pair)) {
            LOG("socketpair errno=%d", errno);
            return -errno;
        }
        c->tx = pair[1];
        int rc = AParcel_writeInt32(out, 0);
        if (!rc) rc = AParcel_writeInt32(out, 1);
        // BitTube requires two raw Binder file descriptors, receive end first.
        if (!rc) rc = dup_fd(platform(out), pair[0]);
        if (!rc) rc = dup_fd(platform(out), pair[1]);
        close(pair[0]);
        if (rc) return rc;
        return deliver(c, PLUG, now_ns());
    }
    if (code == 2 || code == 3) {
        if (code == 2) {
            int rate;
            TRY(AParcel_readInt32(in, &rate));
            if (rate < 0) return -22;
            c->rate = rate;
        } else c->once = 1;
        if (!c->next) c->next = now_ns() + PERIOD;
        return 0; // oneway
    }
    if (code == 4) {
        struct timing data = timing(now_ns());
        WORDS(0, 1, PERIOD, 0, 0, 1);
        int64_t values[] = {data.lines[0].id, data.lines[0].deadline, data.lines[0].expected};
        for (int i = 0; i < 3; i++) WORDS((int)values[i], (int)(values[i] >> 32));
        return 0;
    }
    return -74;
}
static int frame_timeout(int64_t t) {
    int64_t remaining = -1;
    for (unsigned i = 0; i < sizeof(channels)/sizeof(*channels); i++) {
        struct channel *c = channels + i;
        if (!c->used || c->tx < 0 || !(c->once || c->rate)) continue;
        if (t >= c->next) {
            int rc = deliver(c, VSYNC, t);
            if (rc && rc != -11) { c->rate = c->once = 0; continue; }
            if (!rc) c->once = 0;
            int64_t step = (int64_t)PERIOD * (c->rate ? c->rate : 1);
            c->next += (1 + (t - c->next) / step) * step;
        }
        if ((c->once || c->rate) && (remaining < 0 || remaining > c->next - t))
            remaining = c->next - t;
    }
    if (remaining < 0) return -1;
    return remaining > 1000000000 ? 1000 : (int)((remaining + 999999) / 1000000);
}
static int display_call(unsigned code, Parcel *out) {
    enum { W = 1280, H = 720, FPS = 0x42700000, DPI = 0x43a00000 };
    LOG("virtual request %u", code);
    switch (code) {
#ifdef R9_CANVAS
    case 1: // ISurfaceComposer.bootFinished: this display has no boot animation.
        LOG("bootFinished");
        WORDS(0);
        break;
#endif
    case 2:
        for (unsigned i = 0; i < sizeof(channels)/sizeof(*channels); ++i) {
            if (channels[i].used) continue;
            channels[i] = (struct channel){.used = 1, .tx = -1};
            Binder *event = AIBinder_new(events, &channels[i]);
            if (!event) { channels[i].used = 0; return -12; }
            int rc = AParcel_writeInt32(out, 0);
            if (!rc) rc = AParcel_writeStrongBinder(out, event);
            AIBinder_decStrong(event);
            return rc;
        }
        return -12;
    case 6: WORDS(0, 1, DISPLAY_ID, 0); break;
    case 7: WORDS(0); return AParcel_writeStrongBinder(out, token);
    case 10: WORDS(0, 1, 20, 0, 0, PERIOD, 0); break;
    case 11: WORDS(0, 1, 28, 0, 0, 1, 12, W, H); break;
    case 12: WORDS(0, 1, 24, 0, 0x40000000, 0, 0, 0); break;
    case 13: case 14:
        // DynamicDisplayInfo, one mode with nested Size and empty HDR types.
        WORDS(0, 1, 136, 1, 1,
              68, 0, 1, 12, W, H, DPI, DPI, 0, FPS, 0, 0, 0, 0, PERIOD, 0, 0,
              0, FPS, 1, 0, 0, 1, 20, 0, 0, 0, 0, 0, 0, 0);
        break;
    case 19: case 22: case 33: case 38: case 39: case 54:
        WORDS(0, 0); break;
    case 47:
        WORDS(0, 1, 92, 0, 0);
        for (int i = 0; i < 2; i++)
            WORDS(1, 36, 1, 12, FPS, FPS, 1, 12, FPS, FPS);
        break;
    case 59: WORDS(0, 2); break;
    default: return -74;
    }
    return 0;
}
