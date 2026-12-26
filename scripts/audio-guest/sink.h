// ARM32 recording service. Each descriptor owns a separate guest memfd.
#include "queue.h"
extern int memfd_create(const char *,unsigned), ftruncate(int,long), getpid(void), gettid(void);
extern int put_handle(Parcel *,const Handle *,Size,Size)
    asm(PARCEL "25writeEmbeddedNativeHandleEPK13native_handlejj");

static void serve_pcm(Parcel *request,Parcel *reply,unsigned pass) {
    int bytes,frames;
    CHECK(!get_int(request,&bytes) && bytes==4 && !get_int(request,&frames) &&
          frames==480 && !available(request));
    CHECK(!put_int(reply,0));
    Page *pages[3];
    Handle handles[3];
    Descriptor desc[3];
    Grantor grants[3][4]={0};
    for (unsigned i=0;i<3;i++) {
        int file=memfd_create("r9-fmq",1);
        CHECK(file>=0 && !ftruncate(file,4096));
        pages[i]=mmap(0,4096,3,1,file,0);
        CHECK(pages[i]!=(void *)-1);
        handles[i]=(Handle){12,1,0,file};
        unsigned count=i==DATA ? 4 : 3;
        desc[i]=(Descriptor){(Address)grants[i],count,0,(Address)&handles[i],quantum[i],1};
        unsigned offsets[]={0,8,16,1936}, sizes[]={8,8,capacity[i],4};
        for (unsigned j=0;j<count;j++) {
            grants[i][j].offset=offsets[j];
            grants[i][j].extent=sizes[j];
        }
        Size parent,child;
        CHECK(!put_buffer(reply,&desc[i],32,&parent));
        CHECK(!put_child(reply,grants[i],24*count,&child,parent,0));
        CHECK(!put_handle(reply,&handles[i],parent,16));
    }
    ThreadInfo thread={getpid(),gettid()};
    Size slot;
    CHECK(!put_buffer(reply,&thread,sizeof(thread),&slot));
    void *flag=0;
    CHECK(!create_flag(&pages[DATA]->event,&flag));
    send_parcel(BC_REPLY,0,reply);
    unsigned total=0;
    for (unsigned packet=0;packet<3;packet++) {
        expect_event(flag,NOT_EMPTY);
        unsigned command;
        unsigned char data[1920];
        CHECK(pop(pages[COMMAND],COMMAND,&command)==4 && command==WRITE);
        unsigned n=pop(pages[DATA],DATA,data);
        CHECK(n==lengths[packet]);
        WriteStatus result={0};
        if (n%4) {
            result.result=INVALID_ARGUMENTS;
        } else {
            for (unsigned j=0;j<n;j++)
                CHECK(data[j]==(unsigned char)(pass*73+(total+j)*17+((total+j)>>8)));
            total+=n;
            result.written=n;
        }
        push(pages[STATUS],STATUS,&result,sizeof(result));
        CHECK(!wake(flag,NOT_FULL));
    }
    CHECK(total==2480 && !delete_flag(&flag));
    for (unsigned i=0;i<3;i++)
        CHECK(!munmap(pages[i],4096) && !close(handles[i].fd));
    dprintf(1,"Sink %u verified %u PCM frames and released queues\n",pass,total/4);
}
