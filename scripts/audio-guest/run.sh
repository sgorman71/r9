#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
export PATH="$PWD/tools/usr/bin:$PATH"
export LD_LIBRARY_PATH="$PWD/tools/usr/lib/x86_64-linux-gnu"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
root=$work/root
mkdir -p "$root"/{dev,proc,sys}
kernel=tools/boot/vmlinuz-6.12.117+deb13-arm64
module=tools/usr/lib/modules/6.12.117+deb13-arm64/kernel/drivers/android/binder_linux.ko.xz
echo "0c57da85c644612106cba32d3528151c73b752ad72eb0f20b898f677406e5e65  $kernel
8e37151ac08df9225b3952be6ce29cc88eb84c0f0aa8d47cb9ad815316432dd8  $module" | sha256sum -c -
xz -dc "$module" > "$root/binder.ko"
(cd android
 while read -r hash path; do cp --parents "$path" "$root"; done < "$src/runtime.sha256")
(cd "$root"; sha256sum -c --quiet "$src/runtime.sha256")
chmod +x "$root"/apex/com.android.runtime/bin/linker*
cc=(clang-19 -Wall -Wextra -Werror -O2 -ffreestanding -nostdlib -fuse-ld=lld-19)
"${cc[@]}" --target=aarch64-linux-gnu -static "$src/init.c" -o "$root/init"
python3 "$src/methods.py" > "$work/methods.h"
build() {
    "${cc[@]}" --target="$1-linux-android34" -fPIE -pie -I"$work" -isystem /usr/include -isystem /usr/include/x86_64-linux-gnu \
        -Wl,--dynamic-linker=/apex/com.android.runtime/bin/linker"$2" \
        "$src/probe.c" "$root/system/lib$2/libhidlbase.so" "$root/apex/com.android.runtime/lib$2/bionic/libc.so" -o "$root/$3"
}
build aarch64 64 client
build armv7a '' server
(cd "$root"; find . -print0 | cpio --null -o -H newc --quiet) > "$work/initrd"
timeout 90 qemu-system-aarch64 -machine virt,accel=tcg -cpu cortex-a57 -m 512M \
    -nodefaults -nic none -display none -monitor none -serial stdio -no-reboot \
    -kernel "$kernel" -initrd "$work/initrd" -append 'console=ttyAMA0 quiet panic=-1' | tee "$work/log"
grep -qx 'R9 GUEST PASS' <(tr -d '\r' < "$work/log")
