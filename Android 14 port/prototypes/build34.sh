#!/bin/sh
set -eu
cd "$(dirname "$0")"
ZIG=${ZIG:-zig}
out=${R9_CLIENT:-/tmp/r9-api34.so}
obj=$(mktemp)
trap 'rm -f "$obj"' EXIT
"$ZIG" clang -cc1 -triple aarch64-unknown-linux-android34 -O2 -ffreestanding -fno-builtin -mrelocation-model pic -emit-obj -Wall -Werror client34.c -o "$obj"
"$ZIG" ld.lld -shared -z defs -Bsymbolic "$obj" -o "$out"
