// Guest only. Handle zero is occupied by the test service. Never use it
// as a device handle on Android.
#include "volume.h"
#ifdef __aarch64__
static unsigned generation=1;
static _Bool connected;
static R9Route fixture_route(void *unused) {
    (void)unused;
    return (R9Route){generation,3,connected,1,1,1};
}

static _Bool parcel_call(void *unused,unsigned code,const unsigned *args,
                         unsigned count,unsigned *out) {
    (void)unused;
    Parcel req,res;
    construct(&req);
    CHECK(!token(&req,base));
    for (unsigned i=0;i<count;i++) CHECK(!put_int(&req,(int)args[i]));
    send_parcel(BC_TRANSACTION,code,&req);
    if (receive_checked(BR_REPLY,&res,1)==BR_DEAD_REPLY) {
        connected=0;
        generation++;
        return 0;
    }
    int status,result,value=0,extra;
    _Bool ok=!objects(&res) && !get_int(&res,&status) && !status &&
             !get_int(&res,&result) && !result;
    if (ok && out)
        ok=!get_int(&res,&value) && !get_int(&res,&extra) && !extra &&
           !get_int(&res,&extra) && !extra;
    ok=ok && !available(&res);
    destroy(&res);
    if (ok && out) *out=(unsigned)value;
    return ok;
}

static void volume_client(int run) {
    connected=1;
    generation=1;
    R9Volume v={0};
    R9Port p={0,fixture_route,parcel_call};
    CHECK(r9_begin(&v,p,1)==R9_ZERO);
    CHECK(r9_detent(&v,p,1,1)==R9_LEVEL_CONFIRMED && v.step==1);
    CHECK(r9_detent(&v,p,1,-1)==R9_ZERO);
    CHECK(r9_detent(&v,p,1,1)==R9_BLOCKED);
    CHECK(r9_detent(&v,p,1,1)==R9_BLOCKED);
    // Error status, short reply, unexpected trailing word and actual service death.
    for (generation=2;generation<=4;generation++) {
        CHECK(r9_begin(&v,p,generation)==R9_BLOCKED && !v.ready && !v.step);
    }
    Parcel scenario,ack;
    construct(&scenario);
    CHECK(!put_int(&scenario,run));
    send_parcel(BC_TRANSACTION,100,&scenario); // fixture-only scenario selection
    receive(BR_REPLY,&ack);
    int confirmed;
    CHECK(!get_int(&ack,&confirmed) && confirmed==run && !available(&ack));
    destroy(&ack);
    if (run) {
        CHECK(r9_begin(&v,p,5)==R9_ZERO);
        CHECK(r9_detent(&v,p,5,1)==R9_BLOCKED);
    } else {
        CHECK(r9_begin(&v,p,5)==R9_BLOCKED);
    }
    CHECK(!connected && generation==6 && !v.ready && !v.step);
    dprintf(1,"R9 DAC zero, Low, detent, mute and rejection PASS\n");
}
#else
static void volume_server(void) {
    // Independent oracle. Reject the second raise and expect only zero recovery.
    static const int trace[][2]={
        {2,0},{4,4},{3,2},{4,2},{4,4},
        {4,2},{4,4},{2,10},{4,4},{4,2},
        {4,2},{4,4},{2,0},{4,4},{4,2},
        {4,2},{4,4},{2,10},{2,0},{4,4}
    };
    int gain=2,level=230;
    for (unsigned i=0;i<sizeof(trace)/sizeof(trace[0]);i++) {
        Parcel req,res;
        int op=(int)receive(BR_TRANSACTION,&req),arg;
        const char *iface=get_string(&req);
        CHECK(op==trace[i][0] && iface && !strcmp(iface,base) && !objects(&req));
        CHECK(!get_int(&req,&arg) && arg==trace[i][1]);
        if (op==3) {
            CHECK(!level);
            for (int j=0;j<3;j++) CHECK(!get_int(&req,&gain) && !gain);
        }
        CHECK(!available(&req));
        destroy(&req);
        construct(&res);
        CHECK(!put_int(&res,0) && !put_int(&res,i==17 ? 1 : 0));
        if (op==2 && i!=17) level=arg;
        if (op==4) {
            CHECK(!put_int(&res,arg==2 ? gain : level));
            CHECK(!put_int(&res,0) && !put_int(&res,0));
        }
        send_parcel(BC_REPLY,0,&res);
    }
    CHECK(!level && !gain);
    for (int fault=0;fault<3;fault++) {
        Parcel req,res;
        CHECK(receive(BR_TRANSACTION,&req)==2);
        const char *iface=get_string(&req);
        int zero;
        CHECK(iface && !strcmp(iface,base) && !get_int(&req,&zero) && !zero && !available(&req));
        destroy(&req);
        construct(&res);
        CHECK(!put_int(&res,fault==0 ? -1 : 0));
        if (fault==2) CHECK(!put_int(&res,0) && !put_int(&res,42));
        send_parcel(BC_REPLY,0,&res);
    }
    Parcel scenario,ack;
    int run;
    CHECK(receive(BR_TRANSACTION,&scenario)==100);
    CHECK(!get_int(&scenario,&run) && (run==0 || run==1) && !available(&scenario));
    destroy(&scenario);
    construct(&ack);
    CHECK(!put_int(&ack,run));
    send_parcel(BC_REPLY,0,&ack);
    // First peer exits on startup zero, second during the first raise.
    for (int i=0;i<=(run ? 7 : 0);i++) {
        Parcel req,res;
        int op=(int)receive(BR_TRANSACTION,&req),arg;
        const char *iface=get_string(&req);
        CHECK(iface && !strcmp(iface,base) && !objects(&req));
        CHECK(op==trace[i][0] && !get_int(&req,&arg) && arg==trace[i][1]);
        if (op==3) {
            for (int j=0;j<3;j++) CHECK(!get_int(&req,&arg) && !arg);
        }
        CHECK(!available(&req));
        destroy(&req);
        if (op==2 && (!run || arg==10)) _exit(0);
        construct(&res);
        CHECK(!put_int(&res,0) && !put_int(&res,0));
        if (op==4) {
            for (int j=0;j<3;j++) CHECK(!put_int(&res,0));
        }
        send_parcel(BC_REPLY,0,&res);
    }
    CHECK(0);
}
#endif
