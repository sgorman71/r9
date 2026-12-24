// Guest only. Use the real Binder UAPI and the pinned Android 14 Parcel ABI.
#include <linux/android/binder.h>
#include "methods.h"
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
extern int copy_data(Parcel *,const void *,Size) asm(PARCEL "7setDataEPKh" SIZE_CODE);
extern void rewind_data(Parcel *,Size) asm(CONST "15setDataPositionE" SIZE_CODE);

static const char *base = "android.hardware.audio@6.0::IDevice";
static const char *primary = "android.hardware.audio@6.0::IPrimaryDevice";
static int fd;

static void connect_driver(void) {
    struct binder_version version = {0};
    fd = open("/dev/hwbinder", 2);
    CHECK(fd >= 0 && !ioctl(fd,BINDER_VERSION,&version) && version.protocol_version == 8);
    CHECK(mmap(0,1048576,1,2,fd,0) != (void *)-1);
    dprintf(1,"Android HIDL %d-bit Binder v%d\n",(int)sizeof(void*)*8,version.protocol_version);
}

static void send_cmd(const void *cmd, Size n) {
    struct binder_write_read wr = {.write_buffer=(Address)cmd,.write_size=n};
    CHECK(!ioctl(fd,BINDER_WRITE_READ,&wr) && wr.write_consumed==n);
}

static void send_parcel(unsigned command, unsigned code, Parcel *p) {
    struct __attribute__((packed)) {
        unsigned cmd;
        struct binder_transaction_data tx;
    } msg = {command, {.code=code,.data_size=size(p),.data.ptr.buffer=(Address)data(p)}};
    send_cmd(&msg,sizeof(msg));
    destroy(p);
}

static unsigned receive(unsigned expected, Parcel *p) {
    for (;;) {
        unsigned buf[128];
        struct binder_write_read wr = {.read_buffer=(Address)buf,.read_size=sizeof(buf)};
        CHECK(!ioctl(fd,BINDER_WRITE_READ,&wr));
        for (Size off=0; off<wr.read_consumed; ) {
            unsigned cmd=buf[off/4];
            off+=4;
            if (cmd==BR_NOOP || cmd==BR_TRANSACTION_COMPLETE) continue;
            CHECK(cmd==expected && off+sizeof(struct binder_transaction_data)==wr.read_consumed);
            struct binder_transaction_data tx;
            __builtin_memcpy(&tx,(char *)buf+off,sizeof(tx));
            CHECK(!tx.offsets_size && !(tx.flags & (TF_STATUS_CODE|TF_ONE_WAY)) && tx.data_size<=4096);
            construct(p);
            CHECK(!copy_data(p,(void *)(Address)tx.data.ptr.buffer,tx.data_size));
            rewind_data(p,0);
            struct __attribute__((packed)) {unsigned cmd; binder_uintptr_t ptr;} release =
                {BC_FREE_BUFFER,tx.data.ptr.buffer};
            send_cmd(&release,sizeof(release));
            return tx.code;
        }
    }
}

#ifdef __aarch64__
static unsigned translate(unsigned id) {
    CHECK(id && id<=41);
    return id==1 ? 1 : id+(id<=7 ? 6 : 8);
}

static void exercise(void) {
    for (int mode=0; mode<3; ++mode) {
        unsigned matches=0;
        for (unsigned id=1; id<=41; ++id) {
            Parcel request, reply;
            construct(&request);
            CHECK(!token(&request,id<=25 ? base : primary));
            unsigned code=mode==2 ? translate(id) : id;
            send_parcel(BC_TRANSACTION,code,&request);
            receive(BR_REPLY,&reply);
            const char *method=get_string(&reply);
            CHECK(method && !available(&reply));
            matches+=!strcmp(method,standard[id]);
            destroy(&reply);
        }
        dprintf(1,"mode %d matched %u/41\n",mode,matches);
        CHECK(matches==(mode==1 ? 1u : 41u));
    }
}

void _start(void) {
    int ready[2], status=-1;
    CHECK(!pipe(ready));
    int pid=fork();
    CHECK(pid>=0);
    if (!pid) {
        close(ready[0]);
        CHECK(dup2(ready[1],9)==9);
        const char *args[]={"/server",0};
        const char *env[]={"LD_LIBRARY_PATH=/apex/com.android.runtime/lib/bionic:/system/lib",0};
        execve(args[0],args,env);
        _exit(3);
    }
    close(ready[1]);
    char signal;
    CHECK(read(ready[0],&signal,1)==1 && signal=='R');
    connect_driver();
    exercise();
    CHECK(waitpid(pid,&status,0)==pid && !status);
    dprintf(1,"R9 GUEST PASS\n");
    asm volatile("mov x8,#142; ldr x0,=0xfee1dead; ldr x1,=0x28121969; ldr x2,=0x4321fedc; svc 0" ::: "x0","x1","x2","x8");
    _exit(1);
}
#else
void _start(void) {
    connect_driver();
    CHECK(!ioctl(fd,BINDER_SET_CONTEXT_MGR,0));
    unsigned enter=BC_ENTER_LOOPER;
    send_cmd(&enter,sizeof(enter));
    CHECK(write(9,"R",1)==1);
    for (int mode=0; mode<3; ++mode) {
        for (int i=0; i<41; ++i) {
            Parcel request, reply;
            unsigned code=receive(BR_TRANSACTION,&request);
            CHECK(code>0 && code<=(mode ? 49u : 41u));
            const char *iface=get_string(&request);
            const char *expected=code<=(mode ? 33u : 25u) ? base : primary;
            CHECK(iface && !available(&request));
            const char *name=mode ? vendor[code] : standard[code];
            if (strcmp(iface,expected)) name="wrong descriptor";
            construct(&reply);
            CHECK(!put_string(&reply,name));
            destroy(&request);
            send_parcel(BC_REPLY,0,&reply);
        }
    }
    _exit(0);
}
#endif
