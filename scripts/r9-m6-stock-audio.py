"""Stage R9-only Android 14 r29 source changes and wired policy offline."""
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
    "AudioFlinger.cpp": "3037f97a613d6ce2906f4719e76c37482e8dc9b36c1943b1a3bddf0b5af231a3",
    "DeviceHalHidl.cpp": "7bffac849c56172b104053953283650fb5cfb1452fca647556c0229beb096830",
    "AudioService.java": "cc15613584efc9a623575997b573574dcbf9dd1112f0b42aa9c93c9e47971e5e",
}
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
                () -> getDeviceSetForStreamDirect(AudioSystem.STREAM_MUSIC));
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
        audio_utils::lock_guard _l(mutex());
        audio_utils::lock_guard lock(hardwareMutex());
        if (mPrimaryHardwareDev == nullptr) return NO_INIT;
        return mPrimaryHardwareDev.load()->hwDevice()->setParameters(keyValuePairs);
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


def stage(trial, source, dest):
    data = (trial / "verified-inputs.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != VOLUME["MANIFEST"]:
        raise ValueError("unexpected trial manifest")
    for name in ("boot", "vendor", "system"):
        VOLUME["check_image"](trial / (name + ".img"), name, json.loads(data)[name])
    files = {}
    for directory, name, patch in ((JAVA, "AudioService.java", service),
                                   (AF, "AudioFlinger.cpp", flinger),
                                   (HAL, "DeviceHalHidl.cpp", hidl)):
        data = (source / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != PINS[name]:
            raise ValueError(name)
        files[directory + name] = patch(data.decode()).encode()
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
