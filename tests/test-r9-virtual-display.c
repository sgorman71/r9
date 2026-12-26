// Use real local sockets and a test parcel to check display lifecycle and timing.
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdarg.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#define R9_HOST
#define R9_COMPOSITION
#define R9_VIRTUAL
#define _start display_start
#include "../scripts/framework-guest/display.c"
#undef _start

struct AIBinder { void *data; int refs, dead, invalid; };
struct AParcel { int n, cursor, words[64], nfds, fds[2]; Binder *object; };
static Binder ref;
static unsigned releases;

int __android_log_print(int priority, const char *tag, const char *fmt, ...) {
    assert(priority == 4 && !strcmp(tag, "R9Display") && fmt);
    return 0;
}
void *platform(Parcel *p) { return p; }
int dup_fd(void *parcel, int fd) {
    Parcel *p = parcel;
    assert(p->nfds < 2);
    int copy = dup(fd);
    assert(copy >= 0);
    p->fds[p->nfds++] = copy;
    return 0;
}
int AParcel_writeInt32(Parcel *p, int value) {
    assert(p->n < 64);
    p->words[p->n++] = value;
    return 0;
}
int AParcel_readInt32(const Parcel *in, int *v) {
    if (in->cursor >= in->n) return -22;
    *v = in->words[((Parcel *)in)->cursor++];
    return 0;
}
Binder *AIBinder_new(const Class *cls, void *data) {
    assert(cls == events);
    ref.data = data;
    return &ref;
}
int AParcel_writeStrongBinder(Parcel *out, Binder *object) {
    out->object = object;
    return 0;
}
void *AIBinder_getUserData(Binder *b) { return b->data; }
void AIBinder_decStrong(Binder *b) {
    if (b == &ref) ++releases;
    else { assert(b->refs > 0); --b->refs; }
}

