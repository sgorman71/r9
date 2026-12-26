// Android 14 AAudio public C ABI. Force the shared legacy AudioTrack path.
extern int dprintf(int,const char *,...),usleep(unsigned);
extern void _exit(int) __attribute__((noreturn));
extern int AAudio_setMMapPolicy(int),AAudio_createStreamBuilder(void **);
extern void AAudioStreamBuilder_setSampleRate(void *,int),AAudioStreamBuilder_setChannelCount(void *,int);
extern void AAudioStreamBuilder_setFormat(void *,int),AAudioStreamBuilder_setSharingMode(void *,int);
extern int AAudioStreamBuilder_openStream(void *,void **),AAudioStreamBuilder_delete(void *);
extern int AAudioStream_getSampleRate(void *),AAudioStream_getChannelCount(void *),AAudioStream_getFormat(void *);
extern int AAudioStream_getDeviceId(void *),AAudioStream_requestStart(void *),AAudioStream_requestStop(void *);
extern _Bool AAudioStream_isMMapUsed(void *);
extern int AAudioStream_write(void *,const void *,int,long long),AAudioStream_close(void *);
extern long long AAudioStream_getFramesRead(void *);
#define REQUIRE(call) do { int rc=(call); if(rc) { dprintf(2,"R9PCM error %s %d\n",#call,rc); _exit(1); } } while(0)
void _start(void) {
    void *builder=0,*stream=0;
    dprintf(1,"R9PCM begin\n");
    REQUIRE(AAudio_setMMapPolicy(1)); // NEVER
    REQUIRE(AAudio_createStreamBuilder(&builder));
    AAudioStreamBuilder_setSampleRate(builder,48000);
    AAudioStreamBuilder_setChannelCount(builder,2);
    AAudioStreamBuilder_setFormat(builder,1);
    AAudioStreamBuilder_setSharingMode(builder,1);
    REQUIRE(AAudioStreamBuilder_openStream(builder,&stream));
    REQUIRE(AAudioStreamBuilder_delete(builder));
    int rate=AAudioStream_getSampleRate(stream),channels=AAudioStream_getChannelCount(stream);
    int format=AAudioStream_getFormat(stream),mapped=AAudioStream_isMMapUsed(stream);
    dprintf(1,"R9PCM stream rate=%d channels=%d format=%d mmap=%d device=%d\n",
            rate,channels,format,mapped,AAudioStream_getDeviceId(stream));
    if(rate!=48000 || channels!=2 || format!=1 || mapped) _exit(2);
    short samples[960];
    for(int i=0;i<480;i++) {
        samples[2*i]=((i*13)%32-16)*1024;
        samples[2*i+1]=((i*7+5)%32-16)*1024;
    }
    REQUIRE(AAudioStream_requestStart(stream));
    for(int i=0;i<100;i++) {
        int n=AAudioStream_write(stream,samples,480,5000000000LL);
        if(n!=480) { dprintf(2,"R9PCM write block=%d frames=%d\n",i,n); _exit(3); }
    }
    usleep(500000);
    long long read=AAudioStream_getFramesRead(stream);
    REQUIRE(AAudioStream_requestStop(stream));
    REQUIRE(AAudioStream_close(stream));
    dprintf(1,"R9PCM closed written=48000 read=%lld\n",read);
    _exit(0);
}
