#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
images=$(realpath "$1")
stage=$(realpath "$2")
parts=$(realpath "$3")
tools=$(realpath "$4")
umask 077
if [[ ${6:-} == fiio ]]; then
    libc=$(realpath "${7:?supply pinned Bionic ARM64 libc.so}")
fi
mkdir "$5"
work=$(realpath "$5")
export PATH="$tools/usr/bin:$PATH" LD_LIBRARY_PATH="$tools/usr/lib/x86_64-linux-gnu"
cd "$work"
mkdir -p root/{dev,sys,proc,product,system_ext,bin}
(cd "$parts" && sha256sum -c SHA256SUMS --strict)
extra=()
if [[ ${6:-} == image || ${6:-} == fiio ]]; then
    mkdir root/{gsi,system,vendor}
    for part in system vendor; do
        extra+=(-drive "if=none,id=$part,readonly=on,format=raw,file=$parts/$part.img"
                -device "virtio-blk-device,drive=$part")
    done
    touch root/image-test
    if [[ ${6:-} == fiio ]]; then
        python3 -B "$src/../fiio/fixture.py" "$tools" "$libc" root/fiio
    fi
else
    python3 -B "$src/prepare.py" "$images" "$stage" "$work/root"
fi
cp "$tools/usr/bin/busybox" root/bin/
for mod in crc32c_generic crc16 mbcache jbd2 ext4 virtio_mmio virtio_blk binder_linux; do
    xz -dc "$(find "$tools/usr/lib/modules" -name "$mod.ko.xz")" > "root/$mod.ko"
done
cross=$tools/usr/aarch64-linux-gnu
clang-19 --target=aarch64-linux-gnu --sysroot="$cross" -fuse-ld=lld-19 -static -nostdlib \
    -Wall -Werror -O2 "$cross/lib/crt1.o" "$cross/lib/crti.o" "$src/recorder.c" \
    -L"$tools/usr/lib/gcc-cross/aarch64-linux-gnu/14" -Wl,--start-group -lc -lgcc -lgcc_eh \
    -Wl,--end-group "$cross/lib/crtn.o" -o root/recorder
python3 -B "$src/property.py" > root/ready.prop
install -m 755 "$src/init.sh" root/init
(cd root && find . -print0 | cpio --null -o -H newc --owner=0:0 > ../initrd)
timeout 100 qemu-system-aarch64 -machine virt,accel=tcg -cpu cortex-a57 -m 768M \
    -nodefaults -nic none -display none -monitor none -serial stdio -no-reboot \
    -kernel "$tools"/boot/vmlinuz-*arm64 -initrd initrd -append 'console=ttyAMA0 quiet panic=-1' \
    "${extra[@]}" \
    -drive "if=none,id=p,readonly=on,format=raw,file=$parts/product.img" -device virtio-blk-device,drive=p \
    -drive "if=none,id=s,readonly=on,format=raw,file=$parts/system_ext.img" -device virtio-blk-device,drive=s \
    | stdbuf -o0 tr -d '\r' | tee log
grep -qx 'R9 SERVICE GUEST PASS' log
if [[ ${6:-} == fiio ]]; then
    grep -qx 'PASS filtered optical attach and detach' log
    grep -qx 'PASS ordered presence-only inventory' log
fi
! grep -E 'fixture line|unexpected Binder call|Kernel panic' log || exit 1
(cd "$parts" && sha256sum -c SHA256SUMS --strict)
