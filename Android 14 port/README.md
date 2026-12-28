# FiiO R9 Android 14 port

**Paused after the owner returned to Android 12 on B. No listening build or installable ROM.** The modified A system reached a launcher with SELinux enforcing. The owner signed into Play, installed a player and saw playback advance. They heard **silence** on the 4.4 mm headphone output in PO. No subsequent hardware result establishes working audio. The owner ended the trial. The next useful work is offline.

Read [the integration sequence](00-integration.md) before assigning work. The experiment used one unlocked R9. Slot names below describe that experiment only. Returning to B produced the Android data-corruption prompt and required fresh setup. B firmware preservation did **not** protect user data. Do not retry A, change slots, wipe, start a VM, alter the owner’s apps or run a listening test on the strength of these notes.

## Assignments

| Lead | Read and return |
|---|---|
| Coordinator | [00 · Integration](00-integration.md) — lock one baseline, settle interfaces and decide what can advance. |
| Build and compatibility | [01 · Reproduce the build](01-build.md) — distinguish tracked r17 staging from local SystemUI work. Return a verified build manifest and dependency diff. |
| Boot and storage | [02 · Startup, storage and return](02-boot-storage.md) — separate DTBO, ICE checker and XMOS faults. Return boot and data survival evidence. |
| Images and release | [03 · Signing and release](03-signing-release.md) — reconcile actual partition geometry and chain. Return a readback and recovery assessment before any write proposal. |
| Audio control | [04 · Audio controls](04-audio-controls.md) — prove one primary, safe levels, selector mapping and mute through failures. |
| Playback | [05 · Playback](05-playback.md) — trace a known file to the DAC. Separate source, negotiated format and measured output. |
| FiiO integration | [06 · Device experience](06-fiio-experience.md) — map stock behaviors to Android 14 services, Settings, SystemUI and lights. |
| Apps and networking | [07 · Google and connectivity](07-google-connectivity.md) — identify actual dependencies, Ethernet behavior, permissions and clean-install failures. |

## Evidence and precedence

Use the numbered chapters for current decisions, the [trial ledger](../docs/android-14-handoff.md) for recorded procedures, hashes and failures, and the [milestone map](../docs/android-14-roadmap.md) for older lab reproductions. When accounts differ, first match **image, slot, data history and test environment**. A later guest pass cannot clear an earlier device failure. A successful B app update says nothing about A. The most recent hardware and owner reports supersede future-tense plans in historical records.

