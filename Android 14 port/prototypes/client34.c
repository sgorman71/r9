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
