#!/bin/bash
# Start in a new work directory with src pointing at prototypes/r9_08.
set -euo pipefail
scratch=$(realpath "${1:?local beta image directory}")
previous=$(realpath src/../r9_07)
kb=$(realpath src/../..)
# Optional reuse of an already verified R9-07 toolchain and emulator image.
if [[ -z ${R7_SETUP:-} ]]; then
  mkdir platform
  ln -s "$previous" platform/src
  (cd platform; bash src/setup.sh "$scratch")
  R7_SETUP="$PWD/platform"
fi
for f in Image inc31 inc34 android-ndk-r26d arm64-v8a;do ln -s "$(realpath "$R7_SETUP/$f")" "$f";done
python -B "$previous/extract31.py" "$scratch" >arm32.hash
python -B "$previous/extract34.py" >arm64.hash
for i in 32 64;do diff -u "$kb/analysis/r9-07-arm$i.txt" "arm$i.hash";done
bash src/stage.sh "$scratch"
for f in closure.tsv resources.txt candidates.tsv references.txt; do diff -u "$kb/analysis/r9-08-$f" "$f";done
