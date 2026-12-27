// Deterministic mixer model. All numbers are indices, never sound levels.
#include <assert.h>
#include <stdio.h>
#include "volume.h"

typedef struct {
    R9Route route;
    unsigned level, gain, calls, writes, fail, change, bad_read;
    int invalid_write;
} Mixer;

static R9Route route(void *context) {
    return ((Mixer *)context)->route;
}

static _Bool command(void *context, unsigned code, const unsigned *args,
                     unsigned count, unsigned *out) {
    Mixer *m = context;
    unsigned i = ++m->calls;
    if (m->route.mode != 3 || !m->route.connected || !m->route.gate_closed)
        m->invalid_write = 1;
    if (code == 4) {
        assert(count == 1 && out && (*args == 2 || *args == 4));
        *out = *args == 2 ? m->gain : m->level;
        if (i == m->bad_read) *out = ~0u;
    } else {
        assert(!out);
        m->writes++;
        if (code == 2) {
            assert(count == 1 && *args <= 120);
            assert(!*args || (!m->gain && *args <= m->level + 1));
            m->level = *args;
        } else {
            assert(code == 3 && count == 4 && args[0] == 2 && !args[1] &&
                   !args[2] && !args[3] && !m->level);
            m->gain = 0;
        }
    }
    if (i == m->change) {
        m->route.mode = 2;
        m->route.epoch++;
    }
    return i != m->fail; // fail even after the simulated mixer accepted a write
}

static Mixer fresh(void) {
    return (Mixer){.route={1,3,1,1,1,1}, .gain=2, .level=100};
}

int main(void) {
    Mixer m = fresh();
    R9Port port = {&m,route,command};
    R9Volume v = {0};
    assert(!r9_level(port,1,121) && !r9_level(port,1,1200) && !m.calls);
    assert(r9_detent(&v,port,1,1) == R9_BLOCKED && !m.calls);
    assert(r9_begin(&v,port,1) == R9_ZERO && !m.level && !m.gain);
    for (unsigned n=1; n<=120; n++) {
        assert(r9_detent(&v,port,1,1) == R9_LEVEL_CONFIRMED);
        assert(m.level == n);
    }
    unsigned writes = m.writes;
    assert(r9_detent(&v,port,1,1) == R9_LEVEL_CONFIRMED && m.writes==writes);
    for (unsigned n=120; n; n--) {
        assert(r9_detent(&v,port,1,-1) == (n==1 ? R9_ZERO : R9_LEVEL_CONFIRMED));
        assert(m.level == (n-1));
    }
    writes = m.writes;
    assert(r9_detent(&v,port,1,-1) == R9_ZERO && m.writes==writes);

    for (unsigned i=0; i<10; i++) {
        m=fresh();
        v=(R9Volume){0};
        switch (i) {
        case 0: case 1: case 2: case 4: m.route.mode=i; break;
        case 3: m.route.mode=~0u; break;
        case 5: m.route.plugged=0; break;
        case 6: m.route.local=0; break;
        case 7: m.route.connected=0; break;
        case 8: m.route.gate_closed=0; break;
        case 9: m.route.epoch=2; break;
        }
        assert(r9_begin(&v,port,1)==R9_BLOCKED && !m.calls);
    }
    for (unsigned fault=0; fault<3; fault++) {
        for (unsigned i=1; i<=10; i++) {
            if (fault==2 && (i==1 || i==3 || i==8)) continue; // writes
            m=fresh();
            v=(R9Volume){0};
            if (!fault) m.fail=i;
            if (fault==1) m.change=i;
            if (fault==2) m.bad_read=i;
            R9Result result=r9_begin(&v,port,1);
            if (i>5) {
                assert(result==R9_ZERO);
                result=r9_detent(&v,port,1,1);
            }
            assert(result==R9_BLOCKED && !v.ready && !m.invalid_write);
            assert(m.calls==(fault!=1 && i>=8 ? i+2 : i));
            assert(r9_detent(&v,port,1,1)==R9_BLOCKED);
            if (fault!=1 && i>=8) assert(!m.level);
        }
    }
    for (int i=0; i<6; i++) {
        m=fresh();
        v=(R9Volume){0};
        assert(r9_begin(&v,port,1)==R9_ZERO);
        assert(r9_detent(&v,port,1,1)==R9_LEVEL_CONFIRMED);
        writes=m.writes;
        if (i==0) m.gain=2;
        if (i==1) m.level=99;
        if (i==2) m.route.epoch++;
        if (i==3) m.route.plugged=0;
        assert(r9_detent(&v,port,1,i==4 ? 8 : i==5 ? 0 : 1)==R9_BLOCKED);
        assert(m.writes==writes);
        m.route=(R9Route){2,3,1,1,1,1};
        assert(r9_begin(&v,port,2)==R9_ZERO && !m.level && !m.gain);
        assert(r9_detent(&v,port,1,1)==R9_BLOCKED);
        assert(r9_begin(&v,port,2)==R9_BLOCKED);
    }
    puts("PASS: 240 steps, bounds, 10 route guards, 27 injected faults, 6 reset cases");
}
