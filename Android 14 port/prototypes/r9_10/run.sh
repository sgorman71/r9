#!/bin/bash
set -euo pipefail
p=$(realpath "${R8_SETUP:?R9-08 work directory}")
w=$(mktemp -d "$PWD/run.XXXXXX")
echo "$w"
ln -s "$p/Image" "$p/src" "$w/"
cp -a "$p/guest" "$w/"
cp -a "$p/extras/." "$w/guest/"
cp model.so "$w/guest/trace.so"
if [[ ${MODE:-full} != cvd ]];then cp client "$w/guest/client";fi
if [[ ${MODE:-full} == isolated || ${MODE:-full} == missing || ${MODE:-full} == stream ]];then sed -i "s/^vendor.audio.feature.spkr_prot.enable=true/vendor.audio.feature.spkr_prot.enable=false/" "$w/guest/audio.props";fi
case ${MODE:-full} in stream|stockstream|missing) touch "$w/guest/stream";; esac
cd "$w"
echo '2930e9c2988c41cd84912fd413c3274b30f1398c6086f0104a5dcd3ebe0914b1  guest/vendor/lib/libacdbloader.so
cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78  guest/vendor/lib/hw/audio.primary.sdm660.so'|sha256sum -c -
mkdir -p guest/dev/snd
touch guest/dev/snd/controlC0
if [[ ${MODE:-full} == stream || ${MODE:-full} == stockstream ]];then touch guest/dev/snd/pcmC0D13p;fi
if [[ ${MODE:-full} != cvd ]];then touch guest/dev/msm_audio_cal guest/dev/ion;fi
echo MTP >guest/platform
bash src/run.sh > trace
