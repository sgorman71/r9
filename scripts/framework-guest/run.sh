#!/usr/bin/env bash
set -euo pipefail
umask 077
src=$(cd "$(dirname "$0")" && pwd)
parts=$(realpath "$1")
tools=$(realpath "$2")
verify_images() (
    cd "$parts"
    echo '672f068399f94a3b0d34eddd2098656259908d56416d5da007c545368ecbd836  SHA256SUMS' | sha256sum -c -
    sha256sum -c SHA256SUMS --strict
)
verify_images
(cd "$tools" && sha256sum -c "$src/runtime.sha256" --strict)
if [[ $4 == music || $4 == pcm || $4 == nodisplay || $4 == composition || $4 == virtual ]]; then (cd "$tools" && sha256sum -c "$src/compiler.sha256" --strict); fi
if [[ $4 == music ]]; then
    [[ $# == 5 || $# == 6 ]] || exit 2
    if [[ $# == 6 ]]; then set -- "$1" "$2" "$3" "$4" "$5" "$(realpath "$6")"; fi
elif (( $# > 5 )) && [[ $4 != virtual || $# != 6 || ($6 != --permission-probe && $6 != --keymint-probe && $6 != --canvas-probe) ]]; then
    echo "Only virtual accepts an optional sixth argument (--permission-probe, --keymint-probe or --canvas-probe)" >&2
    exit 2
fi
libc=
if [[ $4 == music || $4 == pcm ]]; then libc=$(realpath "${5:?provide M4 controls android directory}"); fi
if [[ $4 == virtual ]]; then libc=$(realpath "${5:?provide GSI ARM64 libc.so}"); fi
mkdir "$3"
cd "$3"
export PATH="$tools/usr/bin:$PATH" LD_LIBRARY_PATH="$tools/usr/lib/x86_64-linux-gnu"
mkdir -p root/{dev,sys,proc,bin,new}
cp "$tools/usr/bin/busybox" root/bin/
for mod in crc32c_generic crc16 mbcache jbd2 ext4 virtio_mmio virtio_blk binder_linux; do
    xz -dc "$(find "$tools/usr/lib/modules" -name "$mod.ko.xz")" > "root/$mod.ko"
done
extras=()
case "$4" in
    netfilter|audio) extras=(netfilter) ;;
    virt|framework|direct|nodisplay|composition|music|pcm|virtual) extras=(netfilter netlink) ;;
esac
for group in "${extras[@]}"; do
    (cd "$tools" && sha256sum -c "$src/$group.sha256" --strict)
    while read -r _ path; do
        mod=${path##*/}
        xz -dc "$tools/$path" > "root/${mod%.xz}"
        echo "/${mod%.xz}" >> root/modules
    done < "$src/$group.sha256"
done
install -m 755 "$src/init.sh" root/init
(cd root && find . -print0 | cpio --null -o -H newc --owner=0:0 > ../initrd)
drives=()
for part in system vendor system_ext product; do
    drives+=(-drive "if=none,id=$part,readonly=on,format=raw,file=$parts/$part.img"
             -device "virtio-blk-device,drive=$part")
done
case "$4" in
    ab) slot=androidboot.slot_suffix=_a ;;
    single|headless|memfd|netfilter|audio|virt|framework|direct|nodisplay|composition|music|pcm|virtual) slot= ;;
    *) exit 2 ;;
esac
python3 -B "$src/lab.py" "$parts" "$tools" "$4" "$libc" "${@:6}" >lab-build.log 2>&1
drives+=(-drive "if=none,id=lab,readonly=on,format=raw,file=$PWD/lab.img" -device virtio-blk-device,drive=lab)
if [[ $4 == virtual || $4 == music || $4 == pcm ]]; then
    # A fresh zero disk with writes confined to a temporary QEMU snapshot.
    truncate -s 1M persistent.raw
    export TMPDIR="$PWD"
    drives+=(-drive "if=none,id=persistent,snapshot=on,format=raw,file=$PWD/persistent.raw"
             -device virtio-blk-device,drive=persistent,serial=r9lab-persistent)
fi
# Bound a stalled boot without treating the observation timeout as a pass.
limit=240
if [[ $4 == framework || $4 == direct || $4 == nodisplay || $4 == composition || $4 == virtual ]]; then limit=390; fi
if [[ $4 == virtual ]]; then limit=2400; fi
if [[ ${6:-} == --permission-probe || ${6:-} == --keymint-probe ]]; then limit=3200; fi
if [[ ${6:-} == --canvas-probe ]]; then limit=5400; fi
if [[ $4 == pcm ]]; then limit=1800; fi
if [[ $4 == ab ]]; then limit=100; fi
exec 8</dev/null
if [[ $4 == music ]]; then
    limit=8100
    mkfifo -m 600 controls
    exec 8<>controls
fi
set +e
timeout -k 10 "$limit" qemu-system-aarch64 -machine virt,accel=tcg -cpu cortex-a72 -smp 3 -m 4096M \
    -nodefaults -nic none -display none -monitor none -serial stdio -no-reboot \
    -kernel "$tools"/boot/vmlinuz-*arm64 -initrd initrd "${drives[@]}" \
    -append "console=ttyAMA0 loglevel=7 printk.devkmsg=on panic=-1 lsm=selinux enforcing=1 androidboot.hardware=r9lab androidboot.fstab_suffix=default androidboot.boot_devices=virtio $slot androidboot.mode=normal androidboot.serialno=R9LAB" <&8 \
    | stdbuf -o0 tr -d '\r' >log
status=("${PIPESTATUS[@]}")
set -e
verify_images
if [[ $4 == virtual || $4 == music || $4 == pcm ]]; then cmp -n 1048576 persistent.raw /dev/zero; fi
[[ ${status[1]} == 0 ]] || exit 1
case ${status[0]} in
    124) echo "Observation window ended after $limit seconds" ;;
    0) echo "Guest powered down or restarted" ;;
    *) exit "${status[0]}" ;;
esac
python3 -B "$src/report.py" log > report.json
cat report.json
