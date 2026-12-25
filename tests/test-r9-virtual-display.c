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

struct AIBinder { void *data; };
struct AParcel { int n, words[64], nfds, fds[2]; Binder *object; };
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
    if (!in->n) return -22;
    *v = in->words[0];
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
void AIBinder_decStrong(Binder *b) { assert(b == &ref); ++releases; }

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
    rate.words[0] = -1;
    assert(connection(&ref, 2, &rate, 0) == -22);
    rate.words[0] = 2;
    assert(connection(&ref, 2, &rate, 0) == 0);
    due = c->next;
    assert(frame_timeout(due) == 34 && c->next == due + 2 * PERIOD);
    assert(receive_event(fd).value == 2);
    assert(frame_timeout(due + 9 * PERIOD) == 17);
    assert(receive_event(fd).value == 3);
    assert(recv(fd, &e, sizeof(e), 0) == -1 && errno == EAGAIN);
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
    return 0;
}
