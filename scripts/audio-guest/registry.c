// Private guest registry and recording factory. Separate ARM32 processes.
#include "transport.h"

#define FACTORY "android.hardware.audio@6.0::IDevicesFactory"
#define BASE "android.hidl.base@1.0::IBase"
#define CHAIN 256067662
#define MANAGER "android.hidl.manager@1.0::IServiceManager"
enum { FACTORY_NODE=101, DEVICE=102, PRIMARY=103, INPUT=104, OUTPUT=105 };

// A raw local node has no userspace C++ object. The kernel translates it to
// a strong handle in the receiving process, including when forwarded again.
static void transfer(unsigned cmd, unsigned code, Parcel *prefix, unsigned node, unsigned handle) {
    _Alignas(8) char bytes[256]={0};
    binder_size_t pos=size(prefix);
    struct flat_binder_object obj={0};
    obj.hdr.type=handle ? BINDER_TYPE_HANDLE : BINDER_TYPE_BINDER;
    obj.flags=FLAT_BINDER_FLAG_ACCEPTS_FDS;
    if (handle) obj.handle=handle;
    else obj.binder=obj.cookie=node;
    CHECK(pos+sizeof(obj)<=sizeof(bytes));
    __builtin_memcpy(bytes,data(prefix),pos);
    __builtin_memcpy(bytes+pos,&obj,sizeof(obj));
    binder_size_t positions[3];
    Size count=objects(prefix);
    CHECK(count<=2);
    if (count) __builtin_memcpy(positions,(void *)offsets(prefix),count*sizeof(pos));
    if (node || handle) positions[count++]=pos;
    struct __attribute__((packed)) {unsigned op; struct binder_transaction_data_sg sg;} msg={
        cmd==BC_REPLY ? BC_REPLY_SG : BC_TRANSACTION_SG,
        {.transaction_data={.code=code,.data_size=pos+sizeof(obj),.offsets_size=count*sizeof(pos),
             .data.ptr={.buffer=(Address)bytes,.offsets=(Address)positions}},.buffers_size=extra(prefix)}};
    send_cmd(&msg,sizeof(msg));
    destroy(prefix);
}

static inline void status(Parcel *p) {
    construct(p);
    CHECK(!put_int(p,0)); // HIDL Status::ok()
}

static const char *string_field(Parcel *req) {
    Size parent,child;
    const void *header,*name;
    CHECK(!get_buffer(req,16,&parent,&header));
    unsigned len=((const unsigned *)header)[2];
    CHECK(len<128 && !get_child(req,len+1,&child,parent,0,&name));
    CHECK(!((const char *)name)[len]);
    return name;
}

#ifdef BUILD_REGISTRY
static void check_chain(unsigned handle) {
    Parcel query,answer;
    construct(&query);
    CHECK(!token(&query,BASE));
    send_to(handle,BC_TRANSACTION,CHAIN,&query);
    CHECK(receive(BR_REPLY,&answer)==0);
    int result;
    const void *vector,*strings,*item;
    Size parent,array,child;
    CHECK(!get_int(&answer,&result) && !result);
    CHECK(!get_buffer(&answer,16,&parent,&vector) && ((const unsigned *)vector)[2]==2);
    CHECK(!get_child(&answer,32,&array,parent,0,&strings));
    CHECK(!get_child(&answer,sizeof(FACTORY),&child,array,0,&item));
    CHECK(!strcmp(item,FACTORY));
    CHECK(!get_child(&answer,sizeof(BASE),&child,array,16,&item));
    CHECK(!strcmp(item,BASE) && !available(&answer));
    destroy(&answer);
    dprintf(1,"Factory interfaceChain verified\n");
}

