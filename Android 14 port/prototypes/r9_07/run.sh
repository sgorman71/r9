#!/bin/bash
set -euo pipefail
(cd guest; find .|cpio --quiet -o -H newc -R 0:0) >rd
timeout 90 qemu-system-aarch64 -machine virt -nodefaults -display none -serial stdio -no-reboot -accel tcg -cpu cortex-a72 -smp 2 -m 1024 -kernel Image -initrd rd -append 'earlycon=pl011,0x9000000 console=ttyAMA0 rdinit=/init loglevel=7 panic=1 printk.devkmsg=on' >log 2>&1
sed -n '/R9-07 guest/,$p' log
grep -q 'PASS five fixtures and two overflow probes' log
grep -q 'PASS sink EINVAL, null stream' log
grep -q 'PASS standby during write' log
test "$(grep -c 'PASS stream=.*bytes=214200' log)" = 21
grep -q 'PASS 2000 writes' log
grep -q 'PASS bounded timeout and stale Binder rejected' log
grep -q 'PASS reconnect client=' log
grep -q 'surviving client pid=.* status=0 replacement status=15' log
test "$(grep -c 'factory openPrimaryDevice result=0' log)" = 2
test "$(grep -c 'synthetic primary module opened' log)" = 2
test "$(grep -c 'frameCount probe requested=4294967312 reply=16' log)" = 2
