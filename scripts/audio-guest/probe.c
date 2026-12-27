#include "methods.h"
#include "transport.h"
static const char *base = "android.hardware.audio@6.0::IDevice";
static const char *primary = "android.hardware.audio@6.0::IPrimaryDevice";
#ifdef R9_VOLUME
#include "volume-probe.h"
#endif
// The typed fixture uses real Parcel fields with a test-specific reply contract.
static const unsigned ids[]={2,3,6,7,2,3,6,7,9,10,9,10};
#define CASES (sizeof(ids)/sizeof(ids[0]))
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

static void typed_client(void) {
    for (unsigned i=0; i<CASES; ++i) {
        unsigned id=ids[i];
        Parcel req,res;
        construct(&req);
        CHECK(!token(&req,base));
        unsigned address[12]={2}, config[22]={i<10 ? 48000u : 0u};
        unsigned track[8]={id,7};
        binder_uintptr_t metadata[2]={(Address)track,1};
        Size slot, child;
        if (id==2) CHECK(!put_float(&req,i ? 0.75f : 0.25f));
        if (id==6) CHECK(!put_bool(&req,i<4));
        if (id>=9) {
            CHECK(!put_int(&req,42) && !put_buffer(&req,address,48,&slot));
            CHECK(!put_buffer(&req,config,88,&slot) && !put_int(&req,0));
            CHECK(!put_buffer(&req,metadata,16,&slot));
            CHECK(!put_child(&req,track,sizeof(track),&child,slot,0));
        }
        send_parcel(BC_TRANSACTION,translate(id),&req);
        receive(BR_REPLY,&res);
        int result;
        CHECK(!get_int(&res,&result) && result==(i<10 ? 0 : -22));
        if (id==3) {
            float value;
            CHECK(!get_float(&res,&value) && value==(i<4 ? 0.25f : 0.75f));
        }
        if (id==7) {
            _Bool mute;
            CHECK(!get_bool(&res,&mute) && mute==(i<4));
        }
        if (id>=9) {
            const void *returned;
            CHECK(!get_buffer(&res,88,&slot,&returned));
            CHECK(*(const unsigned *)returned==config[0]);
        }
        CHECK(!available(&res));
        destroy(&res);
    }
    dprintf(1,"Typed PASS: 8 volume/mute, 2 stream buffer echoes, 2 rejected configs\n");
}

static int launch_service(void) {
    int ready[2];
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
    close(ready[0]);
    return pid;
}

void _start(void) {
    connect_driver();
    for (int run=0; run<2; ++run) {
        int pid=launch_service(), status=-1;
        exercise();
        typed_client();
#ifdef R9_VOLUME
        volume_client(run);
#else
        Parcel req;
        construct(&req);
        CHECK(!token(&req,base));
        send_parcel(BC_TRANSACTION,translate(1),&req);
        CHECK(receive(BR_DEAD_REPLY,0)==BR_DEAD_REPLY);
#endif
        CHECK(waitpid(pid,&status,0)==pid && !status);
        dprintf(1,"Service %d: pending call returned BR_DEAD_REPLY\n",pid);
    }
    dprintf(1,"R9 GUEST PASS\n");
    asm volatile("mov x8,#142; ldr x0,=0xfee1dead; ldr x1,=0x28121969; ldr x2,=0x4321fedc; svc 0" ::: "x0","x1","x2","x8");
    _exit(1);
}
#else
static void typed_server(void) {
    float volume=0;
    _Bool mute=0;
    for (unsigned i=0; i<CASES; ++i) {
        Parcel req,res;
        unsigned code=receive(BR_TRANSACTION,&req);
        CHECK(code<=49 && code && !strcmp(vendor[code],standard[ids[i]]));
        const char *iface=get_string(&req);
        CHECK(iface && !strcmp(iface,base));
        construct(&res);
        if (code==17 || code==18) {
            int handle, flags;
            const void *address,*config,*header,*track;
            Size slot,child;
            CHECK(!get_int(&req,&handle) && handle==42);
            CHECK(!get_buffer(&req,48,&slot,&address) && *(const unsigned *)address==2);
            CHECK(!get_buffer(&req,88,&slot,&config));
            CHECK(!get_int(&req,&flags) && !flags);
            CHECK(!get_buffer(&req,16,&slot,&header));
            CHECK(!get_child(&req,32,&child,slot,0,&track));
            CHECK(((const binder_uintptr_t *)header)[0]==(Address)track);
            CHECK(((const binder_uintptr_t *)header)[1]==1);
            CHECK(*(const unsigned *)track==code-8 && ((const unsigned *)track)[1]==7);
            CHECK(!put_int(&res,*(const unsigned *)config==48000 ? 0 : -22));
            CHECK(!put_buffer(&res,config,88,&slot));
        } else {
            CHECK(!put_int(&res,0));
            switch(code) {
            case 8: CHECK(!get_float(&req,&volume)); break;
            case 9: CHECK(!put_float(&res,volume)); break;
            case 12: CHECK(!get_bool(&req,&mute)); break;
            case 13: CHECK(!put_bool(&res,mute)); break;
            default: CHECK(0);
            }
        }
        CHECK(!available(&req));
        send_parcel(BC_REPLY,0,&res);
        destroy(&req);
    }
}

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
    typed_server();
#ifdef R9_VOLUME
    volume_server();
#endif
    // Intentional exit while a synchronous initCheck request is pending.
    Parcel last;
    CHECK(receive(BR_TRANSACTION,&last)==1);
    const char *iface=get_string(&last);
    CHECK(iface && !strcmp(iface,base) && !available(&last));
    destroy(&last);
    _exit(0);
}
#endif
