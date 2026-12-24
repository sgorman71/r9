// Android 14 freestanding audio client core. Transport supplied by the caller.
#if !defined(__aarch64__) || __ANDROID_API__ != 34
#error Requires Android API 34 arm64
#endif
typedef unsigned int u32;
typedef unsigned long long u64;
typedef unsigned char byte;
typedef int (*emit)(u32 op, const void *bytes, u32 length, u32 parent, u32 offset);
enum { TOKEN=1, INT, ROOT, STRING, TRACKS, CALL, UINT };
#define SEND(...) do { int err=send(__VA_ARGS__); if(err) return err; } while(0)
typedef struct { u64 pointer; u32 count, owned; } Slot;
typedef struct { u32 device; byte addr[8]; u32 pad; Slot bus, submix; } Address;
typedef struct {
    u32 rate, mask, format; int stream; u32 bitrate;
    long long duration; byte video, streaming; u32 width, size;
    int usage, encapsulation, content, sync;
} Offload;
typedef struct { u32 rate, mask, format; Offload info; u64 frames; } Config;
typedef struct { int usage; u32 content; float gain; } Track;
_Static_assert(sizeof(Config)==88 && sizeof(Address)==48 && sizeof(Track)==12,"HIDL6");
typedef struct {
    int handle, flags; Address device; Config config; Slot tracks;
} Request;

// Android 14 IDevice method 9 plus eight R9 additions. StreamOut is unchanged.
int open34(emit send, const Request *r) {
    const char *token="android.hardware.audio@6.0::IDevice";
    if (!r || r->tracks.count>4096 || r->device.bus.count>4095 ||
        r->device.submix.count>4095) return -22;
    SEND(TOKEN,token,sizeof("android.hardware.audio@6.0::IDevice"),0,0);
    SEND(INT,&r->handle,4,0,0);
    SEND(ROOT,&r->device,sizeof(Address),0,0);
    SEND(STRING,(void*)r->device.bus.pointer,r->device.bus.count+1,1,16);
    SEND(STRING,(void*)r->device.submix.pointer,r->device.submix.count+1,1,32);
    SEND(ROOT,&r->config,sizeof(Config),0,0);
    SEND(INT,&r->flags,4,0,0);
    SEND(ROOT,&r->tracks,sizeof(Slot),0,0);
    SEND(TRACKS,(void*)r->tracks.pointer,r->tracks.count*sizeof(Track),3,0);
    return send(CALL,0,9+8,0,0);
}

int accept34(int transport, u32 callbacks, int result, u64 stream,
             const Config *suggested, u32 length, Config *copy) {
    if (transport) return transport;
    if (callbacks!=1 || result<0 || result>4 || ((result==0)!=(stream!=0)) ||
        length!=sizeof(Config) || !suggested || !copy) return -22;
    for (u32 i=0;i<sizeof(Config);i++) ((byte*)copy)[i]=((const byte*)suggested)[i];
    return result;
}

int prepare34(emit send, u32 cachedBytes, u32 firstBytes) {
    if (!firstBytes) return 0;
    u32 unit=1, size=cachedBytes>firstBytes?cachedBytes:firstBytes;
    SEND(TOKEN,"android.hardware.audio@6.0::IStreamOut",
         sizeof("android.hardware.audio@6.0::IStreamOut"),0,0);
    SEND(UINT,&unit,4,0,0);
    SEND(UINT,&size,4,0,0);
    return send(CALL,0,30,0,0);
}

// One synchronized producer/consumer per queue. All positions count bytes.
typedef struct { u64 read,write; byte ring[]; } Queue;
#define LOAD(x) __atomic_load_n(&(x),__ATOMIC_ACQUIRE)
#define STORE(x,v) __atomic_store_n(&(x),(v),__ATOMIC_RELEASE)
typedef struct { int result,reply; u64 value,seconds,nanos; } Status;
_Static_assert(sizeof(Status)==32,"WriteStatus");
int submit34(Queue *command, Queue *data, Queue *status, u32 capacity,
             u32 cmd, const byte *pcm, u32 bytes) {
    if (!capacity || capacity>65536 || capacity%8 || cmd>2 ||
        (cmd && bytes) || bytes%8 || (bytes && !pcm)) return -22;
    u32 *event=(u32*)(data->ring+capacity);
    u64 cw=LOAD(command->write), dw=LOAD(data->write);
    if (cw!=LOAD(command->read) || LOAD(status->read)!=LOAD(status->write)
        || LOAD(*event) || dw!=LOAD(data->read)) return -11;
    if (bytes>capacity) bytes=capacity;
    *(u32*)command->ring=cmd;
    STORE(command->write,cw+4);
    for (u32 i=0;i<bytes;i++) data->ring[(dw+i)%capacity]=pcm[i];
    STORE(data->write,dw+bytes);
    __atomic_fetch_or(event,1,__ATOMIC_RELEASE);
    return bytes;
}

int receive34(Queue *data, Queue *status, u32 capacity, u32 cmd, u32 submitted, Status *out) {
    if (!capacity || capacity>65536 || capacity%8 || !out) return -22;
    u32 *event=(u32*)(data->ring+capacity);
    if (!(__atomic_fetch_and(event,~2u,__ATOMIC_ACQUIRE)&2)) return -11;
    u64 r=LOAD(status->read);
    if (LOAD(status->write)-r!=32) return -71;
    for (u32 i=0;i<32;i++) ((byte*)out)[i]=status->ring[i];
    STORE(status->read,r+32);
    if ((u32)out->reply!=cmd || (u32)out->result>4) return -71;
    if (out->result) return out->result;
    if (!cmd && (out->value>submitted || out->value%8)) return -71;
    if (cmd==1 && out->nanos>=1000000000) return -71;
    return 0;
}
