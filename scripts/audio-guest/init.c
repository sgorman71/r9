// Minimal AArch64 init for an ephemeral QEMU ramdisk.
static long call(long n, long a, long b, long c, long d, long e) {
    register long x8 asm("x8") = n, x0 asm("x0") = a, x1 asm("x1") = b,
                  x2 asm("x2") = c, x3 asm("x3") = d, x4 asm("x4") = e;
    asm volatile("svc 0" : "+r"(x0) : "r"(x8),"r"(x1),"r"(x2),"r"(x3),"r"(x4) : "memory");
    return x0;
}

void _start(void) {
    const char *args[] = {"/client", 0};
    const char *env[] = {"LD_LIBRARY_PATH=/apex/com.android.runtime/lib64/bionic:/system/lib64", 0};
    if (!call(40,0,(long)"/dev",(long)"devtmpfs",0,0) &&
        !call(40,0,(long)"/proc",(long)"proc",0,0) &&
        !call(40,0,(long)"/sys",(long)"sysfs",0,0)) {
        long fd = call(56,-100,(long)"/binder.ko",0,0,0);
        if (!call(273,fd,(long)"devices=hwbinder",0,0,0)) {
            call(57,fd,0,0,0,0);
            call(221,(long)args[0],(long)args,(long)env,0,0);
        }
    }
    call(64,2,(long)"guest init failed\n",18,0,0);
    call(93,1,0,0,0,0);
}
