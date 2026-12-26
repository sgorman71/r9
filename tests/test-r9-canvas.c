// Host-only ABI doubles. Exercise the real buffer ownership and pixel serializer.
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define open mock_open
#define read mock_read
#define close mock_close
#define pthread_create mock_create
#define pthread_detach mock_detach
#define usleep mock_usleep
#include "../scripts/framework-guest/canvas.c"

int mock_open(const char *path, int flags, ...) {
    assert(!strcmp(path, "/proc/self/cmdline") && !flags);
    return -1;
}
long mock_read(int fd, void *buf, unsigned long len) {
    (void)fd; (void)buf; (void)len;
    abort();
}
int mock_close(int fd) { (void)fd; abort(); }
int mock_create(unsigned long *id, const void *attr, void *(*run)(void *), void *arg) {
    assert(!attr);
    *id = 1;
    run(arg);
    return 0;
}
int mock_detach(unsigned long id) { assert(id == 1); return 0; }
int mock_usleep(unsigned delay) { assert(delay == 60000); return 0; }

static int w = 1280, h = 720, acquired, rows, dirty_calls;
static const char *app = "com.android.launcher3";
const char *getprogname(void) { return app; }
int ANativeWindow_getWidth(void *win) { assert(win); return w; }
int ANativeWindow_getHeight(void *win) { assert(win); return h; }
void ANativeWindow_acquire(void *win) { assert(win); ++acquired; }
void *ACanvas_getNativeHandleFromJava(Env env, Object canvas) { assert(env); return canvas; }
int ACanvas_setBuffer(void *canvas, const Buffer *buffer, int space) {
    if (buffer) {
        assert(space == 0x08810000 && buffer->format == 1 && buffer->stride == w);
        assert(buffer->width == w && buffer->height == h);
    }
    *(const Buffer **)canvas = buffer;
    return 1;
}
static void set_rect(Env env, Object dirty, Object method, ...) {
    assert(env && dirty && method == rect_set);
    va_list ap;
    va_start(ap, method);
    assert(va_arg(ap, int) == 0 && va_arg(ap, int) == 0);
    assert(va_arg(ap, int) == w && va_arg(ap, int) == h);
    va_end(ap);
    ++dirty_calls;
}
int __android_log_print(int priority, const char *tag, const char *fmt, ...) {
    assert(priority == 4);
    if (!strcmp(tag, "R9Frame")) {
        va_list ap;
        va_start(ap, fmt);
        unsigned frame = va_arg(ap, unsigned);
        int y = va_arg(ap, int);
        const char *row = va_arg(ap, const char *);
        assert(frame && y == rows % 180 && strlen(row) == 1920);
        assert(!strncmp(row, "123456", 6) && !strcmp(row + 1914, "123456"));
        va_end(ap);
        ++rows;
    }
    return 0;
}
int main(void) {
    void *table[62] = {[61] = set_rect};
    Table env = table;
    const Buffer *canvas = NULL;
    int64_t id = (intptr_t)&canvas;
    assert((uintptr_t)native_window(id) == (uintptr_t)&canvas + 16);
    for (int n = 0; n < 5; ++n) {
        if (!n) app = "com.android.settings";
        else app = "com.android.launcher3";
        assert(lock_canvas(&env, NULL, id, &canvas, &canvas) == id);
        assert(canvas && canvas->bits && !canvas->bits[0]);
        for (int i = 1; i < w*h; ++i) canvas->bits[i] = 0xff563412;
        post_canvas(&env, NULL, id, &canvas);
        assert(!canvas && rows == (n < 3 ? n : 3) * 360);
    }
    assert(dirty_calls == 5 && acquired == 5);
    w = 2049;
    assert(!lock_canvas(&env, NULL, id, &canvas, NULL));
    w = 0;
    assert(!lock_canvas(&env, NULL, id, &canvas, NULL));
    w = h = 1;
    const Buffer *buffers[13] = {0};
    for (int i = 0; i < 12; ++i)
        assert(lock_canvas(&env, NULL, (intptr_t)&buffers[i], &buffers[i], NULL));
    assert(!lock_canvas(&env, NULL, (intptr_t)&buffers[12], &buffers[12], NULL));
    for (int i = 11; i >= 0; --i) post_canvas(&env, NULL, (intptr_t)&buffers[i], &buffers[i]);
    return 0;
}
