#!/bin/bash
set -euo pipefail
share=/usr/share
if [[ -x root/usr/bin/qemu-system-x86_64 ]]; then
share=$PWD/root/usr/share
export LD_LIBRARY_PATH="$PWD/root/usr/lib/x86_64-linux-gnu"
export PATH="$PWD/root/usr/bin:$PATH"
fi
(cd guest; find . |cpio --quiet -o -H newc -R 0:0) >rd
timeout 75 qemu-system-x86_64 -L "$share/qemu" -bios "$share/seabios/bios-256k.bin" -nodefaults -display none -serial stdio -no-reboot -accel tcg -cpu max -smp 2 -m 768 -kernel x86_64/kernel-ranchu -initrd rd -append 'earlyprintk=serial,ttyS0,115200,keep console=ttyS0 rdinit=/init loglevel=8 panic=1 printk.devkmsg=on reboot=t' >log 2>&1
cat log
grep -q 'trial=2 client status=0 service status=0' log
test "$(grep -c 'PASS streams=25 writes=2500 accepted=5355000 short=25 standby/resume=25' log)" = 2
test "$(grep -c 'PASS service death' log)" = 2
