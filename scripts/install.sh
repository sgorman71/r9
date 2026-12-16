#!/bin/bash
# Run from the extracted kit. No slot selection, unlock, wipe or flash retry.
set -euo pipefail
cd "$(dirname "$0")/.." || exit 1
export LC_ALL=C MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*'
export PATH="$PWD/platform-tools:$PATH"
unset ANDROID_SERIAL
stage="checking the kit"
trap 'if (( $? != 0 )) && [[ $stage != setup ]]; then echo "Stopped while $stage. Keep power connected. See advanced-installation.md before continuing." >&2; fi' EXIT
stop() { echo "$*" >&2; exit 1; }
confirm() {
    local answer
    read -r -p "Type $1 here and press Enter to continue, or press Enter alone to stop: " answer
    [[ "$answer" == "$1" ]] || stop "Cancelled."
}
hash() {
    local line
    [[ -f "$1" ]] || stop "Missing $1. Check the extracted kit."
    if command -v sha256sum >/dev/null; then line=$(sha256sum "$1")
    else line=$(shasum -a 256 "$1"); fi
    [[ ${line%% *} == "$2" ]] || stop "Wrong checksum for $1. Download a clean copy."
}
rgb() { hash a12-rgb.img 980b74e08bbb486b889b4d83f027fd591f9485b6cdec71130975ebb06ffa176d; }
apps() {
    hash app/build/rgb-lab.apk d76eb7355c402dcda54b8a6e7b1ba5e520f4b4279e5fcac779e13078ad7bb684
    hash settings-shortcut/build/settings-shortcut.apk 7a901eddf1fec2ba2398e0c55bd9d27b0502e5c1cf7d348e70fe47973c8bfa25
}
echo "Unofficial R9 Android 12 beta | At your own risk. Data loss or a bricked device is possible."
hash a12-stock-boot.img c8a914959bdaca2b58a8a18391e733c94f7deebde5f5fb770d23e8608a213411
rgb
apps
stage=setup
source scripts/install-tools.sh
find_tools
echo "Platform Tools found in $(dirname "$(command -v adb)")"
echo "Keep your R9 unlocked. Tap Allow if it asks about USB debugging."
initial=$(adb devices | tr -d '\r' | awk 'NR>1 && NF {print $2}')
case "$initial" in
    device) ;;
    "") stop "No device detected. Check the rear USB-C data cable and USB debugging, then reopen the script." ;;
    unauthorized) stop "Unlock the R9, tap Allow for this computer and reopen the script." ;;
    offline) stop "R9 is offline. Reconnect the cable and reopen the script." ;;
    *) stop "Connect only one R9. Close emulators and check USB permissions and drivers." ;;
esac
one_usb() {
    local devices
    devices=$(adb devices | tr -d '\r' | awk 'NR>1 && NF {print $1, $2}')
    [[ "$devices" == "$serial device" && $(adb -d get-serialno | tr -d '\r') == "$serial" ]] ||
        stop "Connect only the same R9 by USB, unlock it and allow debugging."
    local other
    other=$(fastboot devices) || stop "Cannot check Fastboot devices."
    [[ -z $other ]] || stop "Disconnect other Fastboot devices."
}
serial=$(adb -d get-serialno | tr -d '\r') || stop "Connect one R9 by USB and approve debugging."
[[ $serial =~ ^[A-Za-z0-9_.-]+$ && $serial != unknown ]] || stop "Cannot identify USB device."
device() { adb -s "$serial" shell "$@" | tr -d '\r'; }
check_android() {
    one_usb
    [[ $(device getprop ro.product.model) == 'FiiO R9' &&
       $(device getprop ro.boot.flash.locked) == 0 &&
       $(device getprop sys.boot_completed) == 1 &&
       $(device getprop ro.boot.slot_suffix) == "_$slot" &&
       $(device getprop ro.build.version.release) == "$version" &&
       $(device getprop ro.build.version.incremental) == "$build" &&
       $(device uname -r) == "$kernel" ]] || stop "Unexpected device, lock, boot, slot or firmware state. Do not continue."
    local status
    status=$(device 'timeout 2 update_engine_client --follow 2>&1 | head -1')
    [[ $status =~ (^|[^A-Z_])UPDATE_STATUS_IDLE([^A-Z_]|$) ]] || stop "Cannot confirm that the updater is idle."
}
one_usb
version=$(device getprop ro.build.version.release)
active=$(device getprop ro.boot.slot_suffix)
running=$(device getprop ro.build.version.incremental)
echo "Android $version | active slot $active | build $running"
[[ $(device getprop ro.boot.flash.locked) == 0 ]] || stop "Bootloader locked or status unknown. Stop here."
case "$version" in
    10) slot=a; build=eng.FiiO.20260625.025021; kernel=4.14.163-perf ;;
    12) slot=b; build=eng.FiiO.20241105.121144; kernel=4.19.157-perf ;;
    *) stop "Unsupported Android version." ;;
