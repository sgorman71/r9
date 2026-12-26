# Sourced only in the isolated service recorder guest, after M4 read-only mounts.
# Use a private sysfs fixture and null character devices, never USB passthrough.
[ "$$" = 1 ] && [ -f /image-test ] && [ -f /ready ] || exit 1
export PATH=/system/bin:/bin
/fiio/inventory && exit 1
mkdir -p /mnt/vendor/persist/fiio
touch /mnt/vendor/persist/fiio/sn_num
ln -s fiio/sn_num /mnt/vendor/persist/wlan_mac.bin
/fiio/probe
test "$(./getprop vendor.fiio.check.ready)" = 1
/fiio/inventory
test "$(./getprop pensir.check.file.sn)" = true
for key in wifi bt nb; do test "$(./getprop pensir.check.file.$key)" = false; done
echo 'PASS ordered presence-only inventory'
export PATH=/bin
mount -t tmpfs tmpfs /sys
mkdir -p /sys/class/scsi_generic
slot() {
    leaf=devices/platform/test/$2/host0/scsi_generic/sg$1
    mkdir -p "/sys/$leaf/device"
    echo "$3" >"/sys/$leaf/device/type"
    ln -s "../../$leaf" "/sys/class/scsi_generic/sg$1"
}
slot 0 usb1 0
slot 1 usb2 5
slot 2 internal 5
mknod /dev/sg0 c 1 3
mknod /dev/sg2 c 1 3
/fiio/events &
watcher=$!
sleep 1
kill -0 "$watcher"
test "$(./getprop vendor.fiio.cd.mask)" = 0
mknod /dev/sg1 c 1 3
sleep 1
test "$(./getprop vendor.fiio.cd.mask)" = 2
# Invoke the actual scripts against recorder Binder endpoints. This small
# guest does not have Android init, so trigger dispatch is checked separately.
/fiio/usbin_ctrl
/fiio/usbin_ctrl
test "$(./getprop sys.fiio.cd.state)" = 1
test "$(grep -c '^activity broadcast -a com.fiio.cd.insert --es DEV_NAME /dev/sg1$' /events)" = 1
unlink /dev/sg1
sleep 1
test "$(./getprop vendor.fiio.cd.mask)" = 0
/fiio/usbout_ctrl
test "$(./getprop sys.fiio.cd.state)" = 0
grep -qx 'activity broadcast -a com.fiio.cd.eject --es DEV_NAME /dev/sg1' /events
test "$(wc -l </events)" = 4
kill "$watcher"
cat /events
echo 'PASS filtered optical attach and detach'
echo 'R9 SERVICE GUEST PASS'
