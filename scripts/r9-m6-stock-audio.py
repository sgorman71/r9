"""Stage R9-only Android 14 r17 source changes and wired policy offline."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
PROFILE = runpy.run_path(str(HERE / "r9-m6-audio-profiles.py"))
VOLUME = runpy.run_path(str(HERE / "r9-m6-volume.py"))
PINS = {
    "AudioFlinger.cpp": "b8b107554ca40e3ab9ebc81de8337b2db65598047dbe0a3f86001057e53576b1",
    "DeviceHalHidl.cpp": "5bb010aa87d9ddecc9fe7ee01ab2d36c1f35cbc2f912723641e2f3f9fdd4704b",
    "AudioService.java": "eb6fc1d44f8c0ba445c8e4c6731eac400947dcc853d5d5b0783e28bc6270afbf",
    "VolumeDialogImpl.java": "a617d845e9dcfbd54b9c6e82c7592256b6851f96d25f4b301869964a7e0f1cbb",
    "status_bar.xml": "05aa5a57dcc3483c5d18b32c3833dab38bf832b2ed590a94e64e90c476c80a41",
    "volume_dialog_row.xml": "cf8b8b1c66553102364eefe69ab5e5e7b88f5fb37da60b09d23ac2355d02f2af",
}
UI = "frameworks/base/packages/SystemUI/"
LAYOUT = UI + "res/layout/"
VOLUME_UI = UI + "src/com/android/systemui/volume/"
STATUS_UI = UI + "src/com/android/systemui/statusbar/"
JAVA = "frameworks/base/services/core/java/com/android/server/audio/"
HAL = "frameworks/av/media/libaudiohal/impl/"
AF = "frameworks/av/services/audioflinger/"
PCM = ("primary output", "raw", "deep_buffer")


def policy(files):
    PROFILE["profiles"](files)
    ET.register_namespace("xi", "http://www.w3.org/2001/XInclude")
    root = ET.fromstring(files[PROFILE["FALLBACK"]])
    path = './modules/module[@name="primary"]'
    target = root.find(path)
    stock = ET.fromstring(files[PROFILE["STOCK"]]).find(path)
    for name in PCM:
        port = f'./mixPorts/mixPort[@name="{name}"]'
        new = target.find(port)
        for profile in stock.find(port).findall("profile"):
            old = new.find(f'profile[@format="{profile.get("format")}"]')
            if old is not None:
                new.remove(old)
            new.append(profile)
    for name in ("Wired Headphones", "Wired Headset"):
        target.find("devicePorts").append(stock.find(f'./devicePorts/devicePort[@tagName="{name}"]'))
        route = stock.find(f'./routes/route[@sink="{name}"]')
        route.set("sources", ",".join(PCM))
        target.find("routes").append(route)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def edit(text, anchor, addition, replace=False):
    if text.count(anchor) != 1:
        raise ValueError(anchor)
    return text.replace(anchor, ("" if replace else anchor) + addition)


def service(src):
    src = edit(src, 'private static final String TAG = "AS.AudioService";',
               '\n    private volatile R9StockAudio mR9StockAudio;')
    for prop, value in (("steps", "120"), ("default", "0")):
        src = edit(src, f'SystemProperties.getInt("ro.config.media_vol_{prop}", -1)', value, True)
    src = edit(src, 'public void onSystemReady() {\n        mSystemReady = true;', """
        mR9StockAudio = new R9StockAudio(mAudioHandler, mContentResolver,
                () -> getDeviceSetForStreamDirect(AudioSystem.STREAM_MUSIC),
                device -> setStreamVolumeInt(AudioSystem.STREAM_MUSIC, 0, device, false, TAG, true));
        mR9StockAudio.start();""")
    src = edit(src, 'case AudioSystem.AUDIO_STATUS_SERVER_DIED:',
               '\n                    if (mR9StockAudio != null) mR9StockAudio.invalidate();')
    src = edit(src, 'AudioSystem.setParameters("restarting=false");',
               '\n        if (mR9StockAudio != null) mR9StockAudio.reconnected();')
    # arg2 is unused on these two queued adjustments. Preserve the original
    # stream object and dispatch so message ordering and persistence are unchanged.
    for spaces, condition in ((24, "streamTypeAlias"), (20, "!force && streamType")):
        indent = " " * spaces
        anchor = f"device,\n{indent}0,\n{indent}streamState,\n{indent}0);"
        src = edit(src, anchor, anchor.replace(indent + "0,", indent +
                   f"mR9StockAudio != null && {condition} == AudioSystem.STREAM_MUSIC\n"
                   f"{indent}        ? mR9StockAudio.request(device, streamState.getIndex(device)) : 0,"), True)
    src = edit(src, "setDeviceVolume((VolumeStreamState) msg.obj, msg.arg1);", """
                    if (mR9StockAudio == null || msg.arg2 == 0) {
                        setDeviceVolume((VolumeStreamState) msg.obj, msg.arg1);
                    } else {
                        mR9StockAudio.dispatch(msg.arg2,
                                () -> setDeviceVolume((VolumeStreamState) msg.obj, msg.arg1));
                    }""".strip(), True)
    src = edit(src, "mObservedDeviceSet = deviceSet;", """
            if (mStreamType == AudioSystem.STREAM_MUSIC && mR9StockAudio != null) {
                mR9StockAudio.reset();
            }""")
    call = 'mAudioSystem.setStreamVolumeIndexAS(mStreamType, index, device)'
    return edit(src, call + ';', f"""int status = {call};
            if (mR9StockAudio != null) {{
                mR9StockAudio.applied(mStreamType, device, index, mIndexMax,
                        isFullyMuted() || status != AudioSystem.AUDIO_STATUS_OK
                        || isFixedVolumeDevice(device) || isFullVolumeDevice(device)
                        || isAbsoluteVolumeDevice(device));
            }}""", True)


def flinger(src):
    src = edit(src, 'namespace android {', '#include <string_view>\nnamespace android {', True)
    return edit(src, 'filterReservedParameters(filteredKeyValuePairs, IPCThreadState::self()->getCallingUid());', """
    if (std::string_view(keyValuePairs.c_str(), keyValuePairs.size()).find("r9_local")
            != std::string_view::npos) {
        if (ioHandle != AUDIO_IO_HANDLE_NONE || IPCThreadState::self()->getCallingUid() != 1000
                || keyValuePairs != filteredKeyValuePairs) return PERMISSION_DENIED;
        Mutex::Autolock _l(mLock);
        AutoMutex lock(mHardwareLock);
        if (mPrimaryHardwareDev == nullptr) return NO_INIT;
        return mPrimaryHardwareDev->hwDevice()->setParameters(keyValuePairs);
    }""")


def hidl(src):
    src = edit(src, 'namespace android {', """#if MAJOR_VERSION == 6
