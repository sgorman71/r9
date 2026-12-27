// ARM64 fixture only. No I/O. Exercise both GPIO banks and failures between calls.
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef struct { uintptr_t reserved[2]; unsigned *map; } Chip;
static unsigned regs[18], calls, fault, wrong;
static Chip chip = {{0,0}, regs};
extern unsigned ramp(unsigned);
extern int latch(Chip *, unsigned, int);
extern int direction(Chip *, unsigned, int);
extern int input_pin(Chip *, unsigned);
extern int init_bus(Chip *);

int write_bus(unsigned *map, unsigned reg, unsigned value) {
    assert(map == regs && reg < 18 && value < 256);
    if (++calls == fault) return -121;
    regs[reg] = value;
    return 0;
}
int read_bus(unsigned *map, unsigned reg, unsigned *out) {
    assert(map == regs && reg == 2);
    if (++calls == fault) return -121;
    *out = regs[reg] ^ wrong;
    return 0;
}
int update(unsigned *map, unsigned reg, unsigned mask, unsigned val,
           void *changed, unsigned async, unsigned force) {
    assert(map == regs && reg >= 2 && reg <= 5);
    assert(!changed && !async && force == 1 && mask <= 255);
    if (++calls == fault) return -121;
    return write_bus(map, reg, (regs[reg] & ~mask) | (mask & val));
}

int main(void) {
    for (unsigned i = 0; i <= 1200; i++) assert(!ramp(i));
    assert(!ramp(UINT32_MAX));
    for (fault = 0; fault <= 8; ++fault) {
        memset(regs, 0x55, sizeof regs);
        calls = 0;
        assert(init_bus(&chip) == (fault ? -121 : 0));
        assert(calls == (fault ? fault : 8));
        if (!fault) {
            assert(!regs[2] && !regs[3] && !regs[4] && !regs[5]);
            assert(regs[6] == 255 && regs[7] == 255 && regs[17] == 16);
        }
    }
    fault = calls = 0;
    wrong = 1;
    assert(init_bus(&chip) == -5 && calls == 2);
    wrong = 0;
    for (unsigned pin = 0; pin < 16; pin++) {
        unsigned bank = 2 + pin/8, bit = 1u << (pin%8);
        unsigned blocked = pin < 8 ? 0x4f : 0;
        for (unsigned prev = 0; prev < 256; prev++) {
            for (int high = 0; high < 2; high++) {
                unsigned expected = (high ? prev | bit : prev & ~bit) & ~blocked;
                regs[bank] = prev;
                assert(!latch(&chip,pin,high) && regs[bank] == expected);
                regs[bank] = prev;
                regs[bank+2] = 255;
                assert(!direction(&chip,pin,high) && regs[bank] == expected);
                assert(regs[bank+2] == (255 ^ bit));
                assert(input_pin(&chip,pin) == ((blocked & bit) ? -1 : 0));
                assert(regs[bank+2] == ((blocked & bit) ? 255 ^ bit : 255));
            }
        }
        for (fault = 1; fault <= 4; fault++) {
            calls = 0;
            regs[bank+2] = 255;
            assert(direction(&chip,pin,1) == -121 && calls == fault);
            assert(regs[bank+2] == 255);
        }
        fault = 0;
    }
    calls = 0;
    assert(latch(&chip,16,1) == -22 && direction(&chip,16,1) == -22);
    assert(input_pin(&chip,UINT32_MAX) == -22 && !calls);
    puts("PASS: 8192 bank cases, direction guards, reset/readback and injected failures");
}