void _start(void) {
    connect_driver();
    CHECK(!ioctl(fd,BINDER_SET_CONTEXT_MGR,0));
    unsigned enter=BC_ENTER_LOOPER, factory=0;
    send_cmd(&enter,sizeof(enter));
    CHECK(write(9,"R",1)==1);
    for (;;) {
        Parcel req,reply;
        unsigned code=receive(BR_TRANSACTION,&req);
        status(&reply);
        if (code==0x5f504e47) { // PING_TRANSACTION
            send_parcel(BC_REPLY,0,&reply);
        } else if (code==2) {
            // IServiceManager 1.0 add(name, service). One guest instance only.
            const char *iface=get_string(&req);
            CHECK(iface && !strcmp(iface,MANAGER));
            CHECK(!strcmp(string_field(&req),"default") && objects(&req)==3);
            binder_size_t off=((const binder_size_t *)offsets(&req))[2];
            struct flat_binder_object obj;
            CHECK(off+sizeof(obj)==size(&req));
            __builtin_memcpy(&obj,(const char *)data(&req)+off,sizeof(obj));
            CHECK(obj.hdr.type==BINDER_TYPE_HANDLE && obj.handle);
            CHECK(!put_bool(&reply,!factory));
            if (!factory) {
                check_chain(obj.handle);
                factory=obj.handle;
                unsigned acquire[]={BC_INCREFS,factory,BC_ACQUIRE,factory};
                send_cmd(acquire,sizeof(acquire));
                dprintf(1,"Registered " FACTORY "/default handle=%u\n",factory);
            }
            send_parcel(BC_REPLY,0,&reply);
        } else {
            CHECK(code==1);
            const char *token_name=get_string(&req);
            CHECK(token_name && !strcmp(token_name,MANAGER));
            const char *descriptor=string_field(&req);
            const char *instance=string_field(&req);
            CHECK(!available(&req));
            unsigned found=!strcmp(descriptor,FACTORY) && !strcmp(instance,"default") ? factory : 0;
            dprintf(1,"Discovery %s/%s handle=%u\n",descriptor,instance,found);
            transfer(BC_REPLY,0,&reply,0,found);
        }
        destroy(&req);
    }
}
#else
#ifdef R9_PLAYBACK
#include "sink.h"
static unsigned opened,closed;
#endif
static void open_stream(Parcel *req,Parcel *reply,unsigned code) {
    int handle,flags;
    Size slot,child;
    const void *addr,*text,*config,*metadata,*track;
    _Bool capture=code==18;
    CHECK(endpoint==(capture ? PRIMARY : DEVICE));
    CHECK(!get_int(req,&handle) && handle==(capture ? 42 : 41));
    CHECK(!get_buffer(req,48,&slot,&addr));
    CHECK(*(const unsigned *)addr==(capture ? 0x80000004u : 2u));
    for (unsigned offset=16;offset<=32;offset+=16)
        CHECK(!get_child(req,1,&child,slot,offset,&text) && !*(const char *)text);
    CHECK(!get_buffer(req,88,&slot,&config) && !get_int(req,&flags) && !flags);
    CHECK(*(const unsigned *)config==(capture ? 44100u : 48000u));
    CHECK(!get_buffer(req,16,&slot,&metadata) && ((const unsigned *)metadata)[2]==1);
    CHECK(!get_child(req,capture ? 64 : 12,&child,slot,0,&track));
    CHECK(*(const unsigned *)track==1 && !available(req));

    // HIDL status, audio result, strong stream node, echoed AudioConfig.
    unsigned node=capture ? INPUT : OUTPUT;
#ifdef R9_PLAYBACK
    if (!capture) {
        CHECK(opened==closed && opened<2);
        CHECK(((const unsigned *)config)[1]==3 && ((const unsigned *)config)[2]==1);
        node+=opened++;
    }
#endif
    struct {
        int status,result;
        struct flat_binder_object stream;
        struct binder_buffer_object config;
    } response={
        .stream={.hdr.type=BINDER_TYPE_BINDER,.flags=FLAT_BINDER_FLAG_ACCEPTS_FDS,
                 .binder=node,.cookie=node},
        .config={.hdr.type=BINDER_TYPE_PTR,.buffer=(Address)config,.length=88}
    };
    binder_size_t positions[]={8,8+sizeof(response.stream)};
    CHECK(size(reply)==8);
    struct __attribute__((packed)) {unsigned cmd; struct binder_transaction_data_sg sg;} msg={
        BC_REPLY_SG,{.transaction_data={.data_size=sizeof(response),.offsets_size=sizeof(positions),
          .data.ptr={.buffer=(Address)&response,.offsets=(Address)positions}},.buffers_size=88}};
    send_cmd(&msg,sizeof(msg));
    destroy(reply);
    dprintf(1,"Device method %u returned stream node %u\n",code,node);
}

