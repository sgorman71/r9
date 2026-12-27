#!/bin/bash
# Offline only. Intercept both platform tools, including calls with no device.
set -eu
cd "$(dirname "$0")/.."
adb() {
    case "$*" in
        '-d get-serialno') echo mock-private-id ;;
        '-s mock-private-id shell '*)
            shift 3
            case "$*" in
                'getprop ro.product.model') echo "$MODEL" ;;
                'getprop ro.boot.slot_suffix') echo "$SLOT" ;;
                'getprop ro.build.version.release') echo 12 ;;
                'getprop ro.build.version.incremental') echo eng.FiiO.20241105.121144 ;;
                'getprop ro.boot.flash.locked') echo 0 ;;
                'getprop sys.boot_completed') echo 1 ;;
                'timeout 3 update_engine_client '*) echo "$OTA" ;;
                'for p in ro.product.model '*) bash -n -c "$*" ;;
                *'check bootctl get-number-slots'*)
                    bash -n -c "$*" || return 1
                    echo "detail query"
                    [[ "$*" == *'for i in 0 1'* && "$*" == *'check lpdump'* ]] ;;
                *) return 1 ;;
            esac ;;
        *) return 1 ;;
    esac
}
fastboot() { [[ "$*" == --version ]] && echo "mock tools"; }
export MODEL='FiiO R9' SLOT=_b OTA=UPDATE_STATUS_IDLE
run_audit() { (source scripts/r9-m6-audit.sh) 2>&1; }
reject() {
    local result
    if result=$(run_audit); then exit 1; fi
    [[ "$result" == *STOP* && "$result" != *'detail query'* ]]
}
result=$(run_audit)
[[ "$result" == *'detail query'* && "$result" == *'mock tools'* && "$result" != *mock-private-id* ]]
MODEL=other reject
SLOT=_a reject
OTA=UPDATE_STATUS_DOWNLOADING reject
OTA=NOT_UPDATE_STATUS_IDLE reject
echo "Mock USB baseline and four stop cases passed"
