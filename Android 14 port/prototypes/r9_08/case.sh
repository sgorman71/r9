#!/bin/bash
set -euo pipefail
scenario=${1:?choose baseline, expanded, usb, named or no-loader}
case "$scenario" in baseline|expanded|usb|named|no-loader) ;; *) exit 64 ;; esac
work=$(mktemp -d "$PWD/$scenario.XXXXXX")
ln -s "$PWD/src" "$PWD/Image" "$work/"
cp -a guest "$work/"
if [[ "$scenario" == baseline ]];then
 ln -s audio.primary.sdm660.so "$work/guest/vendor/lib/hw/audio.primary.default.so"
else
 cp -a extras/. "$work/guest/"
 cp trace.so "$work/guest/"
fi
case "$scenario" in usb|named|no-loader) touch "$work/guest/usb-test";; esac
case "$scenario" in named|no-loader) cp identity.so "$work/guest/trace.so";; esac
if [[ "$scenario" == no-loader ]];then
 mv "$work/guest/vendor/lib/libacdbloader.so" "$work/omitted.so"
fi
echo "$work"
(cd "$work"; bash src/run.sh) | tr -d '\r' >"$scenario.txt"
