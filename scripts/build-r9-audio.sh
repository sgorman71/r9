#!/usr/bin/env bash
# Use a dedicated, clean android-14.0.0_r17 checkout. Never install the output.
set -eo pipefail
if [[ $# != 2 ]]; then
    echo "usage: $0 AOSP_ROOT VERIFIED_STAGE" >&2
    exit 2
fi
scripts=$(cd "$(dirname "$0")" && pwd -P)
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
    "frameworks/base/packages/SystemUI/src/com/android/systemui/volume/VolumeDialogImpl.java": 'a617d845e9dcfbd54b9c6e82c7592256b6851f96d25f4b301869964a7e0f1cbb',
    "frameworks/base/packages/SystemUI/res/layout/status_bar.xml": '05aa5a57dcc3483c5d18b32c3833dab38bf832b2ed590a94e64e90c476c80a41',
    "frameworks/base/packages/SystemUI/res/layout/volume_dialog_row.xml": 'cf8b8b1c66553102364eefe69ab5e5e7b88f5fb37da60b09d23ac2355d02f2af',
    "frameworks/base/packages/SystemUI/src/com/android/systemui/volume/R9Level.java": None,
    "frameworks/base/packages/SystemUI/src/com/android/systemui/statusbar/R9Pcm.java": None,
    "frameworks/base/packages/SystemUI/src/com/android/systemui/statusbar/R9Playback.java": None,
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
m -j"${R9_JOBS:-2}" services libaudioflinger libaudiohal@6.0 SystemUI
system="$OUT_DIR/target/product/generic_arm64/system"
ui="$OUT_DIR/target/product/generic_arm64/system_ext/priv-app/SystemUI/SystemUI.apk"
test -s "$ui"
unzip -tq "$ui"
sha256sum "$ui"
test -s "$system/framework/services.jar"
unzip -tq "$system/framework/services.jar"
for lib in libaudioflinger.so libaudiohal@6.0.so; do
    readelf -h "$system/lib64/$lib" | grep -Eq 'Machine:.*AArch64'
done
(cd "$system" && sha256sum framework/services.jar lib64/libaudioflinger.so lib64/libaudiohal@6.0.so)
# Keep the original outputs intact for reproducible rebuilds and review.
trial=$(mktemp -d "$OUT_DIR/r9-linked.XXXXXXXX")
python3 "$scripts/r9-m6-audio-link.py" "$system/lib64/libaudiohal@6.0.so" "$trial/libaudiohal@6.0.so"
echo "Offline adapter only. Verify the translated client in the target image before packaging."
