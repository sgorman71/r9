// Guest-only ARM32 wrapper for the hash-pinned API 31 default software module.
// Forward all calls. Report a bounded sample of accepted stereo frames.
extern void *dlopen(const char *,int), *dlsym(void *,const char *);
extern int __android_log_print(int,const char *,const char *,...);
#define LOG(...) __android_log_print(4,"R9Tap",__VA_ARGS__)
typedef struct Module Module;
typedef struct Device Device;
typedef struct Output Output;
typedef int Open(const Module *,const char *,Device **);
typedef int Start(Device *,int,unsigned,unsigned,unsigned *,Output **,const char *);
typedef int Write(Output *,const short *,unsigned);
struct Module {
    unsigned tag,version;
    const char *id,*name,*author;
    Open **methods;
    void *dso;
    unsigned reserved[25];
};
struct Device { unsigned prefix[27]; Start *start; };
struct Output { unsigned prefix[16]; Write *write; };
_Static_assert(sizeof(void *)==4,"ARM32 only");
static Start *original_start;
static Write *original_write;
static unsigned reports[2],seen[2];
#ifdef R9_MUSIC
// Sample one write per half-second of audio across the volume transitions.
static unsigned blocks[2];
#define LIMIT 640
#else
#define LIMIT 8
#endif
static int capture(Output *out,const short *pcm,unsigned bytes,unsigned packed) {
    int n=original_write(out,pcm,bytes);
    unsigned width=packed ? 3 : 2;
    if(!__atomic_exchange_n(&seen[packed],1,__ATOMIC_RELAXED))
        LOG("first bits=%u requested=%u returned=%d",8*width,bytes,n);
    if(n<(int)(64*width) || (unsigned)n>bytes ||
       __atomic_load_n(&reports[packed],__ATOMIC_RELAXED)>=LIMIT) return n;
    const unsigned char *raw=(const unsigned char *)pcm;
    for(int i=0;i<n;i++) {
        if(!raw[i]) continue;
#ifdef R9_MUSIC
        if(__atomic_fetch_add(&blocks[packed],1,__ATOMIC_RELAXED)%50) break;
#endif
        if(__atomic_fetch_add(&reports[packed],1,__ATOMIC_RELAXED)>=LIMIT) break;
        const char hex[]="0123456789abcdef";
        char sample[385];
        // Emit each signed sample most significant byte first.
        for(unsigned j=0;j<64;j++)
            for(unsigned k=0;k<width;k++) {
                unsigned b=raw[(j+1)*width-k-1];
                sample[2*(j*width+k)]=hex[b>>4];
                sample[2*(j*width+k)+1]=hex[b&15];
            }
        sample[128*width]=0;
        LOG("accepted=%d bits=%u pcm=%s",n,8*width,sample);
        break;
    }
    return n;
}
static int capture16(Output *out,const short *pcm,unsigned n) { return capture(out,pcm,n,0); }
static int capture24(Output *out,const short *pcm,unsigned n) { return capture(out,pcm,n,1); }
static int start(Device *dev,int handle,unsigned route,unsigned flags,unsigned *cfg,Output **out,const char *addr) {
    int rc=original_start(dev,handle,route,flags,cfg,out,addr);
    if(!rc && route==2 && cfg[0]==48000 && cfg[1]==3 && (cfg[2]==1 || cfg[2]==6)) {
        LOG("speaker handle=%d rate=48000 stereo PCM%u flags=%u",handle,cfg[2]==1 ? 16 : 24,flags);
        Write *expected=0;
        if(__atomic_compare_exchange_n(&original_write,&expected,(*out)->write,0,__ATOMIC_SEQ_CST,__ATOMIC_SEQ_CST)
           || expected==(*out)->write) (*out)->write=cfg[2]==1 ? capture16 : capture24;
    }
    return rc;
}
static int open_device(const Module *module,const char *name,Device **dev) {
    (void)module;
    void *lib=dlopen("/vendor/lib/hw/audio.primary.default.so",2);
    Module *stub=lib ? dlsym(lib,"HMI") : 0;
    if(!stub || stub->tag!=0x48574d54 || stub->version!=0x1000001) return -22;
    int rc=(*stub->methods)(stub,name,dev);
    if(!rc) {
        original_start=(*dev)->start;
        (*dev)->start=start;
        LOG("software primary opened");
    }
    return rc;
}
static Open *methods=open_device;
Module HMI={0x48574d54,0x1000001,"audio","Guest PCM monitor","R9 lab",&methods,0,{0}};
