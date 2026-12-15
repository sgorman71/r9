#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "$*" in
    ""|--shortcut-only) ;;
    *) echo "Usage: bash scripts/install-apps.sh [--shortcut-only]" >&2; exit 2 ;;
esac
device() { adb -d shell "$@"; }
[[ $(device getprop ro.product.model) == "FiiO R9" ]] || { echo "Expected FiiO R9" >&2; exit 1; }
case "$(device getprop ro.build.version.incremental)" in
    eng.FiiO.20241105.121144|eng.FiiO.20260625.025021) ;;
    *) echo "Unknown firmware" >&2; exit 1 ;;
esac
native=$(device cmd package query-activities --components -a android.intent.action.MAIN \
    -c android.intent.category.LAUNCHER -p com.android.settings)
shortcut=settings-shortcut/build/settings-shortcut.apk
case "$native" in
    "No activities found")
        target=$(device cmd package resolve-activity --brief -a android.settings.SETTINGS -p com.android.settings)
        grep -q '^com.android.settings/' <<< "$target" || { echo "No Settings target" >&2; exit 1; }
        test -s "$shortcut" || { echo "Build the shortcut first" >&2; exit 1; } ;;
    com.android.settings/*) shortcut="" ;;
    *) echo "Unexpected launcher query result" >&2; exit 1 ;;
esac
if [[ $# == 0 ]]; then adb -d install -r app/build/rgb-lab.apk; fi
if [[ -n "$shortcut" ]]; then
    adb -d install -r "$shortcut"
else
    echo "Native Settings entry present. Skipping shortcut."
fi
