#!/bin/bash
set -euo pipefail
p=$(realpath "${R8_SETUP:?R9-08 work directory}")
w=$(mktemp -d "$PWD/run.XXXXXX")
echo "$w"
ln -s "$p/Image" "$p/src" "$w/"
cp -a "$p/guest" "$w/"
cp -a "$p/extras/." "$w/guest/"
cp model.so "$w/guest/trace.so"
cp client "$w/guest/client"
cd "$w"
echo '2930e9c2988c41cd84912fd413c3274b30f1398c6086f0104a5dcd3ebe0914b1  guest/vendor/lib/libacdbloader.so
bb994bf869338f4717494d311bd950ff9a2a9c64eb6078495ad3391878783add  guest/vendor/lib/libcirrusspkrprot.so
cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78  guest/vendor/lib/hw/audio.primary.sdm660.so' | sha256sum -c -
mkdir -p guest/dev/snd
touch guest/dev/snd/controlC0 guest/dev/msm_audio_cal guest/dev/ion guest/stream
echo MTP >guest/platform
mode=${MODE:-stream}
case "$mode" in
  stream|missing|tavil|headphone)
    sed -i 's/^vendor.audio.feature.spkr_prot.enable=true/vendor.audio.feature.spkr_prot.enable=false/' guest/audio.props ;;
  stockstream) ;;
  feedback|ordered) touch guest/dev/snd/pcmC0D40c guest/dev/snd/pcmC0D0p ;;
  *) exit 64 ;;
esac
touch "guest/$mode"
if [[ $mode != missing ]]; then touch guest/dev/snd/pcmC0D13p; fi
bash src/run.sh > trace
