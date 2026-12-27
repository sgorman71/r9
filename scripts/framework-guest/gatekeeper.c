// Disposable QEMU guest only. Make the hardware endpoint discoverable by the
// real GSI gatekeeperd without providing any credentials or accepting requests.
typedef struct AIBinder Binder;
typedef struct AIBinder_Class Class;
typedef struct AParcel Parcel;
typedef struct AStatus Status;
extern Class *AIBinder_Class_define(const char *, void *(*)(void *), void (*)(void *),
                                   int (*)(Binder *, unsigned, const Parcel *, Parcel *));
extern Binder *AIBinder_new(const Class *, void *);
extern void AIBinder_markVintfStability(Binder *);
extern int AServiceManager_addService(Binder *, const char *);
extern void ABinderProcess_joinThreadPool(void);
extern Status *AStatus_fromExceptionCode(int);
extern void AStatus_delete(Status *);
extern int AParcel_writeStatusHeader(Parcel *, const Status *);
extern int __android_log_print(int,const char *,const char *,...);
extern void _exit(int) __attribute__((noreturn));
static void *create(void *arg) { return arg; }
static void destroy(void *arg) { (void)arg; }
static int unsupported(Binder *b, unsigned code, const Parcel *in, Parcel *out) {
    (void)b;
    (void)in;
    __android_log_print(4,"R9Gate","unsupported method %u",code);
    Status *status=AStatus_fromExceptionCode(-7); // EX_UNSUPPORTED_OPERATION
    int rc=AParcel_writeStatusHeader(out,status);
    AStatus_delete(status);
    return rc;
}
#define INTERFACE "android.hardware.gatekeeper.IGatekeeper"
void _start(void) {
    Class *cls=AIBinder_Class_define(INTERFACE,create,destroy,unsupported);
    if (!cls) _exit(1);
    Binder *service=AIBinder_new(cls,0);
    if (!service) _exit(2);
    AIBinder_markVintfStability(service);
    int rc=AServiceManager_addService(service,INTERFACE "/default");
    __android_log_print(4,"R9Gate","registration=%d",rc);
    if (rc) _exit(3);
    ABinderProcess_joinThreadPool();
    _exit(4);
}
