// Separate client process. Call the unmodified libgui shipped by the pinned GSI.
extern char *getenv(const char *);
extern void _exit(int) __attribute__((noreturn));
extern void receiver_init(void *, int, const unsigned *, void **)
    __asm__("_ZN7android20DisplayEventReceiverC1ENS_3gui16ISurfaceComposer11VsyncSourceENS_3ftl5FlagsINS2_17EventRegistrationEEERKNS_2spINS_7IBinderEEE");
extern void receiver_destroy(void *) __asm__("_ZN7android20DisplayEventReceiverD1Ev");
extern int receiver_check(void *) __asm__("_ZNK7android20DisplayEventReceiver9initCheckEv");
extern int receiver_fd(void *) __asm__("_ZNK7android20DisplayEventReceiver5getFdEv");
extern int receiver_request(void *) __asm__("_ZN7android20DisplayEventReceiver16requestNextVsyncEv");
extern int receiver_rate(void *, unsigned) __asm__("_ZN7android20DisplayEventReceiver12setVsyncRateEj");
extern long receiver_read(void *, struct event *, unsigned long)
    __asm__("_ZN7android20DisplayEventReceiver9getEventsEPNS0_5EventEm");

static int check_events(void *receiver) {
    int status = receiver_check(receiver);
    if (status) return status;
    struct pollfd fd = {.fd = receiver_fd(receiver), .events = 1};
    int64_t last = 0;
    for (int i = 0; i < 4; i++) {
        if (i == 1) TRY(receiver_request(receiver));
        if (i == 2) TRY(receiver_rate(receiver, 2));
        struct event e;
        if (poll(&fd, 1, 5000) <= 0 || receiver_read(receiver, &e, 1) != 1) return -1;
        if (e.display != DISPLAY_ID || e.timestamp <= last) return -2;
        if (i == 0) {
            if (e.type != PLUG || !e.value) return -3;
        } else {
            if (e.type != VSYNC || e.timing.interval != PERIOD || e.timing.length != 1 ||
                e.timing.lines[0].expected <= e.timestamp) return -4;
        }
        LOG("client received %s sequence=%u", i ? "vsync" : "hotplug", e.value);
        last = e.timestamp;
    }
    return receiver_rate(receiver, 0);
}
static void run_probe(void) {
    uint64_t receiver[8] = {0};
    void *layer = 0;
    const unsigned flags = 0;
    receiver_init(receiver, 0, &flags, &layer);
    int rc = check_events(receiver);
    receiver_destroy(receiver);
    LOG("libgui receiver check status=%d", rc);
    _exit(rc ? 1 : 0);
}
