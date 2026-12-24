#!/bin/bash
set -euo pipefail
(cd guest; find .|cpio --quiet -o -H newc -R 0:0) >rd
devices=()
if [[ -e guest/usb-test ]]; then
 devices=(-audiodev none,id=null -device qemu-xhci -device usb-audio,audiodev=null)
fi
timeout 90 qemu-system-aarch64 -machine virt "${devices[@]}" -nodefaults -display none -serial stdio -no-reboot -accel tcg -cpu cortex-a72 -smp 2 -m 1024 -kernel Image -initrd rd -append 'earlycon=pl011,0x9000000 console=ttyAMA0 rdinit=/init loglevel=7 panic=1 printk.devkmsg=on' >log 2>&1
sed -n '/R9-08 guest/,$p' log
