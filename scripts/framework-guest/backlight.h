// Pinned Android 14 ISurfaceComposer. All state belongs to the single
// headless display and is serialized by the Binder polling loop.
extern int AParcel_readFloat(const Parcel *, float *);
extern int AIBinder_getCallingPid(void);
enum { POWER_MODE = 9, BRIGHTNESS_SUPPORT = 48, SET_BRIGHTNESS = 49 };
struct brightness {
    float sdr, sdr_nits, level, nits;
};
static struct {
    int mode;
    struct brightness requested;
    float effective;
} backlight;

static bool valid_level(float f) {
    // Android uses -1 for BRIGHTNESS_OFF. Zero is a valid minimum.
    return f == -1 || (f >= 0 && f <= 1);
}

static int backlight_call(unsigned code, const Parcel *in, Parcel *out) {
    Binder *display = 0;
    TRY(AParcel_readStrongBinder(in, &display));
    if (!display) return -22;
    bool matches = display == token;
    AIBinder_decStrong(display);
    if (!matches) return -22;
    int pid = AIBinder_getCallingPid();
    if (code == BRIGHTNESS_SUPPORT) {
        WORDS(0, 1);
        LOG("backlight support pid=%d", pid);
        return 0;
    }
    if (code == POWER_MODE) {
        int mode;
        TRY(AParcel_readInt32(in, &mode));
        // OFF, DOZE, ON, DOZE_SUSPEND, ON_SUSPEND
        if (mode < 0 || mode > 4) return -22;
        backlight.mode = mode;
    } else if (code == SET_BRIGHTNESS) {
        int present, size;
        TRY(AParcel_readInt32(in, &present));
        TRY(AParcel_readInt32(in, &size));
        if (present != 1 || size != 20) return -22;
        struct brightness b;
        TRY(AParcel_readFloat(in, &b.sdr));
        TRY(AParcel_readFloat(in, &b.sdr_nits));
        TRY(AParcel_readFloat(in, &b.level));
        TRY(AParcel_readFloat(in, &b.nits));
        // The uncalibrated guest uses normalized levels only. Nits may be unknown.
        if (!valid_level(b.level) || !valid_level(b.sdr)) return -22;
        backlight.requested = b;
    } else return -74;
    float level = backlight.requested.level;
    backlight.effective = backlight.mode && level > 0 ? level : 0;
    TRY(AParcel_writeInt32(out, 0));
    LOG("backlight %s pid=%d mode=%d requested=%.6f effective=%.6f",
        code == POWER_MODE ? "power" : "brightness", pid, backlight.mode,
        (double)level, (double)backlight.effective);
    return 0;
}
