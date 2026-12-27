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
case ${1:-baseline} in
baseline|volume)
    if [[ ${1:-baseline} == volume ]]; then cc+=(-DR9_VOLUME); fi
    build aarch64 64 client
    build armv7a '' server ;;
vintf)
    lib=$root/system/lib64
    python3 "$src/vintf.py" "$2" "$root" "$3"
    clang-19 --target=aarch64-linux-gnu -std=c++17 -nostdinc++ -fno-exceptions -fno-rtti \
        -Wall -Wextra -Werror -O2 -fPIE -isystem tools/usr/lib/llvm-19/include/c++/v1 \
        -isystem tools/usr/aarch64-linux-gnu/include -c "$src/vintf.cpp" -o "$work/client.o"
    "${cc[@]}" --target=aarch64-linux-android34 -pie -Wl,--dynamic-linker=/apex/com.android.runtime/bin/linker64 \
        "$work/client.o" "$lib/libvintf.so" "$lib/libc++.so" \
        "$root/apex/com.android.runtime/lib64/bionic/libc.so" -o "$root/client" ;;
bindings|control|playback|primary)
    lib=$root/system/lib64
    name=android.hardware.audio@6.0.so
    if [[ $1 != control ]]; then
        python3 "$src/bindings.py" "$lib/$name" "$work/$name"
        mv "$work/$name" "$lib/$name"
    fi
    flags=() server_libs=() client_libs=()
    if [[ $1 == primary ]]; then flags=(-DR9_PRIMARY); fi
    if [[ $1 == playback ]]; then
        echo "5c9908fd2590b901b62eba6f4855f58a61877c3b1f487508b499c5e5ec166e23  $lib/$name" | sha256sum -c -
        python3 -B "$src/stage-fmq.py" "${2:?provide M4 system.img}" "$root"
        flags=(-DR9_PLAYBACK)
        server_libs=("$root/system/lib/libfmq.so")
        client_libs=("$lib/libfmq.so")
    fi
    for role in registry factory; do
        "${cc[@]}" --target=armv7a-linux-android34 -fPIE -pie -D"BUILD_${role^^}" \
            -isystem /usr/include -isystem /usr/include/x86_64-linux-gnu \
            -Wl,--dynamic-linker=/apex/com.android.runtime/bin/linker \
            "$src/registry.c" "${flags[@]}" "${server_libs[@]}" "$root/system/lib/libhidlbase.so" "$root/apex/com.android.runtime/lib/bionic/libc.so" -o "$root/$role"
    done
    clang-19 --target=aarch64-linux-gnu -std=c++17 -nostdinc++ -fno-exceptions -fno-rtti \
        -Wall -Wextra -Werror -O2 -fPIE -isystem tools/usr/lib/llvm-19/include/c++/v1 \
        -isystem tools/usr/aarch64-linux-gnu/include "${flags[@]}" -c "$src/client.cpp" -o "$work/client.o"
    "${cc[@]}" --target=aarch64-linux-android34 -pie -Wl,--dynamic-linker=/apex/com.android.runtime/bin/linker64 \
        "$work/client.o" "${client_libs[@]}" "$lib/$name" "$lib/libhidlbase.so" "$lib/libc++.so" \
        "$root/apex/com.android.runtime/lib64/bionic/libc.so" -o "$root/client" ;;
*) exit 2 ;;
esac
(cd "$root"; find . -print0 | cpio --null -o -H newc --quiet) > "$work/initrd"
timeout 90 qemu-system-aarch64 -machine virt,accel=tcg -cpu cortex-a57 -m 512M \
    -nodefaults -nic none -display none -monitor none -serial stdio -no-reboot \
    -kernel "$kernel" -initrd "$work/initrd" -append 'console=ttyAMA0 quiet panic=-1' | tee "$work/log"
if [[ ${1:-} == vintf ]]; then
    case "$3" in
        no-ext) expected='1 0 1'; grep -q 'Vndk version 31' "$work/log" ;;
        missing-hal) expected='1 0 1'; grep -q 'IAllocator/ashmem' "$work/log" ;;
        bad-policy) expected='0 1 1'; grep -q 'Sepolicy version 99.0' "$work/log" ;;
        bad-kernel) expected='0 1 1'; grep -q 'CONFIG_ANDROID_BINDER_DEVICES' "$work/log" ;;
        *) expected='1 1 0' ;;
    esac
    grep -qx "VINTF result $expected" <(tr -d '\r' < "$work/log")
    exit 0
fi
grep -qx 'R9 GUEST PASS' <(tr -d '\r' < "$work/log")

case ${1:-baseline} in
volume)
    test "$(grep -c 'R9 DAC zero, Low, detent, mute and rejection PASS' "$work/log")" = 2 ;;
playback)
    for pass in 1 2; do
        grep -q "Sink $pass verified 620 PCM frames and released queues" "$work/log"
    done
    grep -q 'PCM reject, recovery, close and reopen PASS' "$work/log" ;;
primary) grep -q 'R9 primary device DAC and gain PASS' "$work/log" ;;
bindings) grep -q 'Generated openDevice and openPrimaryDevice PASS' "$work/log" ;;
control)
    grep -q 'Control: volume reached R9 setMasterVolumeDac ID 2' "$work/log"
    grep -q 'Untranslated volume rejected by mock' "$work/log" ;;
esac