int AParcel_getDataPosition(const Parcel *p) { return 4 * p->n; }
int AParcel_setDataPosition(const Parcel *p, int offset) {
    assert(offset >= 0 && offset <= 256 && !(offset % 4));
    ((Parcel *)p)->n = offset / 4;
    return 0;
}
int AParcel_readString(const Parcel *in, void *context, bool (*allocate)(void *, int, char **)) {
    char *buffer;
    if (!allocate(context, in->words[0], &buffer)) return -22;
    assert(in->words[0] == 4);
    memcpy(buffer, "abc", 4);
    return 0;
}
int AParcel_writeString(Parcel *p, const char *s, int length) {
    assert(length == 3 && !strcmp(s, "abc"));
    return AParcel_writeInt32(p, length);
}
int AIBinder_getCallingPid(void) { return 123; }
int AParcel_readFloat(const Parcel *in, float *v) {
    int bits;
    TRY(AParcel_readInt32(in, &bits));
    memcpy(v, &bits, sizeof(bits));
    return 0;
}
static int panel_request(unsigned code, Parcel in) {
    Parcel out = {0};
    int rc = transact(aidl, code, &in, &out);
    if (in.object) assert(!in.object->refs);
    if (rc) assert(out.n == 0);
    else {
        assert(!out.words[0] && out.n == (code == 48 ? 2 : 1));
        if (code == 48) assert(out.words[1] == 1);
    }
    return rc;
}
static Parcel brightness_request(float sdr, float level) {
    Parcel in = {.object = token, .n = 6, .words = {1, 20}};
    float values[] = {sdr, -1, level, -1};
    memcpy(in.words + 2, values, sizeof(values));
    return in;
}
static void test_backlight(void) {
    Binder panel = {0}, other = {0};
    token = &panel;
    Parcel power = {.object = token, .n = 1, .words = {2}};
    assert(panel_request(48, (Parcel){0}) == -22);
    assert(panel_request(48, (Parcel){.object = &other}) == -22);
    assert(!panel_request(48, (Parcel){.object = token}));
    assert(!panel_request(49, brightness_request(.25f, .75f)));
    assert(!backlight.effective && backlight.requested.level == .75f);
    for (int mode = 4; mode >= 0; --mode) {
        power.words[0] = mode;
        assert(!panel_request(9, power) && backlight.mode == mode);
        assert(backlight.effective == (mode ? .75f : 0));
    }
    power.words[0] = 2;
    assert(!panel_request(9, power) && backlight.effective == .75f);
    power.words[0] = 5;
    assert(panel_request(9, power) == -22 && backlight.mode == 2);
    Parcel invalid = brightness_request(.25f, .5f);
    invalid.n--;
    assert(panel_request(49, invalid) == -22);
    invalid.n++;
    invalid.words[1] = 16;
    assert(panel_request(49, invalid) == -22);
    invalid.words[1] = 20;
    invalid.words[0] = 0;
    assert(panel_request(49, invalid) == -22);
    assert(panel_request(49, brightness_request(-.5f, .5f)) == -22);
    assert(panel_request(49, brightness_request(.5f, 1.01f)) == -22);
    assert(panel_request(49, brightness_request(.5f, __builtin_nanf(""))) == -22);
    assert(backlight.effective == .75f && backlight.requested.sdr == .25f);
    assert(!panel_request(49, brightness_request(1, 1)) && backlight.effective == 1);
    assert(!panel_request(49, brightness_request(0, 0)) && !backlight.effective);
    assert(!panel_request(49, brightness_request(-1, -1)) && !backlight.effective);
    token = 0;
}
static void test_layers(void) {
    Parcel in = {0}, out = {0};
    assert(!transact(aidl, 3, &in, &out) && out.object == &ref && !out.words[0]);
    assert(layer_call(&ref, 5, &in, &out) == -74);
    assert(layer_call(&ref, 1, &in, &out) == -22);
    in.words[0] = 1025;
    assert(layer_call(&ref, 1, &in, &out) == -22);
    in.words[0] = 4;
    for (int i = 1; i <= 2; i++) {
        Parcel result = {0};
        assert(!layer_call(&ref, 1, &in, &result));
        assert(!result.words[0] && result.words[1] == 1 && result.object == &ref);
        assert(result.words[2] == 4 * (result.n - 2) && result.words[3] == i);
        assert(result.words[4] == 3 && !result.words[5]);
    }
    assert(releases == 103);
}
static Parcel notification;
static int callback_error, notifications;
int AParcel_readStrongBinder(const Parcel *p, Binder **b) {
    *b = p->object;
    if (*b) ++(*b)->refs;
    return 0;
}
bool AIBinder_isAlive(const Binder *b) { return !b->dead; }
bool AIBinder_associateClass(Binder *b, const Class *cls) {
    assert(cls == tunnel_class);
    return !b->invalid;
}
int AIBinder_prepareTransaction(Binder *b, Parcel **data) {
    assert(b->refs);
    notification.n = 0;
    *data = &notification;
    return 0;
}
int AParcel_writeBool(Parcel *p, bool value) { return AParcel_writeInt32(p, value); }
void AParcel_delete(Parcel *p) { assert(p == &notification); }
int AIBinder_transact(Binder *b, unsigned code, Parcel **in, Parcel **out, unsigned flags) {
    assert(b->refs && code == 1 && flags == 1 && !*out);
    assert((*in)->n == 1 && !(*in)->words[0]);
    *in = 0;
    ++notifications;
    return callback_error;
}
static int request(Binder *client, unsigned code) {
    Parcel in = {.object = client}, out = {0};
    int rc = transact(aidl, code, &in, &out);
    if (!rc) assert(out.n == 1 && out.words[0] == 0);
    else assert(!out.n);
    return rc;
}
static void test_tunnel(void) {
    Binder clients[17] = {0};
    Binder *a = clients;
    assert(request(0, 44) == -22);
    a->invalid = 1;
    assert(request(a, 44) == -22 && !a->refs);
    a->invalid = 0;
    callback_error = -32;
    assert(request(a, 44) == -32 && !a->refs);
    callback_error = 0;
    assert(!request(a, 44) && a->refs == 1);
    assert(!request(a, 44) && a->refs == 1 && notifications == 2);
    assert(!request(a, 45) && !a->refs);
    assert(!request(a, 45) && !a->refs);
    for (int i = 0; i < 16; ++i) assert(!request(clients+i, 44));
    assert(request(clients+16, 44) == -12 && !clients[16].refs);
    a->dead = 1;
    assert(!request(clients+16, 44) && !a->refs);
    for (int i = 1; i <= 16; ++i) {
        assert(clients[i].refs == 1);
        assert(!request(clients+i, 45) && !clients[i].refs);
    }
    assert(notifications == 19);
}
static struct event receive_event(int fd) {
    struct event e;
    assert(recv(fd, &e, sizeof(e), MSG_TRUNC) == 216);
    assert(e.display == 1 && e.timestamp > 0);
    return e;
}
static void test_connection(void) {
    Parcel reply = {0}, tube = {0}, rate = {0};
    assert(display_call(2, &reply) == 0 && reply.object == &ref);
    struct channel *c = ref.data;
    assert(c->used && c->tx == -1);
    assert(connection(&ref, 1, 0, &tube) == 0);
    assert(tube.n == 2 && !tube.words[0] && tube.words[1] == 1 && tube.nfds == 2);
    int fd = tube.fds[0];
    assert(fcntl(fd, F_GETFL) & O_NONBLOCK);
    assert(connection(&ref, 1, 0, &tube) == -22);
    struct event e = receive_event(fd);
    assert(e.type == PLUG && e.value == 1 && frame_timeout(now_ns()) == -1);
    assert(connection(&ref, 3, 0, 0) == 0);
    int64_t due = c->next;
    assert(frame_timeout(due - 1) == 1);
    assert(frame_timeout(due) == -1);
    e = receive_event(fd);
    assert(e.type == VSYNC && e.value == 1 && e.timing.length == 1);
    assert(e.timing.lines[0].deadline > due && e.timing.lines[0].expected == due + PERIOD);
    assert(connection(&ref, 2, &rate, 0) == -22);
    rate.n = 1;
    rate.cursor = 0;
    rate.words[0] = -1;
    assert(connection(&ref, 2, &rate, 0) == -22);
    rate.cursor = 0;
    rate.words[0] = 2;
    assert(connection(&ref, 2, &rate, 0) == 0);
    due = c->next;
    assert(frame_timeout(due) == 34 && c->next == due + 2 * PERIOD);
    assert(receive_event(fd).value == 2);
    assert(frame_timeout(due + 9 * PERIOD) == 17);
    assert(receive_event(fd).value == 3);
    assert(recv(fd, &e, sizeof(e), 0) == -1 && errno == EAGAIN);
    rate.cursor = 0;
    rate.words[0] = 0;
    assert(!connection(&ref, 2, &rate, 0));
    assert(frame_timeout(due + 12 * PERIOD) == -1);
    Parcel latest = {0};
    assert(!connection(&ref, 4, 0, &latest));
    assert(latest.n == 12 && latest.words[2] == PERIOD && latest.words[5] == 1);
    assert(connection(&ref, 5, 0, 0) == -74);
    close(fd);
    close(tube.fds[1]);
    assert(!connection(&ref, 3, 0, 0));
    assert(frame_timeout(c->next) == -1);
    int tx = c->tx;
    release(c);
    assert(!c->used && fcntl(tx, F_GETFD) == -1 && errno == EBADF);
}
int main(void) {
    Binder service = {0}, legacy = {0};
    aidl = &service;
    test_tunnel();
    Parcel boot = {0};
#ifdef R9_CANVAS
    assert(!transact(aidl, 1, 0, &boot) && boot.n == 1 && !boot.words[0]);
#else
    assert(transact(aidl, 1, 0, &boot) == -74);
#endif
    Parcel ids = {0};
    assert(transact(&legacy, 6, 0, &ids) == -74);
    assert(!transact(aidl, 6, 0, &ids) && ids.n == 4 && ids.words[1] == 1 && ids.words[2] == 1);
    int codes[] = {10, 11, 12, 13, 14, 34, 47};
    for (unsigned i = 0; i < sizeof(codes)/sizeof(*codes); ++i) {
        Parcel p = {0};
        assert(!transact(aidl, codes[i], 0, &p));
        assert(!p.words[0] && p.words[1] == 1 && p.words[2] == 4 * (p.n - 2));
        if (codes[i] == 13) {
            assert(p.words[5] == 68 && p.words[9] == 1280 && p.words[10] == 720);
            assert(p.words[14] == 0x42700000);
        }
    }
    for (int i = 0; i < 100; ++i) test_connection();
    assert(releases == 100);
    test_layers();
    test_backlight();
    return 0;
}
