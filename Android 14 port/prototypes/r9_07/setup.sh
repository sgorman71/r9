#!/bin/bash
# Use a new build directory with src symlinked to prototypes/r9_07.
set -euo pipefail
scratch=${1:?Supply the local directory containing R9 system.img and vendor.img}
kb=$(realpath src/../..)
fetch() {
  if [[ ! -e "$1" ]]; then curl -fLSs --retry 2 "$2" -o "$1"; fi
  echo "$3  $1" | sha256sum -c -
}
fetch sys.zip https://dl.google.com/android/repository/sys-img/android/arm64-v8a-34_r04.zip 1447958a4c6747c44390ac5f5f4c894be6d1dfce93868a0385a95c5f0ae4c339
fetch ndk.zip https://dl.google.com/android/repository/android-ndk-r26d-linux.zip eefeafe7ccf177de7cc57158da585e7af119bb7504a63604ad719e4b2a328b54
fetch 31.tgz https://android.googlesource.com/platform/prebuilts/vndk/v31/+archive/refs/heads/main/arm/include.tar.gz aabc8da4a352e2f9f3bee272ee1bc49e07032dd0d4ee4f08adaff2e811a45594
fetch 34.tgz https://android.googlesource.com/platform/prebuilts/vndk/v34/+archive/refs/heads/main/arm64/include.tar.gz 96eb6446396b19e84a4490afc9984b330d87dadb9fe6403357ff4f94a9bb0b77
unzip -oq sys.zip arm64-v8a/kernel-ranchu arm64-v8a/system.img arm64-v8a/build.prop
gzip -dc arm64-v8a/kernel-ranchu >Image
unzip -oq ndk.zip '*/toolchains/llvm/prebuilt/linux-x86_64/*'
for i in 31 34;do mkdir -p inc$i;tar xzf "$i.tgz" -C inc$i;done
python -B src/extract31.py "$scratch" >arm32.hash
python -B src/extract34.py >arm64.hash
for i in 32 64;do diff -u "$kb/analysis/r9-07-arm$i.txt" "arm$i.hash";done
