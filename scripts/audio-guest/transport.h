// Guest only. Use the real Binder UAPI and the pinned Android 14 Parcel ABI.
#include <linux/android/binder.h>
typedef __SIZE_TYPE__ Size;
typedef __UINTPTR_TYPE__ Address;
extern int open(const char *, int, ...), ioctl(int, unsigned long, ...), close(int);
extern int dprintf(int, const char *, ...), fork(void), waitpid(int,int *,int);
extern int execve(const char *, const char *const *, const char *const *);
extern int pipe(int *), dup2(int,int), strcmp(const char *,const char *);
extern long read(int,void *,Size), write(int,const void *,Size);
extern void *mmap(void *,Size,int,int,int,long);
extern void _exit(int) __attribute__((noreturn));
#define CHECK(x) do { if (!(x)) { dprintf(2,"FAIL line %d: %s\n",__LINE__,#x); _exit(1); } } while (0)
#define PARCEL "_ZN7android8hardware6Parcel"
#define CONST "_ZNK7android8hardware6Parcel"
#ifdef __aarch64__
#define SIZE_CODE "m"
#else
#define SIZE_CODE "j"
#endif
typedef struct { _Alignas(16) char opaque[512]; } Parcel;
extern void construct(Parcel *) asm(PARCEL "C1Ev");
extern void destroy(Parcel *) asm(PARCEL "D1Ev");
extern int token(Parcel *,const char *) asm(PARCEL "19writeInterfaceTokenEPKc");
extern int put_string(Parcel *,const char *) asm(PARCEL "12writeCStringEPKc");
extern const char *get_string(Parcel *) asm(CONST "11readCStringEv");
extern int put_float(Parcel *,float) asm(PARCEL "10writeFloatEf");
extern int get_float(Parcel *,float *) asm(CONST "9readFloatEPf");
extern int put_bool(Parcel *,_Bool) asm(PARCEL "9writeBoolEb");
extern int get_bool(Parcel *,_Bool *) asm(CONST "8readBoolEPb");
extern const void *data(Parcel *) asm(CONST "4dataEv");
extern Size size(Parcel *) asm(CONST "8dataSizeEv");
extern Size available(Parcel *) asm(CONST "9dataAvailEv");
extern int put_int(Parcel *,int) asm(PARCEL "10writeInt32Ei");
extern int get_int(Parcel *,int *) asm(CONST "9readInt32EPi");
extern int put_buffer(Parcel *,const void *,Size,Size *) asm(PARCEL "11writeBufferEPKv" SIZE_CODE "P" SIZE_CODE);
extern int get_buffer(Parcel *,Size,Size *,const void **) asm(CONST "10readBufferE" SIZE_CODE "P" SIZE_CODE "PPKv");
extern int put_child(Parcel *,const void *,Size,Size *,Size,Size) asm(PARCEL "19writeEmbeddedBufferEPKv" SIZE_CODE "P" SIZE_CODE SIZE_CODE SIZE_CODE);
extern int get_child(Parcel *,Size,Size *,Size,Size,const void **) asm(CONST "18readEmbeddedBufferEjPjjjPPKv");
extern Address offsets(Parcel *) asm(CONST "10ipcObjectsEv");
extern Size objects(Parcel *) asm(CONST "15ipcObjectsCountEv");
extern Size extra(Parcel *) asm(CONST "13ipcBufferSizeEv");
typedef void Release(Parcel *,const void *,Size,const binder_size_t *,Size,void *);
extern void reference(Parcel *,const void *,Size,const binder_size_t *,Size,Release *,void *)
    asm(PARCEL "19ipcSetDataReferenceEPKh" SIZE_CODE "PKy" SIZE_CODE "PFvPS1_S3_" SIZE_CODE "S5_" SIZE_CODE "PvES7_");

static int fd;
static binder_uintptr_t endpoint;

static void connect_driver(void) {
    struct binder_version version = {0};
    fd = open("/dev/hwbinder", 2 | 02000000);
    CHECK(fd >= 0 && !ioctl(fd,BINDER_VERSION,&version) && version.protocol_version == 8);
    CHECK(mmap(0,1048576,1,2,fd,0) != (void *)-1);
    dprintf(1,"Android HIDL %d-bit Binder v%d\n",(int)sizeof(void*)*8,version.protocol_version);
}

