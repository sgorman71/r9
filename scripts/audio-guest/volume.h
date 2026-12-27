// R9 only. Serialized control events. The caller owns an independent mute
// gate and must close it BEFORE route changes, disconnect, or any operation.
// A verified mixer value is not a measurement of analog output.
#ifndef R9_VOLUME_H
#define R9_VOLUME_H

enum { R9_DAC = 2, R9_SET_CODEC = 3, R9_GET_CODEC = 4,
       R9_GAIN = 2, R9_LEVEL = 4, R9_PO = 3, R9_LOW = 0, R9_STEPS = 120 };

typedef struct {
    unsigned epoch, mode;
    _Bool connected, local, plugged, gate_closed;
} R9Route;

typedef struct {
    void *context;
    R9Route (*snapshot)(void *);
    // Return false on transport, framing, HIDL status or HAL result errors.
    _Bool (*call)(void *, unsigned, const unsigned *, unsigned, unsigned *);
} R9Port;

typedef struct {
    unsigned epoch, step, gain;
    _Bool ready;
} R9Volume;

typedef enum { R9_BLOCKED, R9_ZERO, R9_LEVEL_CONFIRMED } R9Result;

static inline _Bool r9_current(R9Port p, unsigned epoch) {
    R9Route r = p.snapshot(p.context);
    return epoch && r.epoch == epoch && r.mode == R9_PO && r.connected &&
           r.local && r.plugged && r.gate_closed;
}

static inline _Bool r9_read(R9Port p, unsigned epoch, unsigned key, unsigned expected) {
    unsigned actual = ~0u;
    return r9_current(p,epoch) && p.call(p.context,R9_GET_CODEC,&key,1,&actual)
           && actual == expected && r9_current(p,epoch);
}

static inline _Bool r9_level(R9Port p, unsigned epoch, unsigned step) {
    if (step > R9_STEPS) return 0;
    // AudioService converts tenths before dispatch (guide §8.2).
    return r9_current(p,epoch) && p.call(p.context,R9_DAC,&step,1,0)
           && r9_read(p,epoch,R9_LEVEL,step);
}

static inline R9Result r9_block(R9Volume *v) {
    *v = (R9Volume){.epoch=v->epoch};
    return R9_BLOCKED;
}

// Initial boot, mute, reconnect, service restart and route changes all
// invalidate queued input. Never import an Android stream index or saved level.
static inline R9Result r9_begin(R9Volume *v, R9Port p, unsigned epoch) {
    *v = (R9Volume){.epoch=v->epoch};
    if (epoch <= v->epoch) return R9_BLOCKED;
    v->epoch = epoch;
    if (!r9_level(p,epoch,0)) return R9_BLOCKED;
    const unsigned low[] = {R9_GAIN,R9_LOW,0,0};
    if (!r9_current(p,epoch) || !p.call(p.context,R9_SET_CODEC,low,4,0) ||
        !r9_read(p,epoch,R9_GAIN,R9_LOW) || !r9_read(p,epoch,R9_LEVEL,0))
        return R9_BLOCKED;
    *v = (R9Volume){epoch,0,R9_LOW,1};
    return R9_ZERO;
}

// Only deliberate, debounced physical detents. No absolute set, restore,
// acceleration, or gain increase in this first bench build.
static inline R9Result r9_detent(R9Volume *v, R9Port p, unsigned epoch, int delta) {
    if (!v->ready || epoch != v->epoch || (delta != 1 && delta != -1) ||
        v->gain != R9_LOW || v->step > R9_STEPS ||
        !r9_read(p,epoch,R9_GAIN,R9_LOW) || !r9_read(p,epoch,R9_LEVEL,v->step))
        return r9_block(v);
    unsigned next = v->step;
    if (delta > 0 && next < R9_STEPS) ++next;
    if (delta < 0 && next) --next;
    if (next != v->step && (!r9_level(p,epoch,next) ||
                            !r9_read(p,epoch,R9_GAIN,R9_LOW))) {
        // Best effort only, never retry a nonzero write or follow a new route.
        if (next && r9_current(p,epoch)) (void)r9_level(p,epoch,0);
        return r9_block(v);
    }
    v->step = next;
    return next ? R9_LEVEL_CONFIRMED : R9_ZERO;
}
#endif
