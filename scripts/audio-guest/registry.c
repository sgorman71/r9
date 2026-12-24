// Private guest registry and recording factory. Separate ARM32 processes.
#include "transport.h"

#define FACTORY "android.hardware.audio@6.0::IDevicesFactory"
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
    struct __attribute__((packed)) { unsigned op; struct binder_transaction_data tx; } msg={
        cmd,{.code=code,.data_size=pos+sizeof(obj),.offsets_size=(node || handle) ? sizeof(pos) : 0,
             .data.ptr={.buffer=(Address)bytes,.offsets=(Address)&pos}}};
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
            // Test-only registration envelope. Only a single default is allowed.
            const char *key=get_string(&req);
            CHECK(key && !strcmp(key,FACTORY "/default") && objects(&req)==1);
            binder_size_t off=*(const binder_size_t *)offsets(&req);
            struct flat_binder_object obj;
            CHECK(off+sizeof(obj)==size(&req));
            __builtin_memcpy(&obj,(const char *)data(&req)+off,sizeof(obj));
            CHECK(obj.hdr.type==BINDER_TYPE_HANDLE && obj.handle);
            CHECK(!put_bool(&reply,!factory));
            if (!factory) {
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
void _start(void) {
    connect_driver();
    unsigned enter=BC_ENTER_LOOPER;
    send_cmd(&enter,sizeof(enter));
    for (int i=0;i<2;i++) {
        Parcel key,reply;
        construct(&key);
        CHECK(!put_string(&key,FACTORY "/default"));
        transfer(BC_TRANSACTION,2,&key,FACTORY_NODE,0);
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
        CHECK(!put_int(&reply,0)); // audio Result::OK
        if (endpoint==FACTORY_NODE) {
            CHECK(!strcmp(iface,FACTORY) && (code==1 || code==2));
            if (code==1) CHECK(!strcmp(string_field(&request),"primary"));
            CHECK(!available(&request));
            dprintf(1,"Factory method %u returning device node %u\n",code,code==1 ? DEVICE : PRIMARY);
            transfer(BC_REPLY,0,&reply,code==1 ? DEVICE : PRIMARY,0);
        } else {
            CHECK(!strcmp(iface,"android.hardware.audio@6.0::IDevice"));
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
