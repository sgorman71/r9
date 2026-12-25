// UQ1A.231205.015 android.gui.ISurfaceComposer. The headless guest has no
// tunneled video layers. Each new subscriber gets the initial false state.
#include <stdbool.h>
extern int AParcel_readStrongBinder(const Parcel *, Binder **);
extern bool AIBinder_associateClass(Binder *, const Class *);
extern bool AIBinder_isAlive(const Binder *);
extern int AIBinder_prepareTransaction(Binder *, Parcel **);
extern int AIBinder_transact(Binder *, unsigned, Parcel **, Parcel **, unsigned);
extern int AParcel_writeBool(Parcel *, bool);
extern void AParcel_delete(Parcel *);
#define TUNNEL_INTERFACE "android.gui.ITunnelModeEnabledListener"
enum { ADD_TUNNEL = 44, REMOVE_TUNNEL = 45, TUNNEL_CHANGED = 1, ONEWAY = 1 };
static Class *tunnel_class;
static Binder *listeners[16];

static int notify_disabled(Binder *listener) {
    Parcel *data = 0, *reply = 0;
    TRY(AIBinder_prepareTransaction(listener, &data));
    int rc = AParcel_writeBool(data, false);
    if (!rc) rc = AIBinder_transact(listener, TUNNEL_CHANGED, &data, &reply, ONEWAY);
    if (data) AParcel_delete(data);
    if (reply) AParcel_delete(reply);
    return rc;
}

// Serialized by the display Binder poll loop. Keep one strong reference per
// listener and reclaim dead proxies on subsequent registration/removal.
static int tunnel_call(unsigned code, const Parcel *in, Parcel *out) {
    Binder *listener = 0;
    TRY(AParcel_readStrongBinder(in, &listener));
    if (!listener) return -22;
    Binder **free_slot = 0, **found = 0;
    for (unsigned i = 0; i < sizeof(listeners)/sizeof(*listeners); ++i) {
        Binder **slot = listeners + i;
        if (*slot && !AIBinder_isAlive(*slot)) {
            AIBinder_decStrong(*slot);
            *slot = 0;
        }
        if (*slot == listener) found = slot;
        if (!*slot) free_slot = slot;
    }
    int rc = 0;
    if (code == REMOVE_TUNNEL) {
        if (found) {
            AIBinder_decStrong(*found);
            *found = 0;
            LOG("tunnel listener removed");
        }
    } else if (!found) {
        if (!free_slot) rc = -12;
        else if (!AIBinder_associateClass(listener, tunnel_class)) rc = -22;
        else rc = notify_disabled(listener);
        if (!rc) {
            *free_slot = listener;
            listener = 0;
            LOG("tunnel listener added enabled=0");
        }
    }
    if (listener) AIBinder_decStrong(listener);
    if (rc) { LOG("tunnel listener error=%d", rc); return rc; }
    return AParcel_writeInt32(out, 0);
}
