#!/system/bin/sh
set -eu
[ "$(getprop vendor.fiio.check.ready)" = 1 ] || exit 1
set --
for key in sn wifi bt nb; do
    value=$(getprop "vendor.fiio.check.$key")
    case "$value" in
        true|false) set -- "$@" "$value" ;;
        *) exit 1 ;;
    esac
done
for key in sn wifi bt nb; do
    setprop "pensir.check.file.$key" "$1"
    shift
done