void _start(void) {
    connect_driver();
    unsigned enter=BC_ENTER_LOOPER;
    send_cmd(&enter,sizeof(enter));
    for (int i=0;i<2;i++) {
        Parcel key,reply;
        construct(&key);
        CHECK(!token(&key,MANAGER));
        binder_uintptr_t name[]={(Address)"default",7};
        Size root,item;
        CHECK(!put_buffer(&key,name,16,&root));
        CHECK(!put_child(&key,"default",8,&item,root,0));
        transfer(BC_TRANSACTION,2,&key,FACTORY_NODE,0);
        if (!i) {
            Parcel query,chain;
            CHECK(receive(BR_TRANSACTION,&query)==CHAIN && endpoint==FACTORY_NODE);
            const char *iface=get_string(&query);
            CHECK(iface && !strcmp(iface,BASE) && !available(&query));
            destroy(&query);
            status(&chain);
            binder_uintptr_t strings[]={(Address)FACTORY,sizeof(FACTORY)-1,(Address)BASE,sizeof(BASE)-1};
            binder_uintptr_t vector[]={(Address)strings,2};
            Size array;
            CHECK(!put_buffer(&chain,vector,16,&root));
            CHECK(!put_child(&chain,strings,32,&array,root,0));
            CHECK(!put_child(&chain,FACTORY,sizeof(FACTORY),&item,array,0));
            CHECK(!put_child(&chain,BASE,sizeof(BASE),&item,array,16));
            send_parcel(BC_REPLY,0,&chain);
        }
        receive(BR_REPLY,&reply);
        int result;
        _Bool accepted;
        CHECK(!get_int(&reply,&result) && !result && !get_bool(&reply,&accepted));
        CHECK(accepted==(i==0));
        destroy(&reply);
    }
    dprintf(1,"Duplicate factory registration rejected\n");
    CHECK(write(9,"R",1)==1);
    for (;;) {
        Parcel request,reply;
        unsigned code=receive(BR_TRANSACTION,&request);
        const char *iface=get_string(&request);
        CHECK(iface);
        status(&reply);
#ifdef R9_PLAYBACK
        if (endpoint==OUTPUT || endpoint==OUTPUT+1) {
            static unsigned expected=4;
            CHECK(endpoint==OUTPUT+closed && opened==closed+1 && code==expected);
            if (code==30) {
                CHECK(!strcmp(iface,"android.hardware.audio@6.0::IStreamOut"));
                serve_pcm(&request,&reply,opened);
                expected=26;
            } else {
                CHECK(!strcmp(iface,"android.hardware.audio@6.0::IStream") && !available(&request));
                CHECK(!put_int(&reply,code==4 ? 48000 : 0));
                if (code==26) ++closed;
                expected=code==4 ? 30 : 4;
                send_parcel(BC_REPLY,0,&reply);
            }
            destroy(&request);
            continue;
        }
#endif
        if (endpoint==INPUT || endpoint==OUTPUT) {
            static unsigned next[2]={4,4};
            CHECK(!strcmp(iface,"android.hardware.audio@6.0::IStream") && !available(&request));
            CHECK(code==next[endpoint-INPUT]);
            next[endpoint-INPUT]=code==4 ? 26 : 0;
            CHECK(!put_int(&reply,code==4 ? (endpoint==INPUT ? 44100 : 48000) : 0));
            dprintf(1,"Stream node %u: method %u\n",(unsigned)endpoint,code);
            send_parcel(BC_REPLY,0,&reply);
            destroy(&request);
            continue;
        }
#ifdef R9_PRIMARY
        if (endpoint==PRIMARY && code>=2 && code<=4) {
            static int gain=2,level=500;
            int arg;
            CHECK(!strcmp(iface,"android.hardware.audio@6.0::IDevice"));
            CHECK(!get_int(&request,&arg) && !put_int(&reply,0));
            if (code==2) {
                CHECK(arg==0 || (arg==10 && !gain && !level));
                level=arg;
            } else if (code==3) {
                CHECK(arg==2 && !level);
                for (int i=0;i<3;i++) CHECK(!get_int(&request,&gain) && !gain);
            } else {
                CHECK(arg==2 || arg==4);
                CHECK(!put_int(&reply,arg==2 ? gain : level));
                CHECK(!put_int(&reply,0) && !put_int(&reply,0));
            }
            CHECK(!available(&request));
            send_parcel(BC_REPLY,0,&reply);
            destroy(&request);
            continue;
        }
#endif
        if (endpoint==DEVICE && code==2) {
            // Record the collision without interpreting a float as a DAC index.
            CHECK(!strcmp(iface,"android.hardware.audio@6.0::IDevice"));
            float value;
            CHECK(!get_float(&request,&value) && value==0.375f && !available(&request));
            CHECK(!put_int(&reply,3));
            dprintf(1,"Control: volume reached R9 setMasterVolumeDac ID 2\n");
            send_parcel(BC_REPLY,0,&reply);
            destroy(&request);
            continue;
        }
        CHECK(!put_int(&reply,0)); // audio Result::OK
        if (endpoint==FACTORY_NODE) {
            CHECK(!strcmp(iface,FACTORY) && (code==1 || code==2));
            if (code==1) CHECK(!strcmp(string_field(&request),"primary"));
            CHECK(!available(&request));
            dprintf(1,"Factory method %u returning device node %u\n",code,code==1 ? DEVICE : PRIMARY);
            transfer(BC_REPLY,0,&reply,code==1 ? DEVICE : PRIMARY,0);
        } else {
            CHECK(!strcmp(iface,"android.hardware.audio@6.0::IDevice"));
            if (code==17 || code==18) {
                open_stream(&request,&reply,code);
                destroy(&request);
                continue;
            }
            if (endpoint==DEVICE && code==8) {
                float volume;
                CHECK(!get_float(&request,&volume) && volume==0.375f);
            } else if (endpoint==PRIMARY && code==12) {
                _Bool mute;
                CHECK(!get_bool(&request,&mute) && mute);
            } else {
                dprintf(1,"Unexpected endpoint %u code %u\n",(unsigned)endpoint,code);
                _exit(4);
            }
            CHECK(!available(&request));
            dprintf(1,"Device node %u: validated control %u\n",(unsigned)endpoint,code);
            send_parcel(BC_REPLY,0,&reply);
        }
        destroy(&request);
    }
}
#endif
