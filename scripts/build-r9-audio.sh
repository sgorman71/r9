#!/usr/bin/env bash
# Use a dedicated, clean android-14.0.0_r17 checkout. Never install the output.
set -eo pipefail
if [[ $# != 2 ]]; then
    echo "usage: $0 AOSP_ROOT VERIFIED_STAGE" >&2
    exit 2
fi
stage=$(cd "$2" && pwd -P)
cd "$1"
test -f build/envsetup.sh
test -f build/soong/soong_ui.bash
grep -Eq '^BUILD_ID[[:space:]]*:?=[[:space:]]*UQ1A\.231205\.015[[:space:]]*$' build/make/core/build_id.mk
python3 - "$stage" <<'PY'
from pathlib import Path
import hashlib
import sys
stage = Path(sys.argv[1])
paths = {
    "frameworks/av/services/audioflinger/AudioFlinger.cpp": "b8b107554ca40e3ab9ebc81de8337b2db65598047dbe0a3f86001057e53576b1",
    "frameworks/av/media/libaudiohal/impl/DeviceHalHidl.cpp": "5bb010aa87d9ddecc9fe7ee01ab2d36c1f35cbc2f912723641e2f3f9fdd4704b",
    "frameworks/base/services/core/java/com/android/server/audio/AudioService.java": "eb6fc1d44f8c0ba445c8e4c6731eac400947dcc853d5d5b0783e28bc6270afbf",
    "frameworks/base/services/core/java/com/android/server/audio/R9StockAudio.java": None,
    "frameworks/av/media/libaudiohal/impl/stock-control.h": None,
    "frameworks/av/media/libaudiohal/impl/stock-hidl.h": None,
}
updates = {}
for name, expected in paths.items():
    dst = Path(name)
    data = (stage / name).read_bytes()
    if dst.is_symlink() or not dst.resolve().is_relative_to(Path.cwd()) or not data:
        raise SystemExit(f"unsafe source path or empty input {name}")
    before = dst.read_bytes() if dst.exists() else None
    if before == data:
        continue
    if (hashlib.sha256(before).hexdigest() if before is not None else None) != expected:
        raise SystemExit(f"unexpected source or local edits in {name}")
    updates[dst] = data
for dst, data in updates.items():
    dst.write_bytes(data)
PY
if [[ ${R9_STAGE_ONLY:-0} == 1 ]]; then
    echo "Source overlay staged without compiling"
    exit 0
fi
[[ $(uname -sm) == 'Linux x86_64' ]]
export OUT_DIR="$PWD/out-r9-audio"
source build/envsetup.sh
lunch aosp_arm64-user
m -j"${R9_JOBS:-2}" services libaudioflinger libaudiohal@6.0
system="$OUT_DIR/target/product/generic_arm64/system"
test -s "$system/framework/services.jar"
unzip -tq "$system/framework/services.jar"
for lib in libaudioflinger.so libaudiohal@6.0.so; do
    readelf -h "$system/lib64/$lib" | grep -Eq 'Machine:.*AArch64'
done
(cd "$system" && sha256sum framework/services.jar lib64/libaudioflinger.so lib64/libaudiohal@6.0.so)
readelf -dW "$system/lib64/libaudiohal@6.0.so" > "$OUT_DIR/r9-audio-needed.txt"
if ! grep -Fq 'Shared library: [/system/lib64/hw/r9.so]' "$OUT_DIR/r9-audio-needed.txt" ||
    grep -Fq 'Shared library: [android.hardware.audio@6.0.so]' "$OUT_DIR/r9-audio-needed.txt"; then
    echo "Compilation finished. HOLD for scoped R9 HIDL translation." >&2
    exit 3
fi
echo 'Dependency path verified. Offline artifacts only.'
