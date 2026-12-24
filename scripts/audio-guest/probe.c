#include <linux/android/binder.h>
extern int open(const char *, int, ...), ioctl(int, unsigned long, ...), close(int);
extern int dprintf(int, const char *, ...), fork(void), waitpid(int,int *,int);
extern int execve(const char *, const char *const *, const char *const *);
extern void _exit(int);
extern void construct(void *) asm("_ZN7android8hardware6ParcelC1Ev");
extern void destroy(void *) asm("_ZN7android8hardware6ParcelD1Ev");

void _start(void) {
    struct binder_version version = {0};
    int fd = open("/dev/hwbinder", 2);
    if (fd < 0 || ioctl(fd, BINDER_VERSION, &version) || version.protocol_version != 8)
        _exit(2);
    close(fd);
    _Alignas(16) char parcel[512];
    construct(parcel);
    destroy(parcel);
    dprintf(1,"Android HIDL %d-bit Binder v%d\n",(int)sizeof(void*)*8,version.protocol_version);
#ifdef __aarch64__
    int pid = fork(), status = -1;
    if (!pid) {
        const char *args[] = {"/server",0};
        const char *env[] = {"LD_LIBRARY_PATH=/apex/com.android.runtime/lib/bionic:/system/lib",0};
        execve(args[0],args,env);
        _exit(3);
    }
    if (pid > 0 && waitpid(pid,&status,0)==pid && !status)
        dprintf(1,"R9 GUEST PASS\n");
    asm volatile("mov x8,#142; ldr x0,=0xfee1dead; ldr x1,=0x28121969; ldr x2,=0x4321fedc; svc 0" ::: "x0","x1","x2","x8");
#endif
    _exit(0);
}
