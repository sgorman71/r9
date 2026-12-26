// Guest-only Binder fixture for the pinned Android 14 cmd and dumpsys clients.
// Never dispatch requests to a package manager, a receiver or a real HAL.
#define _GNU_SOURCE
#include <linux/android/binder.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <stdint.h>

#define CHECK(x) do { if (!(x)) { dprintf(2,"fixture line %d\n",__LINE__); abort(); } } while (0)
static int driver;
static void send_msg(unsigned op, const void *payload) {
    unsigned char buf[256];
    CHECK(_IOC_SIZE(op) <= sizeof(buf)-4);
    memcpy(buf,&op,4);
    if (_IOC_SIZE(op)) memcpy(buf+4,payload,_IOC_SIZE(op));
    struct binder_write_read wr={.write_buffer=(uintptr_t)buf,.write_size=4+_IOC_SIZE(op)};
    CHECK(!ioctl(driver,BINDER_WRITE_READ,&wr) && wr.write_consumed==wr.write_size);
}
static void parcel(unsigned op, unsigned handle, unsigned code, const void *buf,
                   size_t size, binder_size_t *offset) {
    struct binder_transaction_data t={
        .target.handle=handle,.code=code,.flags=op==BC_TRANSACTION ? TF_ONE_WAY : 0,
        .data_size=size,.offsets_size=offset ? sizeof(*offset) : 0,
        .data.ptr={(uintptr_t)buf,(uintptr_t)offset}};
    send_msg(op,&t);
}
static unsigned number(unsigned char **p, unsigned char *end) {
    unsigned n;
    CHECK(end-*p>=4);
    memcpy(&n,*p,4);
    *p+=4;
    return n;
}
static void string16(unsigned char **p, unsigned char *end, char *out) {
    unsigned n=number(p,end);
    CHECK(n<200 && end-*p>=(long)((2*n+5)&~3u));
    for(unsigned i=0;i<n;i++) {
        CHECK(!(*p)[2*i+1] && (*p)[2*i]>=32 && (*p)[2*i]<127);
        out[i]=(*p)[2*i];
    }
    out[n]=0;
    *p+=(2*n+5)&~3u;
}
static void request(struct binder_transaction_data *t) {
    dprintf(2,"request %lu %x\n",(unsigned long)t->target.ptr,t->code);
    unsigned char *p=(void *)t->data.ptr.buffer,*end=p+t->data_size;
    binder_size_t *off=(void *)t->data.ptr.offsets;
    unsigned count=t->offsets_size/sizeof(*off);
    char name[200];
    static unsigned char header[12];
    int status=0;
    if(t->code==0x5f504e47) {
        parcel(BC_REPLY,0,0,&status,4,NULL);
    } else if (!t->target.ptr && (t->code==1 || t->code==2)) {
        CHECK(t->data_size>=12);
        memcpy(header,p,12);
        p+=12;
        string16(&p,end,name);
        CHECK(!strcmp(name,"android.os.IServiceManager"));
        string16(&p,end,name);
        const char *services[]={"activity","package","media.audio_flinger","media.audio_policy"};
        unsigned id=0;
        for(unsigned i=0;i<4;i++) if(!strcmp(name,services[i])) id=i+1;
        CHECK(id);
        struct flat_binder_object obj={.hdr.type=BINDER_TYPE_BINDER,.binder=id,
                                      .cookie=id,.flags=FLAT_BINDER_FLAG_ACCEPTS_FDS};
        unsigned char data[8+sizeof(obj)]={0};
        binder_size_t pos=4;
        memcpy(data+4,&obj,sizeof(obj));
        data[4+sizeof(obj)]=0x3f; // libbinder parcelable stability field (VINTF)
        parcel(BC_REPLY,0,0,data,sizeof(data),&pos);
    } else if(t->code==0x5f434d44 || t->code==0x5f444d50) {
        int cmd=t->code==0x5f434d44;
        CHECK(count==(cmd?5:1));
        unsigned fds=cmd?3:1;
        for(unsigned i=0;i<fds;i++) {
            struct binder_fd_object fd;
            CHECK(off[i]+sizeof(fd)<=t->data_size);
            memcpy(&fd,p+off[i],sizeof(fd));
            CHECK(fd.hdr.type==BINDER_TYPE_FD);
            if(!cmd) dprintf(fd.fd,"audio fixture %lu\n",(unsigned long)t->target.ptr);
            close(fd.fd);
        }
        if(cmd) {
            struct flat_binder_object receiver;
            CHECK(off[4]+sizeof(receiver)<=t->data_size);
            memcpy(&receiver,p+off[4],sizeof(receiver));
            CHECK(receiver.hdr.type==BINDER_TYPE_HANDLE);
            p+=off[2]+sizeof(struct binder_fd_object);
            unsigned n=number(&p,end);
            CHECK(n<32);
            printf("%s",t->target.ptr==1?"activity":"package");
            for(unsigned i=0;i<n;i++) {
                string16(&p,end,name);
                printf(" %s",name);
            }
            puts("");
            fflush(stdout);
            // Mirror the platform parcel header and return shell status zero.
            const char token[]="com.android.internal.os.IResultReceiver";
            unsigned char reply[128]={0};
            memcpy(reply,header,12);
            reply[12]=sizeof(token)-1;
            for(unsigned i=0;i<sizeof(token)-1;i++) reply[16+2*i]=token[i];
            parcel(BC_TRANSACTION,receiver.handle,1,reply,20+((2*sizeof(token)+3)&~3u),NULL);
        }
        parcel(BC_REPLY,0,0,&status,4,NULL);
    } else {
        dprintf(2,"unexpected Binder call %x\n", t->code);
        abort();
    }
    send_msg(BC_FREE_BUFFER,&t->data.ptr.buffer);
}
// Single guest, sequential clients. Only the preallocated fixture keys can change.
static int listener(const char *path, int type) {
    int fd=socket(AF_UNIX,type,0);
    struct sockaddr_un addr={.sun_family=AF_UNIX};
    strcpy(addr.sun_path,path);
    CHECK(fd>=0 && !bind(fd,(void *)&addr,sizeof(addr)) && !listen(fd,4));
    return fd;
}
static unsigned word(int fd) {
    unsigned value;
    CHECK(recv(fd,&value,4,MSG_WAITALL)==4);
    return value;
}
static void property_server(void) {
    int server=listener("/dev/socket/property_service",SOCK_STREAM);
    int fd=open("/dev/__properties__",O_RDWR);
    char *area=mmap(NULL,131072,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
    CHECK(area!=MAP_FAILED);
    for(;;) {
        int client=accept(server,NULL,NULL);
        CHECK(client>=0 && word(client)==0x20001);
        char key[96]={0}, value[92]={0};
        unsigned n=word(client);
        CHECK(n<sizeof(key) && recv(client,key,n,MSG_WAITALL)==n);
        unsigned size=word(client);
        CHECK(size<sizeof(value) && recv(client,value,size,MSG_WAITALL)==size);
        CHECK(!strncmp(key,"sys.fiio.cd.",12) || !strcmp(key,"sys.boot_completed") ||
              !strcmp(key,"vendor.fiio.factory.pending") || !strcmp(key,"vendor.fiio.cd.mask") ||
              !strncmp(key,"vendor.fiio.check.",18) || !strncmp(key,"pensir.check.file.",18));
        char *name=memmem(area+224,131072-224,key,n+1);
        CHECK(name && (name-area)%4==0);
        memcpy(name-92,value,92);
        unsigned serial=(size<<24)+2;
        memcpy(name-96,&serial,4);
        (*(unsigned *)(area+4))++;
        unsigned ok=0;
        CHECK(write(client,&ok,4)==4);
        close(client);
    }
}
static void log_server(void) {
    int server=listener("/dev/socket/logdr",SOCK_SEQPACKET);
    int client=accept(server,NULL,NULL);
    char request[256]={0};
    CHECK(client>=0 && read(client,request,255)>0);
    CHECK(strstr(request,"dumpAndClose") && strstr(request,"lids=0") && strstr(request,"tail=256"));
    // One main-buffer logger_entry with a priority, tag and message.
    char payload[]="\004AudioFlinger\0guest-record";
    struct { uint16_t len,hdr; uint32_t pid,tid,sec,nsec,lid,uid; char text[64]; } msg={
        sizeof(payload),28,10,10,1700000000,0,0,1000,{0}};
    memcpy(msg.text,payload,sizeof(payload));
    CHECK(write(client,&msg,28+sizeof(payload))==28+sizeof(payload));
    close(client);
    _exit(0);
}
int main(void) {
    pid_t child=fork();
    CHECK(child>=0);
    if(!child) property_server();
    child=fork();
    CHECK(child>=0);
    if(!child) log_server();
    driver=open("/dev/binder",O_RDWR);
    CHECK(driver>=0 && mmap(NULL,1<<20,PROT_READ,MAP_PRIVATE,driver,0)!=MAP_FAILED);
    CHECK(!ioctl(driver,BINDER_SET_CONTEXT_MGR,0));
    send_msg(BC_ENTER_LOOPER,NULL);
    close(creat("/ready",0600));
    for(;;) {
        unsigned char buf[4096];
        struct binder_write_read wr={.read_buffer=(uintptr_t)buf,.read_size=sizeof(buf)};
        CHECK(!ioctl(driver,BINDER_WRITE_READ,&wr));
        for(unsigned char *p=buf;p<buf+wr.read_consumed;) {
            unsigned op=number(&p,buf+wr.read_consumed);
            CHECK(p+_IOC_SIZE(op)<=buf+wr.read_consumed);
            if(op==BR_TRANSACTION) {
                struct binder_transaction_data t;
                memcpy(&t,p,sizeof(t));
                request(&t);
            } else if(op==BR_INCREFS || op==BR_ACQUIRE) {
                send_msg(op==BR_INCREFS?BC_INCREFS_DONE:BC_ACQUIRE_DONE,p);
            } else CHECK(op==BR_NOOP || op==BR_RELEASE || op==BR_DECREFS ||
                         op==BR_TRANSACTION_COMPLETE || op==BR_SPAWN_LOOPER);
            p+=_IOC_SIZE(op);
        }
    }
}
