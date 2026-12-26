#!/bin/busybox sh
set -eu
[ "$$" = 1 ] || exit 1
export PATH=/bin
/bin/busybox --install -s /bin
trap 'poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
for mod in crc32c_generic crc16 mbcache jbd2 ext4 virtio_mmio virtio_blk binder_linux; do
    insmod "/$mod.ko"
done
sleep 1
for disk in /dev/vd?; do
    label=$(dd if="$disk" bs=1 skip=1144 count=16 2>/dev/null | tr -d "\000")
    case "$label" in
        system) mount -t ext4 -o ro "$disk" /gsi; mount -o bind /gsi/system /system ;;
        product|system_ext|vendor) mount -t ext4 -o ro "$disk" "/$label" ;;
        *) exit 1 ;;
    esac
done
ln -s /system_ext/apex /apex
export LD_LIBRARY_PATH=/apex/com.android.runtime/lib64/bionic:/system/lib64
if [ -f /image-test ]; then
    test -s /vendor/lib/hw/audio.primary.sdm660.so
    test -s /vendor/lib/hw/android.hardware.audio@6.0-impl.so
    test "$(readlink /system/vendor)" = /vendor
    test "$(readlink /system/system_ext)" = /system_ext
    test "$(readlink /system/product)" = /product
    # The utility library needs the standard audio SONAME. Exercise both resolutions.
    scoped=$(awk '$1=="setenv" && $2=="LD_PRELOAD" {print $3}' /system/etc/init/audioserver.rc)
    base=/system/lib64/android.hardware.audio@6.0.so
    util=/system/lib64/android.hardware.audio@6.0-util.so
    test "$scoped" = /system/lib64/r9/android.hardware.audio@6.0.so
    LD_PRELOAD="$util" /system/bin/sh -c 'cat /proc/$$/maps; :' >/control
    LD_PRELOAD="$scoped:$util" /system/bin/sh -c 'cat /proc/$$/maps; :' >/selected
    grep -Fq "$base" /control
    if grep -Fq "$scoped" /control; then exit 1; fi
    grep -Fq "$scoped" /selected
    if grep -Fq "$base" /selected; then exit 1; fi
    echo 'PASS four mounts and scoped audio loader control'
else
    ln -s /product /system/product
    ln -s /system_ext /system/system_ext
    ln -s /apex/com.android.runtime/bin/linker64 /system/bin/linker64
    ln -s toybox /system/bin/sleep
    ln -s toolbox /system/bin/getprop
    ln -s toolbox /system/bin/setprop
    ln -s toolbox /vendor/bin/setprop
fi
test -s /system/product/etc/build.prop
test -s /system/system_ext/apex/com.android.vndk.v31.apex
for abi in lib lib64; do
    test "$(find "/apex/com.android.vndk.v31/$abi" -name '*.so' | wc -l)" = 134
done
echo 'Mounted both images and verified VNDK 31'
mkdir -p /dev/socket /mnt/vendor/persist /data/misc/r9-logs
chmod 700 /data/misc/r9-logs
cp /ready.prop /dev/__properties__
/recorder >/events &
sleep 1
test -e /ready
cd /system/bin
if [ -f /fiio/guest.sh ]; then . /fiio/guest.sh; exit 0; fi
./fiio_restart_wifi.sh
./fiio_restart_bt.sh
grep -qx 'activity broadcast -a fiio.factory.restart.wifi' /events
grep -qx 'activity broadcast -a fiio.factory.restart.bt' /events
echo 'PASS fiio_restart_wifi fiio_restart_bt'
./output_logs.sh
grep -qx 'audio fixture 3' /data/misc/r9-logs/flinger.txt
grep -qx 'audio fixture 4' /data/misc/r9-logs/policy.txt
grep -q 'AudioFlinger.*guest-record' /data/misc/r9-logs/audio.txt
for f in /data/misc/r9-logs/*; do test "$(stat -c %a "$f")" = 600; done
echo 'PASS output_logs'
marker=/mnt/vendor/persist/fiio_factory
ln -s /events "$marker"
/vendor/bin/r9-factory-probe
test "$(./getprop vendor.fiio.factory.pending)" = 0
unlink "$marker"
touch "$marker"
/vendor/bin/r9-factory-probe
./fiio_init
test "$(wc -l </events)" = 2
./setprop sys.boot_completed 1
./fiio_init
test "$(grep -c '^package uninstall -k --user 0 ' /events)" = 6
test "$(grep -c '^package clear --user 0 ' /events)" = 6
echo 'PASS fiio_init_service'
mknod /dev/sg1 c 1 3
./r9-usbin-ctrl
./r9-usbin-ctrl
test "$(./getprop sys.fiio.cd.state)" = 1
test "$(grep -c '^activity broadcast -a com.fiio.cd.insert --es DEV_NAME /dev/sg1$' /events)" = 1
echo 'PASS usbin_ctrl'
unlink /dev/sg1
./r9-usbout-ctrl
test "$(./getprop sys.fiio.cd.state)" = 0
grep -qx 'activity broadcast -a com.fiio.cd.eject --es DEV_NAME /dev/sg1' /events
echo 'PASS usbout_ctrl'
test "$(wc -l </events)" = 18
cat /events
echo 'R9 SERVICE GUEST PASS'
