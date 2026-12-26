// Android arm64. Watch only the kernel-managed device namespace. Never open an sg device.
#include <stddef.h>
#include <stdint.h>
#ifdef R9_HOST
#include <string.h>
#else
extern int strncmp(const char *, const char *, size_t), strcmp(const char *, const char *);
extern char *strstr(const char *, const char *);
extern void *memcpy(void *, const void *, size_t);
#endif

static int optical(const char *link, const char *type) {
    if (strncmp(link, "../../devices/", 14) || strstr(link + 6, "/../")) return 0;
    const char *p = strstr(link, "/usb");
    if (!p) return 0;
    p += 4;
    if (*p < '0' || *p > '9') return 0;
    while (*p >= '0' && *p <= '9') ++p;
    return *p == '/' && strstr(p, "/scsi_generic/sg") &&
           (!strcmp(type, "5\n") || !strcmp(type, "5"));
}

struct event {
    int32_t wd;
    uint32_t mask, cookie, len;
};

enum { CHANGES = 0x3c0, OVERFLOW = 0x4000, LOST = 0x8000 | 0x2000 | 0xc00 };

static int refresh(const unsigned char *buf, size_t len) {
    int dirty = 0;
    while (len) {
        struct event e;
        if (len < sizeof(e)) return -1;
        memcpy(&e, buf, sizeof(e));
        buf += sizeof(e);
        len -= sizeof(e);
        if (e.len > len || (e.mask & LOST)) return -1;
        if (e.mask & OVERFLOW) dirty = 1;
        if ((e.mask & CHANGES) && e.len >= 4 && buf[0] == 's' && buf[1] == 'g' &&
            buf[2] >= '0' && buf[2] <= '2' && !buf[3]) dirty = 1;
        buf += e.len;
        len -= e.len;
    }
    return dirty;
}

#ifndef R9_HOST
// Bionic ABI, no host libc or NDK headers needed.
extern int inotify_init1(int), inotify_add_watch(int, const char *, uint32_t);
extern int access(const char *, int);
extern long read(int, void *, size_t), readlink(const char *, char *, size_t);
extern int open(const char *, int, ...), close(int), *__errno(void);
extern int __system_property_set(const char *, const char *);
extern void _exit(int) __attribute__((noreturn));

static int scan(void) {
    int mask = 0;
    for (int i = 0; i < 3; ++i) {
        char node[] = "/dev/sg0";
        node[7] = '0' + i;
        if (access(node, 0) < 0) {
            if (*__errno() == 2) continue;
            return -1;
        }
        char path[] = "/sys/class/scsi_generic/sg0/device/type";
        const size_t end = sizeof("/sys/class/scsi_generic/sg0") - 1;
        path[end - 1] = '0' + i;
        path[end] = 0;
        char link[1024], type[16];
        long n = readlink(path, link, sizeof(link));
        if (n < 0 && *__errno() == 2) continue;
        if (n <= 0 || n >= (long)sizeof(link)) return -1;
        link[n] = 0;
        path[end] = '/';
        int fd = open(path, 0);
        if (fd < 0 && *__errno() == 2) continue;
        if (fd < 0) return -1;
        n = read(fd, type, sizeof(type));
        close(fd);
        if (n <= 0 || n >= (long)sizeof(type)) return -1;
        type[n] = 0;
        if (optical(link, type)) mask |= 1 << i;
    }
    return mask;
}

void _start(void) {
    int fd = inotify_init1(0);
    if (fd < 0 || inotify_add_watch(fd, "/dev", CHANGES | 0xc00) < 0) _exit(1);
    int previous = -1;
    for (;;) {
        // Subscribe before the initial scan. Recover dropped notifications by
        // rebuilding the mask from sysfs, never from a caller-supplied path.
        int mask = scan();
        if (mask < 0) _exit(2);
        if (mask != previous) {
            char value[] = {(char)('0' + mask), 0};
            if (__system_property_set("vendor.fiio.cd.mask", value)) _exit(3);
            previous = mask;
        }
        int change;
        do {
            unsigned char buf[4096];
            long n = read(fd, buf, sizeof(buf));
            if (n <= 0) _exit(4);
            change = refresh(buf, (size_t)n);
            if (change < 0) _exit(5);
        } while (!change);
    }
}
#endif
