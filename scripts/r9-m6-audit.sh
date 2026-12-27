#!/bin/bash
# Run on macOS with an already authorized USB connection. Output goes to stdout.
set -uo pipefail
export PATH="$PATH:$HOME/Library/Android/sdk/platform-tools:/opt/homebrew/bin:/usr/local/bin"
unset ADB_SERVER_SOCKET ANDROID_ADB_SERVER_ADDRESS ANDROID_ADB_SERVER_PORT ANDROID_SERIAL
stop() { echo "STOP — $*" >&2; exit 1; }
command -v adb >/dev/null || stop "Android platform-tools (adb) missing."
serial=$(adb -d get-serialno 2>/dev/null) || stop "Need one authorized USB device running Android."
[ -n "$serial" ] && [ "$serial" != unknown ] || stop "Missing USB identity."
query() { adb -s "$serial" shell "$@" | tr -d '\r'; }
model=$(query getprop ro.product.model) || stop "USB query failed."
[ "$model" = "FiiO R9" ] || stop "Expected FiiO R9."
echo "M6 read-only USB audit $(date -u +%FT%TZ)"
query 'for p in ro.product.model ro.build.version.release ro.build.version.incremental ro.build.version.security_patch ro.vendor.build.security_patch ro.boot.slot_suffix ro.boot.flash.locked ro.boot.vbmeta.device_state ro.boot.verifiedbootstate ro.boot.veritymode ro.boot.dynamic_partitions ro.virtual_ab.enabled ro.build.ab_update ro.vndk.version sys.boot_completed; do echo "$p=$(getprop "$p")"; done; uname -r' || stop "Cannot read baseline."
[ "$(query getprop ro.boot.slot_suffix)" = _b ] &&
[ "$(query getprop ro.build.version.release)" = 12 ] &&
[ "$(query getprop ro.build.version.incremental)" = eng.FiiO.20241105.121144 ] &&
[ "$(query getprop ro.boot.flash.locked)" = 0 ] &&
[ "$(query getprop sys.boot_completed)" = 1 ] || stop "Unexpected baseline. Review the properties above."
status=$(query 'timeout 3 update_engine_client --follow 2>&1 | head -1')
echo "Updater $status"
[[ "$status" =~ (^|[^[:alnum:]_])UPDATE_STATUS_IDLE([^[:alnum:]_]|$) ]] || stop "Updater idle state unconfirmed."
query '
check() { echo ">>> $*"; timeout 8 "$@" 2>&1; echo "exit=$?"; }
check bootctl get-number-slots
check bootctl get-current-slot
check bootctl get-active-boot-slot
check bootctl get-snapshot-merge-status
for i in 0 1; do
    check bootctl get-suffix "$i"
    check bootctl is-slot-bootable "$i"
    check bootctl is-slot-marked-successful "$i"
done
cd /dev/block/by-name || exit 1
for p in super boot_a boot_b recovery_a recovery_b recovery vbmeta_a vbmeta_b dtbo_a dtbo_b; do
    ls -l "$p" 2>&1
    if [ -b "$p" ]; then
        dev=$(readlink -f "$p")
        echo "$p sectors (512 bytes)"
        cat "/sys/class/block/${dev##*/}/size" 2>&1
    fi
done
for p in boot_a boot_b recovery_a recovery_b; do
    if [ -b "$p" ] && [ -r "$p" ]; then check sha256sum "$p"; else echo "$p hash unavailable"; fi
done
for i in 0 1; do
    echo "Logical metadata slot $i"
    check lpdump --slot="$i"
done
' || stop "Incomplete USB or partition query."
if command -v fastboot >/dev/null; then fastboot --version | head -1; else echo "Mac fastboot tool absent"; fi
echo "Unknown or denied queries remain unverified. No recovery entry or boot test performed."
