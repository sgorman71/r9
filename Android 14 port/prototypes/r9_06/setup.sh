#!/bin/bash
# Run in a new build directory with src linked to prototypes/r9_06.
set -euo pipefail
fetch() {
  if [[ ! -e "$1" ]]; then curl -fLSs --retry 2 "$2" -o "$1"; fi
  echo "$3  $1" | sha256sum -c -
}
fetch sys.zip https://dl.google.com/android/repository/sys-img/android/x86_64-34_r04.zip b57f6386af25b0fe5488e77196b43c03778c6760e6f4311611d090391b9cb2b3
fetch ndk.zip https://dl.google.com/android/repository/android-ndk-r26d-linux.zip eefeafe7ccf177de7cc57158da585e7af119bb7504a63604ad719e4b2a328b54
fetch hdr.tar.gz https://android.googlesource.com/platform/prebuilts/vndk/v34/+archive/refs/heads/main/x86_64/include.tar.gz 03791ef649df48d86f4dc6bb240c991e11b6abdbf60799f0bbb40dd9d6ee6833
unzip -oq sys.zip x86_64/kernel-ranchu x86_64/system.img x86_64/build.prop
unzip -oq ndk.zip '*/toolchains/llvm/prebuilt/linux-x86_64/*'
mkdir -p inc
tar xzf hdr.tar.gz -C inc
python -B src/extract.py >library-hashes
diff -u "$(realpath src)/../../analysis/r9-06-libs.txt" library-hashes