static void send_cmd(const void *cmd, Size n) {
    struct binder_write_read wr = {.write_buffer=(Address)cmd,.write_size=n};
    CHECK(!ioctl(fd,BINDER_WRITE_READ,&wr) && wr.write_consumed==n);
}

static inline void send_to(unsigned handle, unsigned command, unsigned code, Parcel *p) {
    struct __attribute__((packed)) {
        unsigned cmd;
        struct binder_transaction_data_sg sg;
    } msg = {
        .cmd=command==BC_REPLY ? BC_REPLY_SG : BC_TRANSACTION_SG,
        .sg={.transaction_data={.target.handle=handle,.code=code,.data_size=size(p),
            .offsets_size=objects(p)*sizeof(binder_size_t),
            .data.ptr={.buffer=(Address)data(p),.offsets=offsets(p)}},
            .buffers_size=extra(p)}
    };
    send_cmd(&msg,sizeof(msg));
    destroy(p);
}

static inline void send_parcel(unsigned command, unsigned code, Parcel *p) {
    send_to(0,command,code,p);
}

// Keep kernel-mapped buffers alive until Parcel destruction.
static void release_buffer(Parcel *p,const void *ptr,Size n,const binder_size_t *idx,Size count,void *cookie) {
    (void)p; (void)n; (void)idx; (void)count; (void)cookie;
    struct __attribute__((packed)) {unsigned cmd; binder_uintptr_t ptr;} release =
        {BC_FREE_BUFFER,(Address)ptr};
    send_cmd(&release,sizeof(release));
}

static unsigned receive_checked(unsigned expected, Parcel *p, _Bool allow_death) {
    for (;;) {
        unsigned buf[128];
        struct binder_write_read wr = {.read_buffer=(Address)buf,.read_size=sizeof(buf)};
        CHECK(!ioctl(fd,BINDER_WRITE_READ,&wr));
        for (Size off=0; off<wr.read_consumed; ) {
            unsigned cmd=buf[off/4];
            off+=4;
            if (cmd==BR_NOOP || cmd==BR_TRANSACTION_COMPLETE) continue;
            // Local nodes in the recording service live until process exit.
            if (cmd==BR_INCREFS || cmd==BR_ACQUIRE || cmd==BR_RELEASE || cmd==BR_DECREFS) {
                struct __attribute__((packed)) {unsigned cmd; struct binder_ptr_cookie ref;} ack;
                CHECK(off+sizeof(ack.ref)<=wr.read_consumed);
                __builtin_memcpy(&ack.ref,(char *)buf+off,sizeof(ack.ref));
                off+=sizeof(ack.ref);
                if (cmd==BR_INCREFS || cmd==BR_ACQUIRE) {
                    ack.cmd=cmd==BR_INCREFS ? BC_INCREFS_DONE : BC_ACQUIRE_DONE;
                    send_cmd(&ack,sizeof(ack));
                }
                continue;
            }
            if (expected==BR_DEAD_REPLY || (allow_death && cmd==BR_DEAD_REPLY)) {
                CHECK(cmd==BR_DEAD_REPLY && off==wr.read_consumed);
                return cmd;
            }
            CHECK(cmd==expected && off+sizeof(struct binder_transaction_data)==wr.read_consumed);
            struct binder_transaction_data tx;
            __builtin_memcpy(&tx,(char *)buf+off,sizeof(tx));
            CHECK(!(tx.flags & (TF_STATUS_CODE|TF_ONE_WAY)) && tx.data_size<=4096);
            CHECK(tx.offsets_size<=6*sizeof(binder_size_t) && tx.offsets_size%sizeof(binder_size_t)==0);
            construct(p);
            reference(p,(void *)(Address)tx.data.ptr.buffer,tx.data_size,
                (void *)(Address)tx.data.ptr.offsets,tx.offsets_size/sizeof(binder_size_t),release_buffer,0);
            endpoint=tx.cookie;
            return tx.code;
        }
    }
}

static unsigned receive(unsigned expected, Parcel *p) {
    return receive_checked(expected,p,0);
}
