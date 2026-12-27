// Independent wire check on the guest factory's returned IPrimaryDevice.
// Use the pinned guest ABI, never a system service or context-manager handle.
struct Parcel {
    alignas(16) char bytes[512];
    Parcel() asm(HW "6ParcelC1Ev");
    ~Parcel() asm(HW "6ParcelD1Ev");
};
extern int token(Parcel *,const char *) asm(HW "6Parcel19writeInterfaceTokenEPKc");
extern int put(Parcel *,unsigned) asm(HW "6Parcel11writeUint32Ej");
extern int get(Parcel *,int *) asm("_ZNK7android8hardware6Parcel9readInt32EPi");
extern unsigned long remaining(Parcel *) asm("_ZNK7android8hardware6Parcel9dataAvailEv");
extern int transact(void *,unsigned,const Parcel &,Parcel *,unsigned,std::function<void(Parcel &)>)
    asm(HW "10BpHwBinder8transactEjRKNS0_6ParcelEPS2_jNSt3__18functionIFvRS2_EEE");

static void primary_probe(const Ref &dev) {
    Ref remote=binder(static_cast<char *>(dev.ptr)+8);
    CHECK(remote.ptr);
    const unsigned trace[][3] = {
        {2,0,0},{4,4,0},{3,2,0},{4,2,0},{4,4,0},
        {4,2,0},{4,4,0},{2,10,0},{4,4,10},{4,2,0},
        {4,2,0},{4,4,10},{2,0,0},{4,4,0},{4,2,0}
    };
    for (auto &op:trace) {
        Parcel req,reply;
        CHECK(!token(&req,"android.hardware.audio@6.0::IDevice"));
        CHECK(!put(&req,op[1]));
        if (op[0]==3) for (int i=0;i<3;++i) CHECK(!put(&req,0));
        CHECK(!transact(remote.ptr,op[0],req,&reply,0,{}));
        int word;
        CHECK(!get(&reply,&word) && !word && !get(&reply,&word) && !word);
        if (op[0]==4) {
            CHECK(!get(&reply,&word) && word==(int)op[2]);
            for (int i=0;i<2;++i) CHECK(!get(&reply,&word) && !word);
        }
        CHECK(!remaining(&reply));
    }
    dprintf(1,"R9 primary device DAC and gain PASS\n");
}
