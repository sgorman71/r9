#!/bin/bash
# Offline only. Fake tools in a fresh directory, never the owner's USB device.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
kit="$tmp/kit with spaces"
mkdir -p "$kit"/{platform-tools,scripts,app/build,settings-shortcut/build}
cp scripts/install*.sh scripts/install.command "$kit/scripts/"
cd "$kit"
touch a12-{stock-boot.img,rgb.img,metadata.bin} R9-A12beta-20241105.zip app/build/rgb-lab.apk settings-shortcut/build/settings-shortcut.apk
echo fixture > settings-shortcut/build/settings-shortcut.apk
cat > platform-tools/mock <<'MOCK'
#!/bin/bash
set -eu
tool=${0##*/}
echo "$tool $*" >> events
case "$tool $*" in
    "sha256sum "*)
        if [[ $scenario == bad-hash || ( $scenario == changed && -f recovery && $1 == a12-rgb.img ) ]]; then
            echo invalid
        elif [[ $1 == a12-metadata.bin ]]; then sed -n "s/^metadata_digest=//p" scripts/install.sh
        elif [[ $1 == R9* ]]; then echo "$digest"
        else awk -v file="$1" '$1=="hash" && $2==file {print $3} $1=="rgb()" && file=="a12-rgb.img" {sub(/;$/,"",$5); print $5}' scripts/install.sh; fi ;;
    "sleep "*) ;;
    "adb devices")
        echo 'List of devices attached'
        if [[ $scenario == unauthorized ]]; then echo 'ABC unauthorized'; else echo 'ABC device'; fi
        if [[ $scenario == multiple ]]; then echo 'DEF device'; fi ;;
    "adb -d get-serialno") echo ABC ;;
    "adb -s ABC reboot fastboot") touch recovery ;;
    "adb -s ABC shell getprop ro.product.model") if [[ $scenario == wrong ]]; then echo R7; else echo 'FiiO R9'; fi ;;
    "adb -s ABC shell getprop ro.boot.flash.locked") if [[ $scenario == locked ]]; then echo 1; else echo 0; fi ;;
    "adb -s ABC shell getprop sys.boot_completed") echo 1 ;;
    "adb -s ABC shell getprop ro.boot.slot_suffix") if [[ $scenario == reversed || ( $scenario == fallback && -f restarted ) ]]; then echo _a; else echo "_$slot"; fi ;;
    "adb -s ABC shell getprop ro.build.version.release") echo "$version" ;;
    "adb -s ABC shell getprop ro.build.version.incremental") if [[ $scenario == unsupported ]]; then echo unknown; elif [[ $slot == b ]]; then echo eng.FiiO.20241105.121144; else echo eng.FiiO.20260625.025021; fi ;;
    "adb -s ABC shell uname -r") if [[ $slot == b ]]; then echo 4.19.157-perf; else echo 4.14.163-perf; fi ;;
    "adb -s ABC shell timeout "*) if [[ $scenario == busy ]]; then echo FINALIZING; else echo 'onStatusUpdate(UPDATE_STATUS_IDLE (0), 0)'; fi ;;
    "adb -s ABC shell mktemp "*) echo /data/local/tmp/r9-check.123456 ;;
    "adb -s ABC shell update_engine_client "*) if [[ $scenario == rejected ]]; then echo rejected; exit 1; else echo 'Payload is applicable.'; fi ;;
    "adb -s ABC shell if "*) if [[ $scenario == existing ]]; then echo yes; else echo no; fi ;;
    "adb -s ABC shell sha256sum "*) if [[ $scenario == existing ]]; then echo mismatch; else echo "$digest  file"; fi ;;
    "adb -s ABC shell chmod "*|"adb -s ABC shell rm "*|"adb -s ABC push "*) ;;
    "adb -s ABC shell cmd package query"*) echo "No activities found" ;;
    "adb -s ABC shell cmd package resolve"*) echo "com.android.settings/.Settings" ;;
    "adb -s ABC install -r "*) echo Success ;;
    "fastboot devices")
        if [[ -f recovery ]]; then
            if [[ $scenario == disconnected ]]; then exit 0; elif [[ $scenario == other ]]; then echo 'XYZ fastboot'; else printf 'ABC\tfastboot\r\n'; fi
        fi ;;
    "fastboot -s ABC getvar "*)
        case "$4" in
            is-userspace) value=yes; if [[ $scenario == bootloader ]]; then value=no; fi ;;
            product) value=sdm660_64; if [[ $scenario == product ]]; then value=unknown; fi ;;
            current-slot) value=$slot ;;
            slot-count) value=2 ;;
            slot-successful:?) value=yes ;;
            slot-unbootable:?) value=no; if [[ $scenario == unsafe ]]; then value=yes; fi ;;
            partition-size:boot_b) value=0x4000000; if [[ $scenario == size ]]; then value=0x8000000; fi ;;
            *) exit 1 ;;
        esac
        printf '%s: %s\r\nFinished. Total time: 0.003s\r\n' "$4" "$value" >&2 ;;
    "fastboot -s ABC flash boot_b a12-rgb.img") [[ $scenario != failed ]] ;;
    "fastboot -s ABC reboot") rm recovery; touch restarted ;;
    *) echo "Unexpected $tool $*" >&2; exit 2 ;;
esac
MOCK
chmod +x platform-tools/mock
for t in adb fastboot sha256sum sleep; do ln -s mock "platform-tools/$t"; done
export digest=c99afd1758cb18f042b32329d5d80162d7d1646317f37b29d9a18594b234f10a
export scenario version slot
run_case() {
    scenario=$1; version=$2; slot=b
    if [[ $version == 10 ]]; then slot=a; fi
    rm -f recovery restarted
    : > events
    result=0
    printf 'CHECK\n%s\nAPPS\n' "$3" | /bin/bash scripts/install.sh >log 2>&1 || result=$?
    if [[ $scenario == ok ]]; then
        if ((result)); then cat log; exit 1; fi
    else
        ((result != 0)) || exit 1
        if grep -q ' install ' events; then exit 1; fi
    fi
    if grep -Eq 'set-active|--wipe| flash ' events; then
        [[ $version == 12 && ( $scenario == ok || $scenario == failed || $scenario == fallback ) ]]
        [[ $(grep -c ' flash ' events) == 1 ]]
        grep -qx 'fastboot -s ABC flash boot_b a12-rgb.img' events
    fi
    echo "PASS Android $version $scenario"
}
for reason in bad-hash changed wrong locked unauthorized multiple unsupported busy reversed disconnected other bootloader product unsafe size; do
    run_case "$reason" 12 FLASH
done
run_case declined 12 NO
run_case declined 10 NO
run_case failed 12 FLASH
[[ -f recovery ]]
run_case fallback 12 FLASH
run_case ok 12 FLASH
[[ $(grep -c ' install -r ' events) == 2 ]]
for reason in existing rejected; do
    run_case "$reason" 10 COPY
    if grep -q 'push R9-' events; then exit 1; fi
done
run_case ok 10 COPY
grep -q 'push R9-' events