| Earlier guide | Where the evidence lives | Why it matters |
|---|---|---|
| [§§1–6](research/01-platform.md) | Platform, GSI inputs, vendor closure and framework mixtures | Stock B observations and initial DSU assessment. The experiment used direct A placement. |
| [§7](research/07-audio-interface.md) | API comparisons, parcel layout, controls, effects and callbacks | Same HIDL version, incompatible request numbering. Check the [table](#binding-table) below. |
| [§§8–9](research/08-controls.md) | Rotary input, tables, output switch and converter tests | Keep the stock index units and the distinction between connector and output. |
| [§§10–14](research/10-playback.md) | Profiles, PCM, I2S, DSP, clock and startup | Follow the setup order across sections. Advertised formats alone cannot prove delivery. |
| [§§15–17](research/15-binder.md) | ARM64 client, ARM32 recorder, negative controls and replay | Preserve the mismatch control as well as the translated case. |
| [§18](research/18-vintf.md) | VINTF profiles, kernel and optional providers | Static compatibility missed the Binder collision and missing consumers’ behavior. |

The pre-split guide is preserved at [d4c6359](https://github.com/sgorman71/r9/tree/d4c6359/Android%2014%20port). Original section numbers are stable identifiers. The original inventory's references to sections 3 and 18.3 refer to [system dependencies](research/01-platform.md#3-what-a-generic-system-image-would-change) and [service risks](research/18-vintf.md#183-other-services-and-feature-risks).

## Data consumers

The collapsible tables below are executable inputs. [methods.py](../scripts/audio-guest/methods.py) and [bindings.py](../scripts/audio-guest/bindings.py) split this file at the first matching summary. [r9-inventory.py](../scripts/r9-inventory.py) reads the first CSV by filename and fence. Preserve the labels, spacing, order and rows until the consumers migrate together. Keep these tables out of automated Markdown reformatting. Use the [parity checks](01-build.md#guide-regression-checks).

Other original data files, with row counts excluding headers, are [grouped imports (12)](research/r9-android14-summary.csv), [symbols (2,394)](research/r9-android14-symbols.csv), [vendor closure (31)](research/r9-vendor-closure.csv), [framework combinations (11)](research/r9-framework-scenarios.csv) and [missing references (728)](research/r9-framework-gaps.csv). Blank cells in the initial provider comparison mean the check required an image. Use the expanded results before classifying a missing symbol.

## Binding table

<details>
<summary>IPrimaryDevice method IDs and call sites · 49 rows</summary>

| ID | Android 14 request | GSI address | Stock and vendor method | Stock address | Vendor case | Vendor call |
|---:|---|---|---|---|---|---|
| 1 | initCheck | 0x51468 | initCheck | 0x444c8 | 0x49ecc | 0x4a478 |
| 2 | setMasterVolume | 0x51718 | setMasterVolumeDac | 0x4475c | 0x49efc | 0x4a4d8 |
| 3 | getMasterVolume | 0x519c4 | setCodecParam | 0x44a40 | 0x49f12 | 0x4a4fe |
| 4 | setMicMute | 0x51bd4 | getCodecParam | 0x44d18 | 0x49f28 | 0x4a524 |
| 5 | getMicMute | 0x51e7c | setEqParam | 0x44f84 | 0x49f3e | 0x4a54a |
| 6 | setMasterMute | 0x5208c | setEqAudioEffect | 0x4523c | 0x49f54 | 0x4a570 |
| 7 | getMasterMute | 0x52334 | setEqMasterGain | 0x454d8 | 0x49f6a | 0x4a596 |
| 8 | getInputBufferSize | 0x52574 | setMasterVolume | 0x45774 | 0x49f80 | 0x4a5bc |
| 9 | openOutputStream | 0x52884 | getMasterVolume | 0x45a28 | 0x49f96 | 0x4a5de |
| 10 | openInputStream | 0x52b98 | setMicMute | 0x45c28 | 0x49fac | 0x4a5fe |
| 11 | supportsAudioPatches | 0x52d98 | getMicMute | 0x45ed8 | 0x49fc2 | 0x4a61c |
| 12 | createAudioPatch | 0x530f4 | setMasterMute | 0x460d8 | 0x49fd8 | 0x4a63a |
| 13 | updateAudioPatch | 0x533f0 | getMasterMute | 0x46388 | 0x49fee | 0x4a658 |
| 14 | releaseAudioPatch | 0x53608 | setOutputState | 0x465a4 | 0x4a004 | 0x4a676 |
| 15 | getAudioPort | 0x538f4 | getOutputState | 0x46878 | 0x4a01a | 0x4a694 |
| 16 | setAudioPortConfig | 0x53b1c | getInputBufferSize | 0x46abc | 0x4a030 | 0x4a6b2 |
| 17 | getHwAvSync | 0x53dc4 | openOutputStream | 0x46dcc | 0x4a046 | 0x4a6d0 |
| 18 | setScreenState | 0x53fd4 | openInputStream | 0x470e0 | 0x4a05c | 0x4a6ee |
| 19 | getParameters | 0x543bc | supportsAudioPatches | 0x472d0 | 0x4a072 | 0x4a70c |
| 20 | setParameters | 0x546ec | createAudioPatch | 0x47634 | 0x4a088 | 0x4a72a |
| 21 | getMicrophones | 0x549a0 | updateAudioPatch | 0x47930 | 0x4a09e | 0x4a748 |
| 22 | setConnectedState | 0x54bfc | releaseAudioPatch | 0x47b38 | 0x4a0b4 | 0x4a766 |
| 23 | close | 0x54e84 | getAudioPort | 0x47e2c | 0x4a0ca | 0x4a784 |
| 24 | addDeviceEffect | 0x5513c | setAudioPortConfig | 0x48044 | 0x4a0e0 | 0x4a7a2 |
| 25 | removeDeviceEffect | 0x553f8 | getHwAvSync | 0x482f4 | 0x4a0f6 | 0x4a7c0 |
| 26 | setVoiceVolume | 0x69b18 | setScreenState | 0x484f4 | 0x4a10c | 0x4a7de |
| 27 | setMode | 0x69db8 | getParameters | 0x488e4 | 0x4a122 | 0x4a7fc |
| 28 | setBtScoHeadsetDebugName | 0x6a084 | setParameters | 0x48c04 | 0x4a138 | 0x4a81a |
| 29 | getBtScoNrecEnabled | 0x6a32c | getMicrophones | 0x48ec0 | 0x4a14e | 0x4a838 |
| 30 | setBtScoNrecEnabled | 0x6a53c | setConnectedState | 0x4910c | 0x4a164 | 0x4a856 |
| 31 | getBtScoWidebandEnabled | 0x6a7e4 | close | 0x4938c | 0x4a17a | 0x4a874 |
| 32 | setBtScoWidebandEnabled | 0x6a9f4 | addDeviceEffect | 0x4963c | 0x4a194 | 0x4a892 |
| 33 | getBtHfpEnabled | 0x6ac9c | removeDeviceEffect | 0x498f0 | 0x4a1aa | 0x4a8b0 |
| 34 | setBtHfpEnabled | 0x6aeac | setVoiceVolume | 0x60510 | 0x4a1c0 | 0x4a8ce |
| 35 | setBtHfpSampleRate | 0x6b148 | setMode | 0x607a8 | 0x4a1d6 | 0x4a8ec |
| 36 | setBtHfpVolume | 0x6b3f8 | setBtScoHeadsetDebugName | 0x60a6c | 0x4a1ec | 0x4a90a |
| 37 | getTtyMode | 0x6b6a4 | getBtScoNrecEnabled | 0x60d1c | 0x4a202 | 0x4a928 |
| 38 | setTtyMode | 0x6b8b4 | setBtScoNrecEnabled | 0x60f1c | 0x4a218 | 0x4a946 |
| 39 | getHacEnabled | 0x6bb5c | getBtScoWidebandEnabled | 0x611cc | 0x4a22e | 0x4a964 |
| 40 | setHacEnabled | 0x6bd6c | setBtScoWidebandEnabled | 0x613cc | 0x4a244 | 0x4a982 |
| 41 | updateRotation | 0x6c008 | getBtHfpEnabled | 0x6167c | 0x4a25a | 0x4a9a0 |
| 42 | — | — | setBtHfpEnabled | 0x6187c | 0x4a270 | 0x4a9be |
| 43 | — | — | setBtHfpSampleRate | 0x61b10 | 0x4a286 | 0x4a9dc |
| 44 | — | — | setBtHfpVolume | 0x61da8 | 0x4a29c | 0x4a9fa |
| 45 | — | — | getTtyMode | 0x6205c | 0x4a2b2 | 0x4aa18 |
| 46 | — | — | setTtyMode | 0x6225c | 0x4a2c8 | 0x4aa36 |
| 47 | — | — | getHacEnabled | 0x6250c | 0x4a2de | 0x4aa54 |
| 48 | — | — | setHacEnabled | 0x6270c | 0x4a2f4 | 0x4aa72 |
| 49 | — | — | updateRotation | 0x629a0 | 0x4a30a | 0x4aa90 |

</details>

## Data appendix

<details>
<summary>Initial direct providers · 213 rows</summary>

`r9-audio-dependencies.csv`

```csv
R9 component,Bits,Candidate direct provider on R9,Strong import names exported by provider,Android 14 VNDK 31 matched names,Missing names in corresponding snapshot,Android 14 comparison scope
vendor/bin/hw/android.hardware.audio.service,32,apex/com.android.vndk.v31/lib/libcutils.so,1,1,,AOSP Android 14 ARM VNDK 31
vendor/bin/hw/android.hardware.audio.service,32,apex/com.android.vndk.v31/lib/libbinder.so,3,3,,AOSP Android 14 ARM VNDK 31
vendor/bin/hw/android.hardware.audio.service,32,vendor/lib/libhwbinder.so,0,,,retain vendor
vendor/bin/hw/android.hardware.audio.service,32,apex/com.android.vndk.v31/lib/libhidlbase.so,4,4,,AOSP Android 14 ARM VNDK 31
vendor/bin/hw/android.hardware.audio.service,32,system/lib/liblog.so,2,,,requires Android 14 image
vendor/bin/hw/android.hardware.audio.service,32,apex/com.android.vndk.v31/lib/libutils.so,1,1,,AOSP Android 14 ARM VNDK 31
vendor/bin/hw/android.hardware.audio.service,32,apex/com.android.vndk.v31/lib/libhardware.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/bin/hw/android.hardware.audio.service,32,apex/com.android.vndk.v31/lib/libc++.so,4,4,,AOSP Android 14 ARM VNDK 31
vendor/bin/hw/android.hardware.audio.service,32,apex/com.android.runtime/lib/bionic/libc.so,5,,,requires Android 14 image
vendor/bin/hw/android.hardware.audio.service,32,apex/com.android.runtime/lib/bionic/libm.so,0,,,requires Android 14 image
vendor/bin/hw/android.hardware.audio.service,32,apex/com.android.runtime/lib/bionic/libdl.so,0,,,requires Android 14 image
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.vndk.v31/lib/libbase.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.primary.sdm660.so,32,system/lib/liblog.so,2,,,requires Android 14 image
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.vndk.v31/lib/libcutils.so,28,28,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.primary.sdm660.so,32,vendor/lib/libtinyalsa.so,40,,,retain vendor
vendor/lib/hw/audio.primary.sdm660.so,32,vendor/lib/libtinycompress.so,22,,,retain vendor
vendor/lib/hw/audio.primary.sdm660.so,32,vendor/lib/libaudioroute.so,4,,,retain vendor
vendor/lib/hw/audio.primary.sdm660.so,32,vendor/lib/libaudioutils.so,4,,,retain vendor
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.vndk.v31/lib/libexpat.so,5,5,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.vndk.v31/lib/libhidlbase.so,3,3,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.vndk.v31/lib/libprocessgroup.so,1,1,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.vndk.v31/lib/libutils.so,11,11,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.primary.sdm660.so,32,vendor/lib/libfiioaqm.so,11,,,retain vendor
vendor/lib/hw/audio.primary.sdm660.so,32,vendor/lib/libalsautils.so,5,,,retain vendor
vendor/lib/hw/audio.primary.sdm660.so,32,vendor/lib/libaudio_log_utils.so,4,,,retain vendor
vendor/lib/hw/audio.primary.sdm660.so,32,vendor/lib/android.hardware.power@1.2.so,1,,,retain vendor
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.vndk.v31/lib/libc++.so,28,28,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.runtime/lib/bionic/libc.so,82,,,requires Android 14 image
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.runtime/lib/bionic/libm.so,8,,,requires Android 14 image
vendor/lib/hw/audio.primary.sdm660.so,32,apex/com.android.runtime/lib/bionic/libdl.so,4,,,requires Android 14 image
vendor/lib/libfiioaqm.so,32,system/lib/liblog.so,1,,,requires Android 14 image
vendor/lib/libfiioaqm.so,32,apex/com.android.vndk.v31/lib/libc++.so,6,6,,AOSP Android 14 ARM VNDK 31
vendor/lib/libfiioaqm.so,32,apex/com.android.runtime/lib/bionic/libc.so,12,,,requires Android 14 image
vendor/lib/libfiioaqm.so,32,apex/com.android.runtime/lib/bionic/libm.so,0,,,requires Android 14 image
vendor/lib/libfiioaqm.so,32,apex/com.android.runtime/lib/bionic/libdl.so,0,,,requires Android 14 image
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libbase.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libcutils.so,8,8,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libfmq.so,6,6,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libhardware.so,1,1,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libhidlbase.so,26,26,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,system/lib/liblog.so,2,,,requires Android 14 image
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libmedia_helper.so,32,32,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libutils.so,31,31,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,vendor/lib/android.hardware.audio.common-util.so,3,,,retain vendor
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,vendor/lib/android.hardware.audio@6.0.so,60,,,retain vendor
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,vendor/lib/android.hardware.audio@6.0-util.so,5,,,retain vendor
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,vendor/lib/android.hardware.audio.common@6.0.so,0,,,retain vendor
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,vendor/lib/android.hardware.audio.common@6.0-util.so,6,,,retain vendor
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libc++.so,20,20,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.runtime/lib/bionic/libc.so,20,,,requires Android 14 image
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.runtime/lib/bionic/libm.so,0,,,requires Android 14 image
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,apex/com.android.runtime/lib/bionic/libdl.so,0,,,requires Android 14 image
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libbase.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libcutils.so,8,8,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,vendor/lib/libeffects.so,7,,,retain vendor
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libfmq.so,6,6,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libhidlbase.so,24,24,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libhidlmemory.so,1,1,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,system/lib/liblog.so,1,,,requires Android 14 image
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libutils.so,30,30,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,vendor/lib/android.hardware.audio.common-util.so,5,,,retain vendor
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.vndk.v31/lib/android.hidl.memory@1.0.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,vendor/lib/android.hardware.audio.common@6.0.so,0,,,retain vendor
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,vendor/lib/android.hardware.audio.common@6.0-util.so,2,,,retain vendor
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,vendor/lib/android.hardware.audio.effect@6.0.so,130,,,retain vendor
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,vendor/lib/android.hardware.audio.effect@6.0-util.so,3,,,retain vendor
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.vndk.v31/lib/libc++.so,15,15,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.runtime/lib/bionic/libc.so,21,,,requires Android 14 image
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.runtime/lib/bionic/libm.so,0,,,requires Android 14 image
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,apex/com.android.runtime/lib/bionic/libdl.so,0,,,requires Android 14 image
vendor/lib/hw/audio.usb.default.so,32,system/lib/liblog.so,2,,,requires Android 14 image
vendor/lib/hw/audio.usb.default.so,32,apex/com.android.vndk.v31/lib/libcutils.so,7,7,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.usb.default.so,32,vendor/lib/libaudioutils.so,1,,,retain vendor
vendor/lib/hw/audio.usb.default.so,32,vendor/lib/libtinyalsa.so,0,,,retain vendor
vendor/lib/hw/audio.usb.default.so,32,vendor/lib/libalsautils.so,27,,,retain vendor
vendor/lib/hw/audio.usb.default.so,32,apex/com.android.vndk.v31/lib/libc++.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.usb.default.so,32,apex/com.android.runtime/lib/bionic/libc.so,18,,,requires Android 14 image
vendor/lib/hw/audio.usb.default.so,32,apex/com.android.runtime/lib/bionic/libm.so,0,,,requires Android 14 image
vendor/lib/hw/audio.usb.default.so,32,apex/com.android.runtime/lib/bionic/libdl.so,0,,,requires Android 14 image
vendor/lib/hw/audio.bluetooth_qti.default.so,32,vendor/lib/libbluetooth_audio_session_qti_2_1.so,8,,,retain vendor
vendor/lib/hw/audio.bluetooth_qti.default.so,32,vendor/lib/libbluetooth_audio_session_qti.so,9,,,retain vendor
vendor/lib/hw/audio.bluetooth_qti.default.so,32,apex/com.android.vndk.v31/lib/libbase.so,4,4,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.bluetooth_qti.default.so,32,apex/com.android.vndk.v31/lib/libcutils.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.bluetooth_qti.default.so,32,apex/com.android.vndk.v31/lib/libfmq.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.bluetooth_qti.default.so,32,apex/com.android.vndk.v31/lib/libhidlbase.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.bluetooth_qti.default.so,32,system/lib/liblog.so,0,,,requires Android 14 image
vendor/lib/hw/audio.bluetooth_qti.default.so,32,apex/com.android.vndk.v31/lib/libutils.so,0,0,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.bluetooth_qti.default.so,32,apex/com.android.vndk.v31/lib/libc++.so,12,12,,AOSP Android 14 ARM VNDK 31
vendor/lib/hw/audio.bluetooth_qti.default.so,32,apex/com.android.runtime/lib/bionic/libc.so,10,,,requires Android 14 image
vendor/lib/hw/audio.bluetooth_qti.default.so,32,apex/com.android.runtime/lib/bionic/libm.so,0,,,requires Android 14 image
vendor/lib/hw/audio.bluetooth_qti.default.so,32,apex/com.android.runtime/lib/bionic/libdl.so,0,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libaaudioservice.so,1,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libaudioflinger.so,1,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libaudiopolicyservice.so,1,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libaudioprocessing.so,0,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libbinder.so,5,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libcutils.so,1,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libhidlbase.so,1,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/liblog.so,1,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libmedia.so,0,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libmedialogservice.so,0,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libmediautils.so,2,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libnbaio.so,0,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libnblog.so,0,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libpowermanager.so,0,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libutils.so,5,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libvibrator.so,0,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libc++.so,1,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libc.so,4,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libm.so,0,,,requires Android 14 image
system/bin/audioserver,64,system/lib64/libdl.so,4,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/audioflinger-aidl-cpp.so,22,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/audioclient-types-aidl-cpp.so,5,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/av-types-aidl-cpp.so,13,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/effect-aidl-cpp.so,10,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libaudioclient_aidl_conversion.so,26,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libaudiofoundation.so,17,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libaudiohal.so,3,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libaudioprocessing.so,15,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libaudiospdif.so,5,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libaudioutils.so,16,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libcutils.so,10,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libutils.so,72,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/liblog.so,3,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libbinder.so,79,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libaudioclient.so,40,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libmedialogservice.so,0,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libmediametrics.so,3,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libnbaio.so,14,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libnblog.so,5,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libpermission.so,1,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libpowermanager.so,2,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libmediautils.so,19,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libmemunreachable.so,1,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libmedia_helper.so,34,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libshmemcompat.so,1,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libvibrator.so,13,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libc++.so,87,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libc.so,73,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libm.so,2,,,requires Android 14 image
system/lib64/libaudioflinger.so,64,system/lib64/libdl.so,1,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/audioclient-types-aidl-cpp.so,25,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/audioflinger-aidl-cpp.so,39,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/audiopolicy-aidl-cpp.so,15,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/audiopolicy-types-aidl-cpp.so,3,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/av-types-aidl-cpp.so,13,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/capture_state_listener-aidl-cpp.so,10,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libaudioclient_aidl_conversion.so,76,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libaudiofoundation.so,3,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libaudioutils.so,2,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libaudiopolicy.so,16,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libaudiomanager.so,1,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libbinder.so,88,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libcutils.so,3,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/liblog.so,2,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libmedia_helper.so,9,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libmediametrics.so,3,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libmediautils.so,0,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libnblog.so,0,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libprocessgroup.so,2,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libshmemcompat.so,1,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libutils.so,56,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libvibrator.so,0,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/framework-permission-aidl-cpp.so,1,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libc++.so,56,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libc.so,46,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libm.so,4,,,requires Android 14 image
system/lib64/libaudioclient.so,64,system/lib64/libdl.so,4,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libaudiofoundation.so,60,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libcutils.so,5,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libutils.so,45,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/liblog.so,2,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libaudiopolicy.so,7,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libmedia_helper.so,26,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libmediametrics.so,0,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libbinder.so,0,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libhidlbase.so,0,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libxml2.so,8,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libaudiopolicyenginedefault.so,0,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/framework-permission-aidl-cpp.so,0,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libaudioclient_aidl_conversion.so,1,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libc++.so,67,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libc.so,22,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libm.so,1,,,requires Android 14 image
system/lib64/libaudiopolicymanagerdefault.so,64,system/lib64/libdl.so,5,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/android.hardware.audio.common-util.so,0,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/android.hidl.allocator@1.0.so,1,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/android.hidl.memory@1.0.so,0,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/av-types-aidl-cpp.so,3,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libaudiofoundation.so,0,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libaudiohal_deathhandler.so,1,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libaudioutils.so,4,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libbase.so,0,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libbinder.so,0,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libcutils.so,4,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libfmq.so,6,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libhardware.so,1,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libhidlbase.so,30,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libhidlmemory.so,1,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/liblog.so,2,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libmedia_helper.so,17,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libmediautils.so,1,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libutils.so,24,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/android.hardware.audio.common@6.0.so,4,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/android.hardware.audio.common@6.0-util.so,7,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/android.hardware.audio.effect@6.0.so,1,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/android.hardware.audio.effect@6.0-util.so,3,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/android.hardware.audio@6.0.so,23,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/android.hardware.audio@6.0-util.so,4,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libc++.so,19,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libc.so,19,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libm.so,0,,,requires Android 14 image
system/lib64/libaudiohal@6.0.so,64,system/lib64/libdl.so,1,,,requires Android 14 image
```

</details>