esac
check_android
metadata_digest=b1ae8846d540c62bcc45d9b5be9c307919d4ae4979c1420f4b7a7a4a7c733e3f
zip=R9-A12beta-20241105.zip
digest=c99afd1758cb18f042b32329d5d80162d7d1646317f37b29d9a18594b234f10a
if [[ $slot == a ]]; then
    echo "Android 10 on A. Proceed only with known stock 1.0.6 on A and permission to replace B."
    if [[ ! -f $zip ]]; then
        echo "Save $zip beside scripts as described in step 2. Leave it zipped."
        read -r -p "Once the download finishes, press Enter to check the ZIP. " _
    fi
    hash "$zip" "$digest"
    hash a12-metadata.bin "$metadata_digest"
else
    echo "Android 12 on B. Proceed only with the stock beta on B and known stock 1.0.6 preserved on A."
    echo "Confirm Settings, Equalizer and audio work. If RGB is already installed, stop here."
fi
echo "The script cannot prove slot history. Confirm backups and recovery access. Pause and mute audio."
echo "The R9 will restart to check both slots. Leave the recovery menu alone. Keep this window open."
confirm CHECK
check_android
stage="checking recovery Fastboot"
adb -s "$serial" reboot fastboot
fb() { fastboot -s "$serial" "$@"; }
fastboot_id() {
    local list
    list=$(fastboot devices | tr -d '\r' | awk 'NF {print $1, $2}')
    [[ $list == "$serial fastboot" ]] || stop "Expected only the original R9 in Fastboot. Check USB and drivers."
}
require_var() {
    local output value
    output=$(fb getvar "$1" 2>&1) || stop "Fastboot could not read $1."
    value=$(printf '%s\n' "$output" | tr -d '\r' | awk -v key="$1:" '$1==key {print substr($0,length(key)+2)}')
    [[ $value == "$2" ]] || stop "Unexpected Fastboot value for $1. Expected $2."
}
slots() {
    fastboot_id
    require_var is-userspace yes
    require_var product sdm660_64
    require_var current-slot "$slot"
    require_var slot-count 2
    for s in a b; do
        require_var "slot-successful:$s" yes
        require_var "slot-unbootable:$s" no
    done
    if [[ $slot == b ]]; then require_var partition-size:boot_b 0x4000000; fi
}
for ((i=0;i<60;i++)); do
    [[ -z $(fastboot devices) ]] || break
    sleep 2
done
slots
if [[ $slot == b ]]; then
    echo "Both slots report successful and bootable. This replaces boot_b with the RGB kernel."
    echo "It leaves A untouched. Rollback remains untested. Do not interrupt power."
    echo "If you cancel here before flashing, choose Reboot system now to return to Android."
    confirm FLASH
    rgb
    slots
    stage="flashing boot_b. Do not retry or reboot automatically"
    fb flash boot_b a12-rgb.img || stop "Flash failed. Save the output and seek help."
    fastboot_id
    require_var current-slot b
    require_var slot-unbootable:b no
fi
stage="waiting for Android"
fb reboot
echo "Wait for Android. Unlock the R9 and allow USB debugging if prompted."
for ((i=0;i<120;i++)); do
    if [[ $(device getprop sys.boot_completed 2>/dev/null) == 1 ]]; then break; fi
    sleep 2
done
check_android
if [[ $slot == a ]]; then
    stage="preparing the official beta"
    echo "Copy and check the FiiO beta on internal storage. This does not start the upgrade."
    confirm COPY
    check_android
    hash "$zip" "$digest"
    hash a12-metadata.bin "$metadata_digest"
    tmp=$(device mktemp /data/local/tmp/r9-check.XXXXXX)
    [[ $tmp =~ ^/data/local/tmp/r9-check\.[A-Za-z0-9]+$ ]] || stop "Unexpected temporary path."
    adb -s "$serial" push a12-metadata.bin "$tmp"
    device chmod 644 "$tmp"
    applicable=$(device update_engine_client --verify --metadata="$tmp" 2>&1) || applicable=""
    device rm "$tmp"
    [[ $applicable == "Payload is applicable." || $applicable == *" Payload is applicable." ]] || stop "FiiO beta applicability check failed."
    dest="/sdcard/Download/$zip"
    present=$(device "if [ -e $dest ]; then echo yes; else echo no; fi")
    case "$present" in
        no) adb -s "$serial" push "$zip" "$dest" ;;
        yes) echo "Checking the existing ZIP without replacing it." ;;
        *) stop "Could not check the Download folder." ;;
    esac
    sum=$(device sha256sum "$dest")
    [[ ${sum%% *} == "$digest" ]] || stop "Wrong ZIP on the R9. Do not start the update."
    check_android
    echo "Ready. Selecting $zip in Local upgrade replaces B immediately."
    echo "Follow the guide, check stock audio after the update, then reopen the installation script on your computer."
else
    stage="installing apps. Do not flash again for an app error"
    echo "Android 12 booted on B. Install RGB Lab and the Settings shortcut if missing?"
    confirm APPS
    check_android
    apps
    R9_INSTALL_SERIAL="$serial" bash scripts/install-apps.sh
    echo "Open RGB Lab > Verify > Test pink. Only the knob should turn pink."
fi
