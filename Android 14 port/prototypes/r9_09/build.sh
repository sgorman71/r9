#!/bin/bash
set -euo pipefail
platform=${R8_SETUP:?Set R8_SETUP to a staged R9-08 working directory}
clang="$platform/android-ndk-r26d/toolchains/llvm/prebuilt/linux-x86_64/bin/armv7a-linux-androideabi31-clang"
"$clang" -O2 -shared -fPIC src/mixer.c "$platform/src/trace.c" -ldl -o model.so
