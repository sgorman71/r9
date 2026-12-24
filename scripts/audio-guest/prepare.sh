#!/usr/bin/env bash
# Offline setup. Supply a package cache and the extracted Google image root.
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
cache=$(realpath "${1:?pass the Debian package cache directory}")
image=$(realpath "${2:?pass the extracted GSI root containing system/}")
mkdir tools android
while read -r hash path; do
    package="$cache/${path##*/}"
    printf '%s  %s\n' "$hash" "$package" | sha256sum -c --quiet -
    dpkg-deb -x "$package" tools
done < "$src/packages.sha256"
while read -r hash path; do
    from="$image/$path"
    if [[ $path == apex/* ]]; then
        from="$image/system/system_ext/$path"
    fi
    install -D -m 0644 "$from" "android/$path"
done < "$src/runtime.sha256"
(cd android; sha256sum --quiet -c "$src/runtime.sha256")
