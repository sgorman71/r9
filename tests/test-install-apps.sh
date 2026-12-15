#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Mock adb for every invocation. Never use the attached device here.
adb() {
    case "$*" in
        "-d shell getprop ro.product.model") echo "FiiO R9" ;;
        "-d shell getprop ro.build.version.incremental") echo "$build" ;;
        "-d shell cmd package query-activities "*) echo "$native" ;;
        "-d shell cmd package resolve-activity "*) echo "$target" ;;
        "-d install -r "*) echo "$4" ;;
        *) exit 2 ;;
    esac
}
export -f adb
export build=eng.FiiO.20241105.121144 native="No activities found" target=com.android.settings/.Home
shortcut=settings-shortcut/build/settings-shortcut.apk
lab=app/build/rgb-lab.apk
test -s "$shortcut"
run_installer() { bash scripts/install-apps.sh "$@"; }
[[ $(run_installer) == "$lab"$'\n'"$shortcut" ]]
[[ $(run_installer --shortcut-only) == "$shortcut" ]]
native=com.android.settings/.Settings
[[ $(run_installer) == "$lab" ]]
[[ -z $(run_installer --shortcut-only) ]]
reject_install() {
    local result
    if result=$(run_installer 2>/dev/null); then exit 1; fi
    [[ -z "$result" ]]
}
native=unexpected
reject_install
native="No activities found"
target="No activity found"
reject_install
build=unknown
target=com.android.settings/.Home
reject_install
echo "PASS: missing and native icons, shortcut only, invalid query, missing target and unknown firmware"
