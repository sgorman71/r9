// Guest-only identity for SurfaceControl. No buffers, fences or composition.
extern int AParcel_readString(const Parcel *, void *, bool (*)(void *, int, char **));
extern int AParcel_writeString(Parcel *, const char *, int);
extern int AParcel_getDataPosition(const Parcel *);
extern int AParcel_setDataPosition(const Parcel *, int);
static Class *client_class, *layer_class;
struct layer_name { char text[1024]; int length; };
static bool allocate_name(void *arg, int length, char **buffer) {
    struct layer_name *name = arg;
    if (length < 1 || length > (int)sizeof(name->text)) return false;
    name->length = length - 1; // NDK allocation includes the terminator
    *buffer = name->text;
    return true;
}
static int write_handle(Parcel *out, Class *cls) {
    Binder *handle = AIBinder_new(cls, 0);
    if (!handle) return -12;
    int rc = AParcel_writeStrongBinder(out, handle);
    AIBinder_decStrong(handle);
    return rc;
}
static int layer_call(Binder *b, unsigned code, const Parcel *in, Parcel *out) {
    (void)b;
    if (code != 1) return -74;
    static unsigned sequence;
    struct layer_name name;
    TRY(AParcel_readString(in, &name, allocate_name));
    // Pinned CreateSurfaceResult: sized parcelable, handle, ID, name, transform hint.
    WORDS(0, 1);
    int start = AParcel_getDataPosition(out);
    WORDS(0);
    TRY(write_handle(out, layer_class));
    WORDS((int)++sequence);
    TRY(AParcel_writeString(out, name.text, name.length));
    WORDS(0);
    int end = AParcel_getDataPosition(out);
    TRY(AParcel_setDataPosition(out, start));
    WORDS(end - start);
    TRY(AParcel_setDataPosition(out, end));
    LOG("created headless layer id=%u", sequence);
    return 0;
}
