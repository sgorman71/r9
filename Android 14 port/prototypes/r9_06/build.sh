#!/bin/bash
set -eu
python -B src/fixtures.py >fixtures.inc
bin=$PWD/android-ndk-r26d/toolchains/llvm/prebuilt/linux-x86_64
cxx=$bin/bin/x86_64-linux-android34-clang++
mkdir -p guest/{dev,sys,proc,tmp,apex} stl
cp -r "$bin/sysroot/usr/include/c++/v1/." stl/
sed -i 's/__ndk1/__1/g' stl/__config_site
"$bin/bin/x86_64-linux-android34-clang" -static -O2 src/init.c -o guest/init
flags=(-I. -Iinc/system/libfmq/base)
for dir in inc/system/{libhidl/{base,transport},libfmq,libhwbinder,libbase,core/{libutils,libsystem,libcutils}}/include inc/system/logging/liblog/include_vndk inc/generated-headers/system/libhidl/transport/base/1.0/*/gen; do flags+=("-I$dir");done
"$cxx" -Wno-inconsistent-missing-override -fno-rtti -std=c++17 -O2 -nostdinc++ -isystem stl -nostdlib++ "${flags[@]}" src/client.cpp -Lguest/system/lib64 -lhidlbase -lfmq -lutils -lcutils -llog -lbase -lc++ -o guest/test
