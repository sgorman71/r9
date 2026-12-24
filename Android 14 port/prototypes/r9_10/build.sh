#!/bin/bash
set -euo pipefail
platform=${R8_SETUP:?Set R8_SETUP to a staged R9-08 working directory}
clang="$platform/android-ndk-r26d/toolchains/llvm/prebuilt/linux-x86_64/bin/armv7a-linux-androideabi31-clang"
"$clang" -O2 -shared -fPIC src/mixer.c "$(realpath src)/../r9_09/cal.c" src/pcm.c src/speaker.c "$platform/src/trace.c" -ldl -o model.so
bin=$platform/android-ndk-r26d/toolchains/llvm/prebuilt/linux-x86_64
inc=$platform/inc34
python3 -B "$(realpath "$platform/src")/../r9_06/fixtures.py" >fixtures.inc
flags=(-I. -I"$inc/system/libfmq/base")
for dir in "$inc"/system/{libhidl/{base,transport},libfmq,libhwbinder,libbase,core/{libutils,libsystem,libcutils}}/include "$inc"/system/logging/liblog/include_vndk "$inc"/generated-headers/system/libhidl/transport/base/1.0/*/gen;do flags+=("-I$dir");done
"$bin/bin/aarch64-linux-android34-clang++" -Wno-inconsistent-missing-override -fno-rtti -std=c++17 -O2 -nostdinc++ -isystem "$platform/stl" -nostdlib++ "${flags[@]}" src/client.cpp -L"$platform/guest/system/lib64" -lhidlbase -lfmq -lutils -lcutils -llog -ldl -lbase -lc++ -o client
