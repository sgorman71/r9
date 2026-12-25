#!/system/bin/sh
set -eu
for key in sn wifi bt nb; do
    value=$(getprop "vendor.fiio.check.$key")
    case "$value" in
        true|false) setprop "pensir.check.file.$key" "$value" ;;
        *) exit 1 ;;
    esac
done
