#!/bin/bash
set -eu
python -B "$(realpath src)/../r9_06/fixtures.py" >fixtures.inc
bin=$PWD/android-ndk-r26d/toolchains/llvm/prebuilt/linux-x86_64
mkdir -p guest/{dev,sys,proc,tmp,apex} stl
cp -r "$bin/sysroot/usr/include/c++/v1/." stl/
sed -i 's/__ndk1/__1/g' stl/__config_site
"$bin/bin/aarch64-linux-android34-clang" -static -O2 src/init.c -o guest/init
build(){
 local inc=inc$1 compiler=$2 name=$3 lib=$4
 shift 4
 flags=(-I. -I$inc/system/libfmq/base -I$inc/hardware/libhardware/include -I$inc/system/media/audio/include)
 for dir in $inc/system/{libhidl/{base,transport},libfmq,libhwbinder,libbase,core/{libutils,libsystem,libcutils}}/include $inc/system/logging/liblog/include_vndk $inc/generated-headers/system/libhidl/transport/base/1.0/*/gen; do flags+=("-I$dir");done
 "$bin/bin/$compiler-clang++" -Wno-inconsistent-missing-override -fno-rtti -std=c++17 -O2 -nostdinc++ -isystem stl -nostdlib++ "${flags[@]}" src/$name.cpp -Lguest/system/$lib "$@" -lhidlbase -lfmq -lutils -lcutils -llog -ldl -lbase -lc++ -o guest/$name
}
build 31 armv7a-linux-androideabi31 server lib -l:android.hardware.audio@6.0-impl.so -l:android.hardware.audio@6.0.so
build 34 aarch64-linux-android34 client lib64
build 31 armv7a-linux-androideabi31 sink lib -shared -fPIC
mkdir -p guest/vendor/lib/hw
mv guest/sink guest/vendor/lib/hw/audio.primary.default.so
