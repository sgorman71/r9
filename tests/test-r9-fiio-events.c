// Host parser tests never subscribe to the host device namespace.
#define R9_HOST
#include "../scripts/fiio/events.c"
#include <assert.h>

int main(void) {
    const char *cd = "../../devices/platform/test/usb2/2-1/host0/scsi_generic/sg1";
    assert(optical(cd, "5\n"));
    assert(!optical(cd, "0\n"));
    assert(!optical(cd, "50"));
    assert(!optical("../../devices/virtual/scsi_generic/sg0", "5"));
    assert(!optical("../../devices/usbdev/host0/scsi_generic/sg0", "5"));
    assert(!optical("/tmp/usb1/scsi_generic/sg0", "5"));
    struct record { struct event e; char name[16]; } records[] = {
        {{1, 0x100, 0, 16}, "sg10"}, {{1, 0x200, 0, 16}, "sg2"}
    };
    unsigned char *p = (unsigned char *)records;
    assert(refresh(p, sizeof(*records)) == 0);
    assert(refresh(p, sizeof(records)) == 1);
    assert(refresh(p, sizeof(records) - 1) == -1);
    records[0].e.mask = OVERFLOW;
    assert(refresh(p, sizeof(*records)) == 1);
    records[1].e.mask = LOST;
    assert(refresh(p, sizeof(records)) == -1);
    return 0;
}
