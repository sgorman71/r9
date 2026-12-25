// Validate the guest's two metadata responses without a Binder driver.
#include <assert.h>
#include <string.h>
#define R9_COMPOSITION
#define _start display_start
#include "../scripts/framework-guest/display.c"
#undef _start
struct AParcel { int count; int data[7]; };
struct AIBinder { int unused; };

int __android_log_print(int level, const char *tag, const char *format, ...) {
    assert(level == 4 && !strcmp(tag, "R9Display") && format);
    return 0;
}
int AParcel_writeInt32(Parcel *out, int value) {
    if (out->count == 7) return -12;
    out->data[out->count++] = value;
    return 0;
}

int main(void) {
    Binder modern = {0}, legacy = {0};
    aidl = &modern;
    Parcel out = {0};
    assert(transact(&legacy, 34, 0, &out) == -74);
    assert(transact(&modern, 7, 0, &out) == -74);
    assert(out.count == 0);
    assert(transact(&modern, 6, 0, &out) == 0);
    assert(out.count == 2 && out.data[0] == 0 && out.data[1] == 0);
    out.count = 0;
    assert(transact(&modern, 34, 0, &out) == 0);
    const int expected[] = {0, 1, 20, 142671872, 1, 142671872, 1};
    assert(out.count == 7 && !memcmp(expected, out.data, sizeof(expected)));
    assert(transact(&modern, 34, 0, &out) == -12);
    return 0;
}
