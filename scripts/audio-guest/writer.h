// ARM64 generated HIDL client. Descriptor handles are borrowed during callback.
#include "queue.h"
using Prepared=std::function<void(int,const Descriptor&,const Descriptor&,const Descriptor&,const ThreadInfo&)>;
extern Result prepare(void *,unsigned,unsigned,Prepared)
    asm(AUDIO "13BpHwStreamOut17prepareForWritingEjjNSt3__18functionIFvNS2_6ResultERKNS0_12MQDescriptorINS2_10IStreamOut12WriteCommandELNS0_8MQFlavorE1EEERKNS7_IhLSA_1EEERKNS7_INS8_11WriteStatusELSA_1EEERKNS1_6common4V6_010ThreadInfoEEEE");

static Page *attach(const Descriptor &d,unsigned i) {
    CHECK(d.flags==1 && d.quantum==quantum[i] && d.count==(i==DATA ? 4u : 3u));
    auto g=reinterpret_cast<const Grantor *>(d.grants);
    auto h=reinterpret_cast<const Handle *>(d.handle);
    CHECK(g && h && h->version==12 && h->fds==1 && !h->ints && h->fd>=0);
    unsigned offsets[]={0,8,16,1936}, sizes[]={8,8,capacity[i],4};
    for (unsigned j=0;j<d.count;j++)
        CHECK(!g[j].flags && !g[j].index && g[j].offset==offsets[j] && g[j].extent==sizes[j]);
    auto p=static_cast<Page *>(mmap(nullptr,4096,3,1,h->fd,0));
    CHECK(p!=(void *)-1 && !p->read && !p->write && !p->event);
    return p;
}

static void playback(void *stream,unsigned pass) {
    unsigned calls=0;
    auto result=prepare(stream,4,480,[&](int error,const Descriptor &command,const Descriptor &data,
                                       const Descriptor &status,const ThreadInfo &thread) {
        CHECK(!error && !calls++ && thread.pid>0 && thread.tid>0);
        Page *pages[]={attach(command,COMMAND),attach(data,DATA),attach(status,STATUS)};
        void *flag=nullptr;
        CHECK(!create_flag(&pages[DATA]->event,&flag));
        unsigned char samples[2480];
        for (unsigned i=0;i<sizeof(samples);i++)
            samples[i]=(73*pass+17*i+i/256)&255;
        unsigned offset=0;
        for (unsigned n : lengths) {
            unsigned op=WRITE;
            push(pages[COMMAND],COMMAND,&op,4);
            push(pages[DATA],DATA,samples+offset,n);
            CHECK(!wake(flag,NOT_EMPTY));
            expect_event(flag,NOT_FULL);
            WriteStatus reply;
            CHECK(pop(pages[STATUS],STATUS,&reply)==sizeof(reply) && reply.command==WRITE);
            if (n==3) {
                CHECK(reply.result==INVALID_ARGUMENTS && !reply.written);
            } else {
                CHECK(!reply.result && reply.written==n);
                offset+=n;
            }
        }
        CHECK(offset==sizeof(samples) && !delete_flag(&flag));
        for (auto p : pages)
            CHECK(p->read==p->write && !munmap(p,4096));
    });
    CHECK(!result.exception && calls==1);
}