#include <android-base/file.h>
#include <android-base/properties.h>
#include <binder/IPCThreadState.h>
#include <hidl/HidlBinderSupport.h>
#include <hwbinder/Parcel.h>
#include <string_view>
#include "stock-control.h"
#endif
namespace android {
#if MAJOR_VERSION == 6
#include "stock-hidl.h"
#endif""", True)
    return edit(src, """status_t DeviceHalHidl::setParameters(const String8& kvPairs) {
    TIME_CHECK();
    if (mDevice == 0) return NO_INIT;""", """
#if MAJOR_VERSION == 6
    if (std::string_view(kvPairs.c_str(), kvPairs.size()).find("r9_local")
            != std::string_view::npos) {
        if (::android::IPCThreadState::self()->getCallingUid() != 1000
                || !mPrimaryDevice || !mDevice->isRemote()
                || ::android::base::GetProperty("ro.vendor.build.fingerprint", "") !=
                   "qti/R9/sdm660_64:12/SKQ1.220319.001/FiiO11051208:user/release-keys")
            return PERMISSION_DENIED;
        // UID 1000 is shared. Require the system_server process domain too.
        std::string context;
        const auto pid = ::android::IPCThreadState::self()->getCallingPid();
        if (pid <= 0 || !::android::base::ReadFileToString(
                "/proc/" + std::to_string(pid) + "/attr/current", &context)
                || std::string_view(context.c_str()) != "u:r:system_server:s0")
            return PERMISSION_DENIED;
        r9::Request command{};
        if (!r9::parse(kvPairs.c_str(), kvPairs.size(), command)) return BAD_VALUE;
        auto remote = hardware::toBinder<hardware::audio::V6_0::IDevice>(mDevice);
        if (!remote) return NO_INIT;
        return r9::apply(command, [&](unsigned op, unsigned arg) {
            return r9Call(remote, op, arg);
        }) ? OK : INVALID_OPERATION;
    }
#endif""")


def dialog(src):
    return edit(src, "final boolean isMusicStream = row.stream == AudioManager.STREAM_MUSIC;", """
        if (isMusicStream) {
            R9Level level = row.view.findViewWithTag("r9_level");
            if (level != null) level.update(ss.levelMax == 120 && !ss.routedToBluetooth
                    ? ss.level : -1);
        }""")


def volume_row(src):
    anchor = '        <FrameLayout\n            android:id="@+id/volume_row_slider_frame"'
    return edit(src, anchor, """        <com.android.systemui.volume.R9Level
            android:tag="r9_level"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:gravity="center"
            android:minHeight="48dp"
            android:textSize="13sp"
            android:textColor="?android:attr/colorControlNormal"
            android:visibility="gone" />
""" + anchor, True)


def status_bar(src):
    anchor = '                    <include layout="@layout/ongoing_call_chip" />'
    return edit(src, anchor, """
                    <com.android.systemui.statusbar.R9Playback
                        android:layout_width="wrap_content"
                        android:layout_height="match_parent"
                        android:gravity="center_vertical"
                        android:textAppearance="@style/TextAppearance.StatusBar.Clock"
                        android:textSize="9sp"
                        android:includeFontPadding="false"
                        android:maxLines="2"
                        android:ellipsize="end"
                        android:visibility="gone" />""")


def stage(trial, source, dest):
    data = (trial / "verified-inputs.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != VOLUME["MANIFEST"]:
        raise ValueError("unexpected trial manifest")
    for name in ("boot", "vendor", "system"):
        VOLUME["check_image"](trial / (name + ".img"), name, json.loads(data)[name])
    files = {}
    for directory, name, patch in ((JAVA, "AudioService.java", service),
                                   (AF, "AudioFlinger.cpp", flinger),
                                   (LAYOUT, "status_bar.xml", status_bar),
                                   (LAYOUT, "volume_dialog_row.xml", volume_row),
                                   (VOLUME_UI, "VolumeDialogImpl.java", dialog),
                                   (HAL, "DeviceHalHidl.cpp", hidl)):
        data = (source / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != PINS[name]:
            raise ValueError(name)
        files[directory + name] = patch(data.decode()).encode()
    for path, name in ((VOLUME_UI, "R9Level.java"), (STATUS_UI, "R9Pcm.java"),
                       (STATUS_UI, "R9Playback.java")):
        files[path + name] = (HERE / "framework-guest/systemui" / name).read_bytes()
    files[JAVA + "R9StockAudio.java"] = (HERE / "framework-guest/volume/R9StockAudio.java").read_bytes()
    for name in ("stock-control.h", "stock-hidl.h"):
        files[HAL + name] = (HERE / "audio-guest" / name).read_bytes()
    files[PROFILE["FALLBACK"][1:]] = policy(PROFILE["load"](trial / "vendor.img"))
    dest.mkdir()
    for path, data in files.items():
        output = dest / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("trial", "source", "dest"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    stage(args.trial, args.source, args.dest)
