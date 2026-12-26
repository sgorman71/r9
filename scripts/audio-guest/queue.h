// Guest-only synchronized FMQ layout for the pinned audio 6.0 bindings.
// One producer and one consumer. Counters are byte positions, including wraps.
typedef unsigned long long Counter;
typedef struct { unsigned flags,index,offset,pad; Counter extent; } Grantor;
typedef struct { Counter grants; unsigned count,owner; Counter handle; unsigned quantum,flags; } Descriptor;
typedef struct { int version,fds,ints,fd; } Handle;
typedef struct { long long pid,tid; } ThreadInfo;
typedef struct { int result; unsigned command; Counter written,reserved[2]; } WriteStatus;
typedef struct { Counter read,write; unsigned char ring[1920]; unsigned event; } Page;
enum { COMMAND, DATA, STATUS, NOT_FULL=1, NOT_EMPTY=2, WRITE=0, INVALID_ARGUMENTS=2 };
static const unsigned quantum[]={4,1,32}, capacity[]={4,1920,32};
static const unsigned lengths[]={1200,3,1280};
#ifdef __cplusplus
extern "C" {
void *mmap(void *,unsigned long,int,int,int,long);
#define WAIT_NS "l"
#else
#define static_assert _Static_assert
#define WAIT_NS "x"
#endif
int munmap(void *,__SIZE_TYPE__);
#define EVENT "_ZN7android8hardware9EventFlag"
int create_flag(unsigned *,void **) asm(EVENT "15createEventFlagEPNSt3__16atomicIjEEPPS1_");
int delete_flag(void **) asm(EVENT "15deleteEventFlagEPPS1_");
int wake(void *,unsigned) asm(EVENT "4wakeEj");
int wait_flag(void *,unsigned,unsigned *,long long,char) asm(EVENT "4waitEjPj" WAIT_NS "b");
#ifdef __cplusplus
}
#endif
static_assert(sizeof(Descriptor)==32 && sizeof(Grantor)==24 && sizeof(WriteStatus)==32 &&
              __builtin_offsetof(Page,event)==1936,"Unexpected audio ABI");

static void expect_event(void *flag,unsigned bit) {
    unsigned state=0;
    CHECK(!wait_flag(flag,bit,&state,5000000000LL,1) && (state&bit));
}

static void push(Page *p,unsigned queue,const void *src,unsigned n) {
    Counter w=__atomic_load_n(&p->write,__ATOMIC_RELAXED);
    CHECK(n<=capacity[queue] && w==__atomic_load_n(&p->read,__ATOMIC_ACQUIRE));
    for (unsigned i=0;i<n;i++)
        p->ring[((unsigned)w+i)%capacity[queue]]=((const unsigned char *)src)[i];
    __atomic_store_n(&p->write,w+n,__ATOMIC_RELEASE);
}

static unsigned pop(Page *p,unsigned queue,void *dst) {
    Counter r=__atomic_load_n(&p->read,__ATOMIC_RELAXED);
    Counter n=__atomic_load_n(&p->write,__ATOMIC_ACQUIRE)-r;
    CHECK(n && n<=capacity[queue] && n%quantum[queue]==0);
    for (unsigned i=0;i<n;i++)
        ((unsigned char *)dst)[i]=p->ring[((unsigned)r+i)%capacity[queue]];
    __atomic_store_n(&p->read,r+n,__ATOMIC_RELEASE);
    return n;
}
