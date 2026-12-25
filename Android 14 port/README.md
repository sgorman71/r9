# FiiO R9 · Android 14 port

**Offline development only.** [Start with the ROM roadmap](../docs/android-14-roadmap.md). Android 14's generated audio client worked with a translated binding and a recording service. The stock client still fails against the R9 layout. The [VINTF checks](#18-framework-and-vendor-vintf-compatibility) passed with system_ext present. The [M4 offline images](../docs/android-14-image.md) passed isolated component tests. The [M5 startup tests](../docs/android-14-startup.md) reached system_server and opened a software primary output. The [virtual display guest](../docs/android-14-display.md) powered on its virtual backlight and entered phase 550 before the watchdog stopped system_server during a permissions callback wait. Full boot remains unverified. Stay on the [Android 12 build](../README.md).

## Where to pick up

Use the [reproduced M1 inventory](../docs/android-14-inventory.md) for combined SELinux policy and service checks in M2. Continue with the [M5 display findings](../docs/android-14-display.md). Preserve the existing vendor stack and verify audio binding selection under Android init. The core Binder library replacement left 172 unmatched references in newer components.

- **Baseline** — One unlocked R9 on slot B, Android 12 beta `eng.FiiO.20241105.121144`, Linux `4.19.157-perf`, RGB Lab 0.4. Symfonium playback and both lights worked on this build. See the [hardware log](../docs/hardware-findings.md).
- **Research index** — [The selector map](#91-physical-selector-map) identifies four positions and startup state 4. [Stock rate matching](#92-stock-android-rate-matching) is conditional. [Vendor tests](#93-vendor-rate-selection-and-mixer-labels) and [the PCM clock path](#94-primary-playback-and-pcm-clock-selection) explain why displayed rates alone cannot establish bypass. The [native-rate tests](#103-native-rate-candidates) cover policy, mixer and clock selection. [High-resolution routes](#113-local-playback-paths) separate dynamic discovery from fixed deep-buffer setup. [Negotiation checks](#123-dsp-request-and-boundary-tests) pass the regular host frontend at 705.6 and 768 kHz. [Backend checks](#131-application-rate-fallback) found a 48 kHz application-rate fallback and [a separate serial clock request](#133-primary-mi2s-and-dac-interface). The [service trace](#141-service-selection-and-overrides) and [startup order](#142-mixer-and-clock-order) show how the serial template changes before first open. [Local PCM checks](#143-local-pcm-checks) cover the four-channel transport. The [host shim test](#152-test-a-scoped-transaction-shim) resolved the dispatch mismatch in simulation. The [Binder guest](#16-isolated-android-14-binder-guest) confirmed the translation with a recording service. The [generated client](#17-generated-audio-bindings-in-the-guest) discovered a registered guest factory and used both stream references. The [offline VINTF tests](#18-framework-and-vendor-vintf-compatibility) passed with system_ext present. See [optional services](#183-other-services-and-feature-risks) for dependency risks. DSP investigation is deferred. Keep the [Android 14 device-interface failure](#76-volume-mute-and-stream-parcels) as a stop before hardware trials.
- **Before any device trial** — Recheck the target image, full vendor compatibility and [recovery limits](../docs/recovery.md). Slot A previously held Android 10. Switching back after the Android 12 migration remains untested.
- **Evidence** — [Platform checks](#1-platform-checks) · [Audio comparison](#5-audio-comparison) · [Trial prerequisites](#6-trial-prerequisites) · [Six data tables](#data-appendix)

## 1. Platform checks

| Observed on the R9 | Meaning |
|---|---|
| Snapdragon 660, ARM64 with 32-bit support, first API 29, Android 12 vendor API 31, VNDK 31 | Treble enabled and vendor linker namespace isolated. [Google’s cross-version GSI screen](https://developer.android.com/topic/generic-system-image) passes. [Android 14 GSI configuration](https://android.googlesource.com/platform/build/+/refs/heads/android14-release/target/product/gsi_release.mk) includes VNDK 31. |
| Vendor manifest target level 4, SELinux policy 31.0 | The [Android 14 matrix](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/android14-release/compatibility_matrices/Android.bp) includes level 4 with the Android 10 generation of 4.19 kernel requirements. [Android 15](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/android15-release/compatibility_matrices/) and [16](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/android16-release/compatibility_matrices/) omit level 4. A custom port could revisit these. |
| Linux 4.19.157-perf, 4 KiB pages | Exceeds the 4.19.42 minimum in the applicable [baseline](https://android.googlesource.com/kernel/configs/+/refs/heads/android14-release/q/android-4.19/). Direct comparison of live /proc/config.gz with 215 enabled/value settings, six disabled settings and six applicable conditional checks found no mismatches. This does not validate the entire vendor interface, graphics, SELinux or boot chain. |
| ext4, file-based encryption, 40 GiB available on /data, 26 MiB available on /metadata, dynamic A/B partitions | 12 GiB super partition, about 4.95 GiB maximum per dynamic partition group. Internal data space and system partition capacity are different. The stock boot config lacks EROFS support. Require an ext4 system image for this experiment. |
| SELinux permissive, unlocked bootloader, vendor patch February 2022 | A newer Android framework alone cannot bring the old vendor and kernel components up to current security standards. Keep personal accounts and sensitive data off test images. |

## 2. Temporary testing through Dynamic System Updates

The R9 exposes the dynamic_system service. Its installer activity resolves, management and installation permissions are granted, and the on-demand gsid service responds to a status request with normal. The startup definition explains why it can appear absent while idle. A Binder warning occurred during the query. No DSU-specific feature flag appeared in the queried feature list. No install, reboot or automatic return was attempted.

The stock first-stage ramdisk contains q-, r- and s-gsi public keys. The [Android 14 key list](https://android.googlesource.com/platform/build/+/refs/heads/android14-release/target/product/developer_gsi_keys.mk) also uses Q/R/S labels. Filenames alone neither prove nor rule out compatibility. Compare actual keys and image metadata. [Android 12 mount code](https://android.googlesource.com/platform/system/core/+/refs/heads/android12-release/init/first_stage_mount.cpp) and [DSU partition handling](https://android.googlesource.com/platform/system/core/+/refs/heads/android12-release/fs_mgr/fs_mgr_fstab.cpp) are reference implementations. FiiO’s implementation remains unproven. [DSU overview](https://source.android.com/docs/core/ota/dynamic-system-updates).

**Candidate for a development test only:** [Google’s Android 14 QPR1 ARM64 AOSP image without GMS](https://developer.android.com/topic/generic-system-image/releases). This older image is a compatibility probe, not a security upgrade or a distributable product.

- File — `aosp_arm64-exp-UQ1A.231205.015-11084887-e291b838.zip`
- Published SHA-256 — `e291b838f9e2786eb44c952ca25469745c8085cf91611397d7f620136b48c086`
- Downloaded from Google and verified against the published digest. Offline extraction yielded a 2,059,816,960-byte system image with extents, ARM32 and ARM64 support, VNDK 31 and the audio 6.0 adapter. Keep the archive and extracted files out of Git.
- **Checked for this Google fixture** — Archive hash, image size and format, both architectures, VNDK 31, audio 6.0 adapter and SELinux mapping are recorded in [section 7.1](#71-input-and-baseline-checks). The [guest matrix tests](#181-guest-matrix-tests) cover the pinned XML combinations.
- **Still open** — Recheck the final build, including partition fit, signing and rollback metadata, active product and system_ext contents, boot trust, policy, runtime compatibility and recovery. Treat missing support or an inconclusive result as a stop.

## 3. What a generic system image would change

| Layer | Direct evidence | Porting implication |
|---|---|---|
| Kernel | The test R9 runs the reviewed RGB boot image. | Keep it during a system-only trial. Verify app permissions and LED behavior anew. RGB Lab 0.4 explicitly allowlists two build IDs and will reject a generic Android 14 build. Do not weaken the existing production check. |
| Vendor | Both audio.primary.sdm660 binaries reference FiiO output switching, DSD, MQA and libfiioaqm. Audio and effects services advertise HIDL 6.0. [Android 14 audio adapter source](https://android.googlesource.com/platform/frameworks/av/+/refs/heads/android14-release/media/libaudiohal/impl/Android.bp) includes version 6.0. | Retaining vendor may preserve essential drivers. The image includes the adapter. Vendor extensions still need runtime tests. |
| Initialization and USB | Vendor init.fiio.common.rc starts /system/bin/fiio_init and /system/bin/fiio_stop_uac2.sh. Additional FiiO USB scripts live on system. | A stock GSI will lack these FiiO programs at their expected paths. Establish their responsibilities before energizing any audio output. |
| Android framework | FiiO-specific output indicators appeared in AudioFlinger, audio policy manager, audio client, services.jar and framework.jar. | The vendor driver alone cannot reproduce all framework logic. Map output state, standby, sample-rate behavior, volume and gain transitions. Strings show integration points, not full behavior. |
| User controls | ModeSelection runs under the system UID with audio routing privileges. Settings and SystemUI reference FiiO output state. FiiO EQ, Roon, Music and other apps live on system. | Copying APKs alone cannot be assumed to restore platform privileges. Depending on the GSI partition layout, retained extensions may be incompatible. Validate a replacement control path or obtain vendor support. |

## 4. Sources and alternatives

- [FiiO’s public source catalog](https://github.com/FiiOapp?tab=repositories) includes older players. The searches did not locate matching R9 SDM660 sources, a complete vendor build package or FiiO’s Android audio framework changes. This does not establish that none exist.
- [SDM660 community status](https://github.com/lineageos-sdm660) lists LineageOS 21 and 22.2 for devices including Mi A2 and Redmi Note 7. [Shared device tree](https://github.com/xiaomi-sdm660/android_device_xiaomi_sdm660-common) and [kernel](https://github.com/LineageOS/android_kernel_xiaomi_sdm660) are reference material only. No verified Android 16 R9 port was found. Never flash these phone images to an R9.
- Ask FiiO for the exact November 2024 R9 beta kernel tree, defconfig, device tree, build instructions, audio framework patches, dependencies of fiio_init, USB mode scripts, vendor interface documentation and a tested stock recovery package. No request has been sent.

## 5. Audio comparison

The preliminary comparison matched 211 distinct imported names across 13 [Android 14 VNDK 31 libraries](https://android.googlesource.com/platform/prebuilts/vndk/v31/+/refs/heads/android14-release/arm64/arch-arm-armv8-a/shared/). The subsequent tests used the actual downloaded image. The seven initial vendor components accounted for 873 strong imports and the five framework components for 1,521. These counts overlap with the expanded dependency graph.

### Inputs and controls

- FiiO R9, Android 12 beta eng.FiiO.20241105.121144, RGB kernel on B. Read-only collection. The hardware audio service is 32-bit ARM and audioserver is 64-bit ARM.
- [Google ARM64 AOSP GSI](https://developer.android.com/topic/generic-system-image/releases#14-qpr1), UQ1A.231205.015, SHA-256 verified against e291b838f9e2786eb44c952ca25469745c8085cf91611397d7f620136b48c086. The extracted image includes 32-bit support, VNDK 31 and libaudiohal@6.0.so.
- For each binary, compare required dynamic imports to the union of direct dependency exports. Check explicit version tags where present. Exclude weak imports. Count a repeated dependency once per consumer, so counts are references rather than unique functions. Both baseline framework graphs passed, with zero missing direct library paths and zero unmatched required imports in the tested sets of 138 Android 12 and 147 Android 14 files.
- The prior 99 unmatched references correspond to 84 distinct symbol names across nine providers when comparing five Android 12 files individually to their Android 14 dependencies. Counts below include the reverse impact on Android 14 consumers as well.

### Vendor results

Starting from the hardware service, primary driver, AQM, audio and effects 6.0 implementations, USB and Qualcomm Bluetooth audio modules, the scanner recursively followed vendor dependencies. It checked 31 vendor binaries, 294 dependency edges and 2,764 required imports. The retained vendor binaries matched on both the stock baseline and the Android 14 provider set. The scan stops at the system/runtime/VNDK boundary on this side.

### Framework combinations

| Android 12 files retained | Unmatched in retained files | Unmatched in Android 14 consumers | Missing library names |
|---|---:|---:|---:|
| None | 0 | 0 | 0 |
| Five original components | 96 | 21 | 0 |
| Five plus eight providers | 1 | 100 | 1 |
| Also include audio_common-aidl-cpp.so | 1 | 100 | 0 |
| Also replace libbinder.so | 0 | 172 | 0 |

The five components are audioserver, libaudioflinger, libaudioclient, libaudiopolicymanagerdefault and libaudiohal@6.0. At 13 files all five original consumers resolve, but libmediautils requires IPackageManagerNative::asInterface with the LIBBINDER version. The Android 14 policy service alone then has 53 unresolved imports. The separate missing library is audio_common-aidl-cpp.so. Replacing shared system infrastructure creates more compatibility problems for newer clients.

### What to investigate next

Android 12 AudioFlinger imports AudioSystem::setCodecParam and the R9 audio client exposes both setCodecParam and getCodecParam through its adapters. The Android 14 versions lack these names. The R9’s fiio.output.device.change and fiioOutputMode markers are also absent from their corresponding Android 14 components. Trace what calls these methods, which modes rely on them and how they affect hardware state before designing a compatibility layer. They are investigation leads, not proof of a particular playback failure.

A static match does not validate linker namespace access, dynamic loading, C++ object layout, Binder transactions, configuration files, SELinux, or DSP behavior. These are independent scenarios using candidate paths, not live boot tests. Do not infer safe volume, routing, bit-perfect output, DSD, MQA, USB DAC, Bluetooth or HDMI functionality. No image was flashed. A nonpersistent boot and reliable return path remain unverified.

## 6. Trial prerequisites


1. Keep stock Android 12 and RGB images and the FiiO ZIP offline with their [recorded hashes](../docs/installation-guide.md). Back up current personal data off-device. Confirm the running build, slot, idle updater and available storage again.
2. Establish a documented path to exit a failed temporary boot even when ADB is unavailable. Confirm recovery access independently of Android. A normal stock/guest switch has not been demonstrated. A was previously Android 10 and is an untested fallback after migration. Do not repurpose A or use a factory reset as a kernel restore.
3. Only after image checks and explicit device approval, consider a single nonpersistent DSU boot. Avoid writing either boot slot or modifying verification settings. Start with all headphones, speakers and external amplifiers disconnected. Verify display, input, USB debugging, network, service stability and a complete return to B before any audio experiment.
4. On a separately approved trial, verify mute, volume direction, gain, output selection and startup level with measurement equipment or a suitable test load before listening. Compare sample-rate switching, channel balance, routing, USB DAC, HDMI/ARC, optical/coaxial, Bluetooth and EQ against Android 12. Check bit-perfect behavior separately. Test RGB only after device and build checks are deliberately updated for the experimental image.
5. Stop if the R9 cannot reliably return to B, has unexpected gain or output changes, or needs unsupported proprietary components for essential use. Offline AOSP builds can proceed independently. Require a separate licensing review before discussing distribution.

## 7. Offline follow-up tests

### 7.1 Input and baseline checks

Tested from repository revision `ece76c6`. Fresh downloads matched both pinned SHA-256 values. The [FiiO beta ZIP](https://fiio-test.fiio.net/R9-A12beta-20241105.zip) matched `c99afd1758cb18f042b32329d5d80162d7d1646317f37b29d9a18594b234f10a` from [the installer](../scripts/install.sh). Reconstructed system, vendor, product and system_ext each matched its OTA payload partition digest. The section 2 Google ZIP matched `e291b838f9e2786eb44c952ca25469745c8085cf91611397d7f620136b48c086`. Its ext4 system image identified itself as UQ1A.231205.015 and contained the 31.0 SELinux mapping, VNDK 31 and both bitnesses of libaudiohal@6.0.

Recounted all 2,394 direct imports against the 12 component summaries and all 728 unmatched references against the 11 scenarios. Counts agreed by component and consumer build. The expanded vendor table totals 31 binaries, 294 edges and 2,764 imports with zero recorded misses. This checks the consistency of the six tables. It does not rerun the prior linker simulation or establish Binder compatibility.

### 7.2 Audio HIDL 6.0 transaction comparison failed

**Stop before a generic Android 14 audio trial.** The 64-bit GSI client and 32-bit FiiO service assign different meanings to the same Binder transaction numbers. Even standard volume, mute and stream operations are affected. A wrong request may be rejected during decoding or interpreted as a different operation. No request was sent to hardware.

| Interface | Stock client vs vendor | GSI client vs vendor |
|---|---:|---:|
| IDevice | 33 of 33 agree | 1 of 25 agrees |
| IPrimaryDevice, including inherited methods | 49 of 49 agree | 1 of 41 agrees |

Only `initCheck` agrees at ID 1. The second row includes the first. Eight FiiO methods are interleaved with standard methods. An adapter would need to handle the full interface, including argument types and replies. Forwarding unknown requests or adjusting all IDs by a single offset would be unsafe.

**Method.** Compared `android.hardware.audio@6.0.so` from each system/lib64 with vendor/lib from the verified OTA. Read the transaction argument in each ARM64 BpHwDevice and BpHwPrimaryDevice proxy. Independently followed the Thumb onTransact branch tables in the 32-bit vendor library through the call relocations to named handlers. The table gives ELF virtual addresses in hex. Primary rows 1–33 also matched the separate device dispatch. No runtime namespace selection, parcel decoding, stream interfaces, effects or factory calls were tested.

| Library | SHA-256 |
|---|---|
| Stock system/lib64 | `7bf467f258ce16a7f71fc17c73bf9ecc71685a65bf1fd5d9752b3b7f4500c1b4` |
| GSI system/lib64 | `37979c197873ca7bc95dd0378051660a0b5a084e1671d9377b8a2a0aa26f3afc` |
| Stock vendor/lib | `f47cb04a799d6bd4d39e3535b59ed15b49417b1fe0477065dafdb1a7048bffa8` |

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

### 7.3 Startup and USB mixer simulation

The stock vendor file `/vendor/etc/init/hw/init.fiio.common.rc` starts `fiio_init` on `fiio.init.service=1`. That script checks a factory marker and can clear or uninstall test packages. It contains no direct mixer setup. It was inspected only. The same vendor RC grants access to DAC and output controls at boot and starts `fiio_stop_uac2.sh` on `fiio.stop.uac.user=0`. The separate `init.fiio.usb.rc` handles USB gadget setup for uac2 and uac2,adb. The GSI inventory lacks the four stock UAC2 scripts and the regular file /system/bin/tinymix.

**Host simulation.** Reviewed the four stock USB scripts and substituted a shell function that records tinymix arguments. Ran with /bin/sh, no executable search path and no device. All 79 expected command sequences matched. These are script behavior checks only.

- 11 parameter-only checks mapped 32000, 44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000, 705600 and 768000 Hz to indices 2 through 12, format 0 and channel control 3.
- 66 full checks covered the same rates with format selectors 0 through 5 and mock card 2. Selector 4 halved 176400, 352800 and 705600 before lookup. Undocumented selector 5 retained the input rate and selected mixer format 4. The final request enabled PRI_MI2S_RX Audio Mixer MultiMedia1.
- Standalone start and stop requested 1 and 0 respectively on that mixer control.

**Negative cases.** Missing arguments produced no full-script writes. With the correct argument count, 12345 Hz selected index 0 and format 99 at 44100 Hz selected format 0. Both full-script cases still requested mixer enable. The parameter-only script also requested index 0 for 12345 Hz. A replacement must reject invalid requests before any write. These observations do not establish physical sample-rate bypass or safe output.

### 7.4 Framework control paths

Decoded direct DEX invocations of android.media.AudioSystem in APKs and JARs on the stock system, system_ext and product partitions. Found 57 setter and 9 getter sites for CodecParam, including four framework forwarding calls. The GSI system scan found zero direct calls to these AudioSystem methods. Reflection, native callers, dynamically loaded code and runtime reachability are outside this count.

| Stock component | Set | Get | Examples |
|---|---:|---:|---|
| Settings | 34 | 2 | Startup audio settings, gain, filter, line volume, DAC trim |
| SystemUI | 11 | 6 | Output gains, balanced and line outputs, headset state |
| Bluetooth | 4 | 0 | A2DP sink stream handler |
| ModeSelection and Scrcpy | 3 | 0 | Audio abort delay and injected setting events |
| services.jar | 2 | 0 | USB device added and removed |
| framework.jar | 3 | 1 | AudioManager and AudioSystem forwarding |

- **Volume.** In stock services.jar classes.dex, AudioService$VolumeStreamState.setStreamVolumeIndex calls setMasterVolumeDac(index) at 0x3b684c for stream 3 when the device has bit 2 or 4 set, or equals 0 or 8. It then calls setStreamVolumeIndexAS at 0x3b6856. The GSI scan found no matching DAC call. Physical knob events and the index-to-level curve remain unverified.
- **Mute.** Both frameworks call AudioSystem.setMasterMute in setMasterMuteInternalNoCallerCheck. Section 7.2 shows why this shared Java API cannot establish correct hardware mute.
- **Gain and outputs.** GainPreferenceController.changeGainValue and GainSettingTile.changeGainValue pass selector 2. BalSettingTile and LineSettingTile use selector 5 in setOutputType. DacMasterTrimUpdateService.onCreate reads selectors 16 and 17. These values describe observed arguments only.
- **Native path.** The stock ARM64 libaudioflinger.so calls AudioSystem::setCodecParam(20, 1, 0, 0) at 0xbe16c via the PLT. The hardware meaning of selector 20 remains open. Both codec methods and setMasterVolumeDac appear in the stock 32-bit vendor audio 6.0 implementation.

<details>
<summary>Stock direct codec calls · 66 DEX byte offsets</summary>

| File | DEX | Offset | Caller | Method |
|---|---|---|---|---|
| Bluetooth.apk | classes.dex | 0x14d766 | `A2dpSinkStreamHandler.handleMessage` | setCodecParam |
| Bluetooth.apk | classes.dex | 0x14d772 | `A2dpSinkStreamHandler.handleMessage` | setCodecParam |
| Bluetooth.apk | classes.dex | 0x14d7c8 | `A2dpSinkStreamHandler.handleMessage` | setCodecParam |
| Bluetooth.apk | classes.dex | 0x14d7d0 | `A2dpSinkStreamHandler.handleMessage` | setCodecParam |
| ModeSelection.apk | classes.dex | 0x1c0844 | `Utils.setAudioAbortDelay` | setCodecParam |
| Scrcpy.apk | classes2.dex | 0x132bb4 | `AudioSettingManager.setAudioAbortDelay` | setCodecParam |
| Scrcpy.apk | classes2.dex | 0x1329b4 | `AudioSettingManager.injectSettingEvent` | setCodecParam |
| framework.jar | classes2.dex | 0x2c0cd8 | `AudioManager.setCodecParam` | setCodecParam |
| framework.jar | classes2.dex | 0x2cae3e | `AudioSystem.getCodecParam` | getCodecParam |
| framework.jar | classes2.dex | 0x2caf9e | `AudioSystem.setCodecParam` | setCodecParam |
| framework.jar | classes2.dex | 0x2cafba | `AudioSystem.setCodecParam` | setCodecParam |
| services.jar | classes2.dex | 0x2997aa | `UsbHostManager.usbDeviceAdded` | setCodecParam |
| services.jar | classes2.dex | 0x299f4e | `UsbHostManager.usbDeviceRemoved` | setCodecParam |
| Settings.apk | classes.dex | 0x3bc528 | `CommonUtils.setAudioAbortDelay` | setCodecParam |
| Settings.apk | classes.dex | 0x3bc542 | `CommonUtils.setLopoSwitchStatus` | setCodecParam |
| Settings.apk | classes.dex | 0x3bc876 | `CommonUtils.setThdC2` | setCodecParam |
| Settings.apk | classes.dex | 0x3bde92 | `RemoteUpdateSettingService.handleDacBalance` | setCodecParam |
| Settings.apk | classes.dex | 0x3bdeda | `RemoteUpdateSettingService.handleFilter` | setCodecParam |
| Settings.apk | classes.dex | 0x3bdf22 | `RemoteUpdateSettingService.handleGainValue` | setCodecParam |
| Settings.apk | classes.dex | 0x3bdfd0 | `RemoteUpdateSettingService.handleLineOutVolume` | setCodecParam |
| Settings.apk | classes.dex | 0x3be5f0 | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3be60e | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3be646 | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3be698 | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3be77c | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf36a | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf380 | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf396 | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf3e6 | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf3fe | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf676 | `SystemTestService.setHdmiI2sOutput` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf806 | `SystemTestService.setOutputType` | setCodecParam |
| Settings.apk | classes.dex | 0x3c31a8 | `DacMasterTrimUpdateService$1.onReceive` | setCodecParam |
| Settings.apk | classes.dex | 0x3c31e6 | `DacMasterTrimUpdateService$1.onReceive` | setCodecParam |
| Settings.apk | classes.dex | 0x3c32dc | `DacMasterTrimUpdateService.onCreate` | getCodecParam |
| Settings.apk | classes.dex | 0x3c32ec | `DacMasterTrimUpdateService.onCreate` | getCodecParam |
| Settings.apk | classes.dex | 0x3c37f0 | `DigitalFilterActivity.setFilterValue` | setCodecParam |
| Settings.apk | classes.dex | 0x3c704e | `MultiFuncButtonHandler.setSystemEq` | setCodecParam |
| Settings.apk | classes.dex | 0x3c7260 | `MultiFuncButtonHandler.updateDigitalFilter` | setCodecParam |
| Settings.apk | classes.dex | 0x3c3dea | `GainPreferenceController.changeGainValue` | setCodecParam |
| Settings.apk | classes.dex | 0x3c46e2 | `HifiBoostModePreferenceController.updateHiFiBoostMideStatus` | setCodecParam |
| Settings.apk | classes.dex | 0x3c4d50 | `LineOutVolumePreferenceController.onPreferenceChange` | setCodecParam |
| Settings.apk | classes.dex | 0x3c3b16 | `EqControlService$1.openEq` | setCodecParam |
| Settings.apk | classes.dex | 0x3c3b54 | `EqControlService$1.setEqAudioEffect` | setCodecParam |
| Settings.apk | classes.dex | 0x3c4bde | `LRBalancePreference.onDialogClosed` | setCodecParam |
| Settings.apk | classes.dex | 0x3c4c04 | `LRBalancePreference.onProgressChanged` | setCodecParam |
| Settings.apk | classes.dex | 0x3c2e18 | `DacBalanceDialogFragment.onClick` | setCodecParam |
| Settings.apk | classes.dex | 0x3c2e5c | `DacBalanceDialogFragment.onDestroy` | setCodecParam |
| Settings.apk | classes.dex | 0x3c2e80 | `DacBalanceDialogFragment.onProgressChanged` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3dd53c | `CommonUtils.setAudioAbortDelay` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3de088 | `FastChargeControler$3.run` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3de66a | `FastChargeControler.doSuperOverEarGain` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3de77c | `FastChargeControler.setFirstRunFastChargerMode` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3de836 | `FastChargeControler.showFastChargerDialog` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e3506 | `HeadsetPlugControler.start` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e4858 | `OutputModeVolumeControler.setCurrentOutputModeGain` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3e520e | `SuperOverEarGainService$3$1.run` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3e53e2 | `SuperOverEarGainService$7.run` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e5970 | `SuperOverEarGainService$8.onUEvent` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e5ed4 | `SuperOverEarGainService.showSuperOverEarDialog` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e60ec | `SuperOverEarGainService.start` | setCodecParam |
| SystemUI.apk | classes.dex | 0x465d48 | `BalSettingTile$2.onClick` | setCodecParam |
| SystemUI.apk | classes.dex | 0x46eca4 | `LineSettingTile$2.onClick` | setCodecParam |
| SystemUI.apk | classes.dex | 0x466228 | `BalSettingTile.setOutputType` | setCodecParam |
| SystemUI.apk | classes.dex | 0x46caa8 | `GainSettingTile.changeGainValue` | setCodecParam |
| SystemUI.apk | classes.dex | 0x46f1cc | `LineSettingTile.setOutputType` | setCodecParam |

</details>

### 7.5 Factory and stream controls

Repeated the section 7.2 comparison for four more interfaces. The GSI and stock clients both matched the 32-bit vendor dispatch for these method IDs. The stream rows overlap. For example, setSampleRate is ID 6 on IStream, while setVolume is ID 28 on IStreamOut. The device interface must still open a stream before these controls can be used.

| Interface | IDs checked | Matching methods | Vendor dispatch location |
|---|---|---:|---|
| IDevicesFactory | 1–2 | 2 | Cases 0x42262 and 0x42272 |
| IStream | 1–26 | 26 | Table 0x5666e |
| IStreamIn | 1–35 | 35 | Table 0x5ea22 |
| IStreamOut | 1–49 | 49 | Table 0x6a46e |

**Signature control.** Compared demangled BpHw proxy `_hidl_` method signatures across all six interfaces separately for ARM32 and ARM64 using nm -DC. Within each architecture all 109 stock proxy signatures (2 + 33 + 16 + 26 + 9 + 23) matched vendor. All 101 GSI signatures (2 + 25 + 16 + 26 + 9 + 23) were present in vendor. The eight additional FiiO signatures are IDevice methods 2–7 and 14–15. This explains how shared signatures can coexist with incorrect dispatch numbers. The comparison does not verify parcel contents, callback implementations, shared memory layouts or playback.

**Follow-up.** Sections 7.6–7.8 cover request and reply serialization, effects and callbacks. Recheck the library hashes before reusing addresses. Retain the section 6 stop conditions. No device session, DSU install, slot change or listening test occurred.

### 7.6 Volume, mute and stream parcels

**Failed at the device boundary.** Rechecked the three hashes in section 7.2. Traced the Android 14 ARM64 proxy writes and reply reads against the R9 ARM32 handlers selected by the same numeric ID. Followed generated callback functions for replies. The table omits the common interface token, transport status and 32-bit result. “None” means no additional field. These are static observations of the normal paths. A mismatched request might fail before producing a reply.

| ID | GSI method | GSI request → expected extra reply | Vendor handler | Vendor reads → extra reply |
|---:|---|---|---|---|
| 2 | setMasterVolume | float → none | setMasterVolumeDac | uint32 → none |
| 3 | getMasterVolume | none → float | setCodecParam | four uint32 → none |
| 6 | setMasterMute | bool → none | setEqAudioEffect | two uint32 → none |
| 7 | getMasterMute | none → bool | setEqMasterGain | float → none |
| 9 | openOutputStream | output request → stream and config | getMasterVolume | none → float |
| 10 | openInputStream | input request → stream and config | setMicMute | bool → none |

A four-byte float and a four-byte DAC index have different meanings. The setter result shape alone cannot demonstrate a correct volume change. The stream request at ID 9 cannot obtain a stream handle from the volume getter.

**Control by method name.** Vendor IDs 8, 9, 12 and 13 have the expected float and bool master volume and mute shapes. Vendor IDs 17 and 18 match the GSI stream methods on the following outer fields in order. Both requests carry an int32 handle, 48-byte DeviceAddress, 88-byte AudioConfig, int32 flags and 16-byte metadata header (source for output, sink for input). Both successful replies carry a result, stream Binder reference and 88-byte AudioConfig. Embedded metadata contents, error paths and runtime behavior remain unverified.

**Audit locations.** In the section 7.2 binaries, inspect the Parcel calls in BpHwDevice and BnHwDevice and follow the callback function objects. GSI getter reply readers start at 0x5f7ec and 0x5f93c, vendor writers at 0x3ecdc and 0x3eed4. GSI output and input reply readers start at 0x5fbe4 and 0x5ff84, vendor writers at 0x3f1c8 and 0x3f320. The respective 88-byte reply buffer calls are at 0x5fd4c, 0x600ec, 0x3f27e and 0x3f3d6.

### 7.7 Effects dispatch

**Matched for the tested method IDs.** Compared the stock and GSI ARM64 BpHw proxy transaction arguments with the 32-bit vendor BnHw handlers in android.hardware.audio.effect@6.0.so. Followed the factory branches and the twelve Thumb dispatch tables to the named handlers. All 416 entries agreed across 13 interfaces. This includes the same 28 IEffect methods in each of 11 derived interfaces. There were 108 distinct proxy signatures, which also agreed across stock, GSI and vendor in separate ARM32 and ARM64 comparisons. Buffer callbacks are counted separately.

| Interface | Matching IDs | Vendor onTransact VA |
|---|---:|---|
| IEffectsFactory | 1–3 | 0x81f84 |
| IEffect | 1–28 | 0x776fc |
| IAcousticEchoCancelerEffect | 1–30 | 0x543d0 |
| IAutomaticGainControlEffect | 1–36 | 0x5d0f8 |
| IBassBoostEffect | 1–31 | 0x64cb0 |
| IDownmixEffect | 1–30 | 0x6ba0c |
| IEnvironmentalReverbEffect | 1–52 | 0x8b204 |
| IEqualizerEffect | 1–40 | 0x9661c |
| ILoudnessEnhancerEffect | 1–30 | 0x9e9e8 |
| INoiseSuppressionEffect | 1–34 | 0xa6168 |
| IPresetReverbEffect | 1–30 | 0xad2fc |
| IVirtualizerEffect | 1–34 | 0xb4a88 |
| IVisualizerEffect | 1–38 | 0xbd5f4 |

The standard effects interface is separate from the FiiO EQ methods on IDevice. This check leaves effect creation, shared buffers, configuration and DSP behavior untested.

| Effects library | SHA-256 |
|---|---|
| Stock system/lib64 | `942d340a37bf0b6c9d7031beb3772bced039b37f9aa319efb3c0604ee1c213aa` |
| GSI system/lib64 | `e88ea0c676dfb7ae62ad8d9418f870dfc38cff01f2f7fdff597ccd0de61d0b44` |
| Stock vendor/lib | `1ca8d83b34ccf5d76815a0ef1b664c3bc8d2588e9ba80512c112d232d8d2d666` |

### 7.8 Reverse callbacks and milestone decision

All six tested callback IDs matched. For this direction the 32-bit R9 vendor proxy sends to the 64-bit GSI handler. Followed the vendor transaction argument and flags, then the GSI onTransact cases to their named handlers. The corresponding stock and GSI ARM64 proxies also agreed on the IDs. Addresses identify the vendor ID load and GSI handler entry in the libraries pinned in sections 7.2 and 7.7.

| Interface | ID | Method | Vendor VA | GSI VA | Payload check |
|---|---:|---|---|---|---|
| IStreamOutCallback | 1 | onWriteReady | 0x7148c | 0xa64ec | One-way, no arguments |
| IStreamOutCallback | 2 | onDrainReady | 0x715fc | 0xa6618 | One-way, no arguments |
| IStreamOutCallback | 3 | onError | 0x7176c | 0xa6744 | One-way, no arguments |
| IStreamOutEventCallback | 1 | onCodecFormatChanged | 0x74db4 | 0xaaee8 | One-way, 16-byte header and embedded buffer |
| IEffectBufferProviderCallback | 1 | getBuffer | 0x7d46c | 0xbdc2c | Synchronous, 56-byte buffer structure in reply |
| IEffectBufferProviderCallback | 2 | putBuffer | 0x7d626 | 0xbddc8 | Synchronous, 56-byte buffer structure in request |

For getBuffer the GSI writer at 0xc0034 and vendor reader at 0x7fb9c both use 56 bytes and call embedded data helpers. This checks the outer structure only. Buffer ownership, contents, callback timing and actual registration remain untested.

**Decision.** Keep the generic system image off the R9. Matching factory, stream, effects and callback IDs cannot compensate for incompatible device requests. A device trial would need a verified audio interface and the separate recovery and platform checks in section 6. No device was connected or modified.

## 8. Stock volume path

### 8.1 Rotary input

Rechecked the section 7.1 OTA digest and reconstructed boot and dtbo against the OTA partition hashes. The stock boot SHA-256 is `c8a914959bdaca2b58a8a18391e733c94f7deebde5f5fb770d23e8608a213411`. Kernel offsets below use the decompressed image (SHA-256 `100109d9749238d43ffdffbaaa6a5d1c7fe646c8fb24a22d749a295ce6920920`).

Both matching boot device trees specify fiio,re110_sw_decoder with gpio_down_key0 on GPIO 8, gpio_up_key0 on GPIO 9 and key_code_list [114, 115]. No replacement key_code_list appeared in dtbo. Kernel symbols and ARM64 instructions show sw_decoder_probe reading the list at 0x933c60 and registering input at 0x933e9c. The key0 tasklet calls sw_decoder_report_event at 0x9338ec.

| Combined sample at 0x933a34 | Driver event | Android mapping |
|---|---|---|
| 2 | First code, press at 0x933a58 | 114 → VOLUME_DOWN |
| 0 | Second code, press at 0x933ac0 | 115 → VOLUME_UP |
| 1 or 3 | No key0 event on this branch | No change |

The driver sends EV_KEY press, sync, release and sync. Generic.kl and gpio-keys.kl agree on both codes. This establishes a key-based path. Actual device binding, clockwise direction and events per detent need observation. Neither code is a mute command.

### 8.2 Android policy and volume index

Decoded the stock services.jar switch tables and invoke instructions. These are possible paths through the firmware. Screen state, foreground app, media session and selected route determine which runs.

- PhoneWindowManager (classes2.dex) can dispatch directly via IAudioService.handleVolumeKey at 0x1dab04. The display-off helper instead calls adjustSuggestedStreamVolume at 0x1dabc8 or 0x1dabf4. The queueing path also has MediaSessionLegacyHelper calls at 0x1d8f94 and 0x1d8fda. Remote sessions can handle volume separately.
- AudioService (classes.dex) switches at 0x3bf0cc. Android key 24 selects +1 at 0x3bf192 and 25 selects −1 at 0x3bf164. Key 164 takes a separate mute branch. These are directions, not DAC steps. The suggested stream path can consult getActiveStreamType at 0x3bd7f2 and calls adjustStreamVolume at 0x3bd890.
- The local adjustment path includes rescaleStep at 0x3bd094 and adjustIndex at 0x3bd2b0. VolumeStreamState.setIndex calls getValidIndex and stores the device-specific index at 0x3b5a6a. AudioHandler calls setDeviceVolume at 0x3b20d8, which calls applyDeviceVolume_syncVSS at 0x3c242e.
- On the ordinary local branch at 0x3b620a the applied index is integer division of (stored index + 5) by 10. The muted branch at 0x3b6190 uses zero if mIsMuted or mIsMutedInternally is true. Absolute-volume and full-volume routes have separate branches. The stored index and applied value can differ.
- At 0x3b6826–0x3b6856 only stream 3 reaches the DAC setter, with device mask d satisfying (d & 2), (d & 4), d = 0 or d = 8. The method then calls the standard stream setter. This proves neither that every turn changes the DAC nor that an applied zero guarantees analog silence.

### 8.3 Native bridge and mixer

Static trace for the verified Android 12 files. Addresses are ELF virtual addresses. Virtual calls identify a possible implementation path, conditional on the runtime objects.

| Boundary | Evidence |
|---|---|
| Java to audio client | libandroid_runtime.so moves the index to w0 and calls AudioSystem::setMasterVolumeDac at 0x16fdc0. In libaudioclient.so the entry at 0xb9c40 branches to 0x65ad0, obtains AudioFlinger and calls virtual offset 96 at 0x65b28. |
| Framework Binder | AudioFlingerClientAdapter at 0xa2838 checks the sign bit before forwarding. In audioflinger-aidl-cpp.so the setter writes int32 at 0x171c0 and uses transaction 7 at 0x1728c. Server case 7 reads int32 at 0x29310 and selects virtual offset 80. AudioFlingerServerAdapter calls offset 96 at 0xaac34. |
| AudioFlinger | The constructor installs the table at 0x108db0. Offset 96 points to 0x38640. The method checks device availability and settingsAllowed, stores the index at 0x386d8 and loops over audio devices. It passes the index to virtual offset 64 at 0x38810. The loop does not propagate that individual call's return value. |
| Audio HAL 6.0 | In libaudiohal@6.0.so the table entry at 0x2d1f8 points to 0x14f9c. The adapter forwards the integer at 0x14ffc and identifies the operation as setMasterVolumeDac. Stock hardware Binder uses transaction 2 with uint32. Framework transaction 7 and hardware transaction 2 belong to separate interfaces. |
| 32-bit vendor | In android.hardware.audio@6.0-impl.so, PrimaryDevice forwards at 0x18244. Device loads the legacy function pointer at byte offset 168 and calls it at 0x13f5c when present. |
| Primary mixer | In audio.primary.sdm660.so the HMI open function at 0x4a5a0 installs 0x4eedc at offset 168 via the store at 0x4a908. The function looks up DAC Playback Volume at 0x4eef0 and passes the unchanged index to mixer_ctl_set_value for element 0 at 0x4ef08. Lookup or write failure returns −38. |

The stock AudioSystem path sets its return value to zero at 0x65b68 after dispatch. A successful Java call cannot confirm that the mixer changed. The two vendor files above have SHA-256 values `ae93a74175603e31aa1e44452ec5943ac159f25605476e1ffe4cfee3d9156e73` and `cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78` respectively.

### 8.4 DAC control and gain tables

Kernel relocation entries at 0x1cff048–0x1cff0a8 link the DAC Playback Volume name at 0x1a55728 to the first es9038pro_dual_snd_controls entry and its put callback at 0xe046ec. That callback stores the mixer value at state offset 600 and calls es9038pro_dual_update_volume at 0xe04730. The gain control stores its selector at offset 632 and requests table selection at 0xe0487c. Hardware parameter setup also requests selection at 0xe053c4.

The initial MAX_STREAM_VOLUME array in services.jar classes.dex (payload 0x3bbecc) gives music stream 3 a maximum of 120. Audio policy and persist.config.media_vol_steps can override it. The live maximum is unknown. All five stock tables contain 121 strictly decreasing values. In a host model of the ordinary local path, 1,201 stored values per table mapped to all 121 indices without reversing direction. These are **raw codes**, with no measured dB or loudness interpretation.

| Gain selector and table suffix | Index 0 | 30 | 60 | 90 | 120 |
|---|---:|---:|---:|---:|---:|
| 0 · l | 255 | 129 | 88 | 58 | 28 |
| 1 · m | 255 | 117 | 76 | 46 | 16 |
| 2 · h | 255 | 97 | 64 | 34 | 4 |
| 3 · sh | 255 | 100 | 70 | 40 | 10 |
| 4 · uh | 255 | 94 | 64 | 34 | 4 |

The driver applies a separate gain offset (all five offsets are zero in this image), caps at the first table value and can adjust channel balance around 20. Gain selectors 3 and 4 also affect GPIO control. Equal raw codes across gains do not establish equal output levels. Section 8.5 covers the output-mode exception.

<details>
<summary>Repeat the offline table check with Python 3 and the decompressed stock file named kernel</summary>

```python
from hashlib import sha256
from pathlib import Path
from struct import unpack_from

image = Path("kernel").read_bytes()
assert sha256(image).hexdigest() == "100109d9749238d43ffdffbaaa6a5d1c7fe646c8fb24a22d749a295ce6920920"
targets = [0xe03470 + 4 * x for x in image[0x15fdb28:0x15fdb2d]]
assert targets == [0xe03470, 0xe0352c, 0xe03538, 0xe03544, 0xe03550]
assert unpack_from("<5i", image, 0x15fe4b0) == (0,) * 5
for gain, start in enumerate((0x15fdb3c, 0x15fdd20, 0x15fdf04, 0x15fe0e8, 0x15fe2cc)):
    table = unpack_from("<121i", image, start)
    assert table[0] == 255 and table[-1] >= 0
    assert all(a > b for a, b in zip(table, table[1:]))
    curve = [table[(i + 5) // 10] for i in range(1201)]
    assert len(set(curve)) == 121
    assert all(a >= b for a, b in zip(curve, curve[1:]))
    print(gain, table[::30])
```

</details>

### 8.5 Output changes, mute and the two DAC clients

**Output mode 2 bypasses the normal index lookup.** At 0xe03338–0xe03358 the driver starts both channels at raw code 4 in this mode, then continues through balance and write conditions. The ordinary index-zero table value of 255 does not describe this branch. Do not assume that setting the Android index to zero mutes this output. Section 9.1 identifies this as the likely LO position. Physical verification remains outstanding.

- **Kernel transition.** The output-mode worker passes event type 2 and the selected mode to the notifier chain. At 0xd8b700 this precedes an OUTPUT_TYPE uevent at 0xd8b73c. Another path at 0xd8b6e0 skips that uevent. Event type 2 identifies a configuration change and is distinct from the mode value.
- **Codec sequence.** The ES9038PRO notifier at 0xe03ef0 stores the new mode. At 0xe03fc8–0xe03ff0 it requests the table's first value on both channels, calls mute_all, recalculates volume and requests the first value again. Later branches can request a fade at 0xe04110 or apply calculated channel values at 0xe04160. These are conditional calls. Their timing and audible result are unknown.
- **SystemUI.** In stock SystemUI.apk classes.dex, OutputModeVolumeControler observes OUTPUT_TYPE and updates the saved mode and gain via codec selector 2. For local output it retrieves a saved volume. Modes 0, 1 and 3/4 use output_mode_po_pre, output_mod_pre and output_mode_po respectively. At 0x3e4a4a mode 2 skips the setStreamVolume call used by the other modes. The controller also consults local output state at startup. A port needs to account for this separate source of volume changes.
- **Hardware boundary.** The normal update can return without a write depending on GPIO state and a software flag. Otherwise it calls es9038pro_dual_set_volume_db at 0xe03524. That function can swap channels and checks GPIO state again. It routes one value to even registers 16–22 and the other to odd registers 17–23. With both clients present, es9038pro_dual_regmap_write calls i2c_smbus_write_byte_data at 0xe036a4 and, if successful, at 0xe036bc for the second client.

**Milestone result.** The offline trace reaches the two I²C write sites. No knob movement, mixer write, bus transfer, physical mute, gain level or safe return from a route change was observed. Keep the stock firmware in place. The Android 14 device-interface conflict in section 7.6 remains unresolved.

## 9. Output selector and sample-rate investigation

### 9.1 Physical selector map

The four physical positions and the initial software state are distinct. Both stock boot trees assign the same GPIOs. The driver reads raw levels and selects a mode on a low input. The table assumes one stable low input. GPIO numbers are controller offsets in the boot tree.

| Reported mode | Selector input | Best-supported physical interpretation | Evidence |
|---:|---|---|---|
| 0 | mode4, GPIO 76 | PO + PRE OUT, front headphones and variable rear outputs together | Kernel po_pre branch and combined SystemUI volume key |
| 1 | mode2, GPIO 41 | PRE OUT, variable rear line outputs | Kernel rear path and SystemUI output_mod_pre volume and gain |
| 2 | mode1, GPIO 34 | LO, fixed-level rear line outputs | Same rear path, fixed starting code 4 and software volume restore skipped |
| 3 | mode3, GPIO 40 | PO, front headphones | Kernel po branch and SystemUI output_mode_po |
| 4 | No dedicated input | Initial state before switch sampling | Both drivers initialize to 4. Codec mute logic defaults to po_pre while SystemUI groups 4 with PO. Do not assign this a fifth position. |

Front PO covers 6.35 mm, 4.4 mm and four-pin XLR headphone jacks. Rear outputs include RCA and balanced XLR. See the [Headfonics R9 review and I/O description](https://headfonics.com/fiio-r9-review/) and [control photograph](https://headfonics.com/wp-content/uploads/2023/12/FiiO-R9-controls.webp). These establish the connector groups. The numerical mapping is inferred from the stock firmware, not a measurement of each jack. In particular, treat mode 2 as potentially full level.

**Recheck.** Use the section 8.1 kernel. output_mode_probe binds the inputs at 0xd8b298–0xd8b424 and stores 4 at 0xd8b4f4. The worker at 0xd8b528 selects 2, 1, 3 or 0 in input order at 0xd8b59c, 0xd8b5d8, 0xd8b620 and 0xd8b660. All-high retains the previous candidate. Notification also depends on change checks. The ES9038PRO mute dispatch at 0xe0595c–0xe059c8 distinguishes combined, rear, headphone and default paths. Sections 8.4–8.5 distinguish variable PRE from fixed LO. Live selector reporting, individual rear jack enablement and transition timing remain unverified.

### 9.2 Stock Android rate matching

**The stock framework actively tries to match the track.** A rate change can cause track recreation or output parameter requests. These are conditional paths, not evidence that all streams bypass sample-rate conversion.

- In stock ARM64 libaudioclient.so, AudioTrack::start calls config_audio_params at 0x86620. The helper queries the output rate and format at 0x87050 and 0x87084. The format test at 0x870c0 admits numeric formats 1 and 3–6 to the following branch. On the ordinary non-P2D path, mismatched format or sample rate at 0x87244–0x87254 leads to createTrack_l at 0x87290. A match skips that call.
- The P2D path compares the current output with 176400 Hz at 0x870dc–0x870e8. A mismatch can trigger a parameter request and recreation at 0x8722c. The helper reads persist.sys.all.to.dsd, persist.sys.airplay.enable and output properties. Do not treat 176400 as a universal target.
- A second decision reads and clears fiio.output.device.change. With the update or device-change flag set, a mismatch or device change leads to separate sampling-rate and format requests at 0x8751c and 0x87604. The values come from the track's own rate and format fields. Android packed relocations 0xc5598 and 0xc55a0 resolve to AudioParameter::keySamplingRate and keyFormat.
- Stock ARM64 libaudioflinger.so also checks updateParams during track creation. At 0x32958–0x329f0 a disabled update or matching pair skips the writes. On mismatch the two calls at 0x32af4 and 0x32bdc use the same parameter keys (relocations 0x10cec0 and 0x10cec8). The decision includes audio focus and existing-track state.

**Android 14 control.** The corresponding GSI client lacks the config_audio_params symbol, FiiO route-change property and retrack log markers. Its AudioFlinger lacks the matching updateParams and input-config log markers. This establishes a difference in the tested builds. It does not rule out independent direct playback paths on Android 14.

### 9.3 Vendor rate selection and mixer labels

In the section 8.3 ARM32 primary HAL, the sampling_rate parameter is parsed at 0x43950–0x43960. USB has its own helper at 0x43990. The other branch calls audio_hw_convert_rample_rate at 0x43b70 (spelling in the binary). It checks P2D, EQ, resampling and route state. An explicit resample rate can replace the requested rate at 0x99bf4. The conversion helper selects a configuration rate. This does not measure the PCM samples.

**Offline test.** Evaluated the integer branches of convert_audio_sample_rate at 0x9bbfc with 19 input rates and three flag combinations, 57 cases total. All matched the expectations in the test below. Values are Hz. The columns model helper arguments, not complete player modes.

| Input | Both flags off | EQ flag only |
|---|---:|---:|
| 8000, 16000 | 48000 | 48000 |
| 11025, 22050 | 44100 | 44100 |
| 32000 | 96000 | 96000 |
| 44100, 48000, 88200, 96000, 176400, 192000 | unchanged | unchanged |
| 64000, 128000 | 192000 | 192000 |
| 352800, 384000 | unchanged | 176400, 192000 respectively |
| 705600, 768000 | 176400, 192000 respectively | 176400, 192000 respectively |
| 1411200, 1536000 | 48000 | 48000 |

The P2D flag alone returned 176400 in all 19 cases. The last row is a helper test, not a claim of playable formats.

**Mixer cross-check.** update_hw_pcm_config_params selects a rate index at 0x96b20–0x96c44 and passes it to mixer_ctl_set_value at 0x96cc8 for PRIM_MI2S_RX SampleRate. The 12 direct choices from 44100 to 1536000 match indices 3–14 in audio_machine_sdm660.ko. This is a separate check from the conversion helper. Other paths include offload and dedicated MQA, DSD and USB handling.

**Label discrepancy.** The module's primary RX control relocation at .rodata+0x1cb0 selects the enum at +0x578. It lists seven labels. Indices 5 and 6 are labeled KHZ_96 and KHZ_192, but mi2s_rx_sample_rate_put calls mi2s_get_sample_rate at .text+0x480, whose 15-entry table maps them to 88200 and 96000. Indices 7–14 have no corresponding label in that enum. Do not rely on mixer display text as a rate measurement. Runtime acceptance of those indices remains unknown.

<details>
<summary>Reproduce the rate checks in Python 3 without loading vendor code</summary>

Use the extracted vendor tree and a copy of vendor/lib/modules/audio_machine_sdm660.ko named machine.ko. Run with assertions enabled. This small interpreter reads only the two pinned ARM instruction ranges and the module table. It does not run a device service. It models positive test rates, not arbitrary ARM programs.

```python
import struct,hashlib,pathlib
def read(path,digest):
    raw=pathlib.Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==digest
    return raw
hal=read('vendor/lib/hw/audio.primary.sdm660.so','cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78')
ko=read('machine.ko','f7a163aa28cabc348c5c99b7ce2cf0456492f6b0b18c8aefcc9313e264165eee')
rates=struct.unpack_from('<15I',ko,0x96a0+0x5d74)
def evaluate(pc,end,rate,p2d=0,eq=0):
    r={0:rate,1:p2d,2:eq}
    diff=0
    for _ in range(100):
        if pc==end:return r[8]
        if not (0x9bbfc<=pc<0x9be20 or 0x96b20<=pc<0x96c44):
            raise ValueError(hex(pc))
        w=struct.unpack_from('<I',hal,pc-4096)[0]
        pc+=4
        if not {0:diff==0,1:diff!=0,10:diff>=0,12:diff>0,13:diff<=0,14:True}[w>>28]:continue
        op=(w>>20)&255
        dst=(w>>12)&15
        src=(w>>16)&15
        imm=w&255
        shift=((w>>8)&15)*2
        value=((imm>>shift)|(imm<<(32-shift)))&0xffffffff
        if w&0xfffffff==0x12fff1e:return r[0]
        if op>>4==10:pc+=4+4*(((w&0xffffff)^0x800000)-0x800000)
        elif op==0x30:r[dst]=(src<<12)|(w&4095)
        elif op==0x34:r[dst]=(r[dst]&65535)|(((src<<12)|(w&4095))<<16)
        elif op==0x3a:r[dst]=value
        elif op==0x1a and w&0xff0==0:r[dst]=r[w&15]
        elif op==0x35:diff=r[src]-value
        elif op==0x15 and w&0xff0==0:diff=r[src]-r[w&15]
        else:raise ValueError(hex(w))
    raise ValueError('no return')
def index(rate):return evaluate(0x96b20,0x96c44,rate)
def convert(rate,p=0,e=0):return evaluate(0x9bbfc,None,rate,p,e)
for r in sorted((*rates,11025,22050,64000,128000)):
    print(r,convert(r),convert(r,0,1),convert(r,1),index(r),rates[index(convert(r))])
inputs=sorted((*rates,11025,22050,64000,128000))
expected=[48000,44100,48000,44100,96000,44100,48000,192000,88200,96000,
          192000,176400,192000,352800,384000,176400,192000,48000,48000]
assert [convert(r) for r in inputs]==expected
assert [convert(r,0,1) for r in inputs]==expected[:13]+[176400,192000]+expected[15:]
assert all(convert(r,1)==176400 for r in inputs)
assert [index(r) for r in rates[3:]]==list(range(3,15))
assert [rates[index(convert(r))] for r in inputs]==expected
```

</details>

### 9.4 Primary playback and PCM clock selection

**The local path can request both 44.1 and 48 kHz families.** The static checks trace configuration through the machine driver and codec to the FPGA write call. They do not establish the negotiated clock, a bit-perfect stream or the absence of resampling elsewhere.

1. In the section 9.3 module, the link at .rodata+0x8d40 names Primary MI2S Playback, msm-dai-q6-mi2s.0, es9038pro_dual.10-0049 and es9038pro HiFi. Its ID is 43 and the relocation at +0x8dc8 selects msm_common_be_hw_params_fixup. The jump table at .rodata+0xa8 selects .text+0x2ed0 for ID 43. This copies the first mi2s_rx_cfg rate into both rate bounds (+296 and +300), along with channel and format constraints.
2. In the section 8.1 kernel, es9038pro_dual_hw_params reads the rate at 0xe04e84 and stores it at state offset 640. If soc_i2s_use_one_line equals 1, it doubles that field at 0xe04f0c. The live flag is unknown. The driver derives sample width at 0xe04ef0. The call at 0xe053b0 supplies the resulting rate and width to fpga_config. Configuration command 1 reaches fpga_set_pcm_mode. Commands 3 and 8 use other paths. These command numbers are independent of the physical selector.
3. Evaluated the ARM64 comparisons at 0xd7f818–0xd7f92c for all 15 module table entries, assuming an accepted PCM width (16, 24 or 32). Ten select a rate byte for the FPGA write at 0xd7f930. Five reach the unsupported-rate branch at 0xd7f95c. Rates here refer to the argument reaching this helper, after any earlier changes.

| 44.1 kHz family in Hz | Code | 48 kHz family in Hz | Code |
|---:|---|---:|---|
| 44100 | 0x41 | 48000 | 0x81 |
| 88200 | 0x42 | 96000 | 0x82 |
| 176400 | 0x44 | 192000 | 0x84 |
| 352800 | 0x48 | 384000 | 0x88 |
| 705600 | 0x50 | 768000 | 0x90 |

The five unmatched inputs are 8000, 16000, 32000, 1411200 and 1536000 Hz. The section 9.3 helper can change these before this point. Similarly, a clock setting for 768000 does not imply that a player request for 768000 reaches it unchanged.

**Reporting limitation.** The path after 0xe053b0 continues to the reporting helper at 0xe053d8 without checking the FPGA return value there. The helper at 0xe05c18 formats SAMPLE_RATE from stored state and FORMAT from a flag, and sends a uevent. This is a software report. Independent clock and sample measurements would be needed to confirm bypass. No image was booted, no audio was played and no device settings were changed.

## 10. Native-rate playback decisions

### 10.1 Policy and offload eligibility

Stock Android 12 ARM64 libaudiopolicymanagerdefault.so (SHA-256 f13a0e2add3711e1c2d612d2d8c982392b64ae8b96d6002478c53ba33c5506be) builds its non-SKU directory list at 0x99590–0x99680 in the order /odm/etc, /vendor/etc/audio, /vendor/etc, /system/etc. The SKU branch also places /vendor/etc/audio before /vendor/etc. No earlier matching ODM or SKU policy was found in the extracted vendor tree. Treat the first vendor file as the expected configuration pending a live policy dump.

Parsed both audio_policy_configuration.xml files with Python ElementTree, selecting primary module source mix ports and counting only active profile children.

| Port | /vendor/etc/audio | /vendor/etc fallback |
|---|---|---|
| primary output and raw | 16-bit PCM, 44.1/48 through 176.4/192 kHz | 16-bit PCM, 48 kHz |
| deep_buffer | 16, 8_24, 32 and float PCM, both families through 705.6/768 kHz | packed 24-bit PCM, 44.1/48 kHz |
| direct_pcm | Only DSD_16_BIT and DSD_32_BIT | Absent |
| compressed_offload | Zero explicit profiles | MP3, AAC LC, HE v1 and HE v2 |

The first XML routes deep_buffer, direct_pcm and compressed_offload to Wired Headphones, Wired Headset and Speaker. Its ordinary direct PCM and compressed codec lists are comments. An empty profile list leaves runtime capabilities unresolved. Neither the port name nor the commented FLAC profile proves hardware decoding.

**Offload decision.** Stock getOffloadSupport checks audio.offload.disable, stream type 3 (music) and video permission at 0x83158–0x831ac. Both system and vendor build.prop set audio.offload.video=true and audio.offload.min.duration.secs=30. At 0x83210–0x8323c the nonnegative property is multiplied by 1,000,000 and compared with signed duration in microseconds. With those defaults, unknown duration −1 and 29,999,999 fail, while 30,000,000 passes this gate. Enabled non-offloadable effects can still veto at 0x8329c. Internal format checks at 0x832c4 and profile lookup with flag 0x10 at 0x83340 must also succeed. Even a positive support result leaves actual stream selection and the decoded rate unverified.

### 10.2 Mixer and HAL decisions

- Stock ARM64 libaudioprocessing.so (SHA-256 011f9cfbb6ff4df879fd910d1613e94fc8546ccb27cd23ef7bc0bc2d114379b4) passes track and mixer rates to TrackBase::setResampler at 0x5d9c4–0x5d9d0. For a fresh track with no resampler, equal rates exit at 0x20328. A different rate from the stored track rate with no existing resampler reaches AudioResampler::create at 0x2038c using the mixer rate. An unchanged stored rate can skip the update. An existing resampler can be retained at 0x20338 even after rates coincide. A final rate match cannot rule out earlier conversion.
- In the section 9.3 HAL, the ordinary local PCM branch with P2D priority set checks P2D, then EQ, then explicit resampling (0x99af8–0x99b84). With priority clear the explicit resampling test comes first at 0x99be8. The explicit target replaces both stream fields +240 and +176 at 0x99bf4–0x99bfc. The mark and target have separate setters at 0x49ca4 and 0x49c28. With no override, two already matching fields can bypass the conversion helper at 0x99ba0. Section 9.3 describes calls that actually reach it.
- At 0x36260 the unsigned test (use case − 3) < 9 selects IDs 3 through 11 for offload. At 0x40574–0x405a8 the offload setup copies the same rate from config +20 to stream +240 and codec +12. At 0x96aa4–0x96b1c update_hw_pcm_config_params takes codec +12 via stream +220 for offload, versus stream +176 for ordinary PCM. Both feed the same index lookup. A PCM field change alone cannot establish the offload clock.

**Higher indices.** In vendor/lib/libtinyalsa.so (SHA-256 6c0fbd53d970f9f1130e2fea038e5a08b7a1ac98c412dbd41dbcb1bf8e629707), mixer_ctl_set_value compares the element slot (HAL passes zero) with count at 0x3750. For enum type 3 the jump table at 0x3794 selects 0x3798. It stores the supplied value unchanged at +72 and submits the write at 0x37de. There is no seven-label limit on that value here.

The kernel compat path calls snd_ctl_elem_write at 0xdafec8. Its callback at 0xdb1698 resolves for this control via module relocation +0x1ca0 to +0x460. After successful interface selection the setter loads +72 and stores the mapped rate at +0x498. The unsigned bound at +0x3ed4 accepts indices 0–14 and defaults larger values to 48000. Thus 7–14 have a numeric path despite missing labels. Successful I/O and clock lock remain unmeasured.

### 10.3 Native-rate candidates

The strongest ordinary local PCM candidate is a fresh track played at normal speed with source, decoder, track and mixer all at the same rate. Assume no prior conversion, a compatible format and route, successful reconfiguration, no other rate override, an accepted PCM width and no one-line clock doubling. Under those conditions these rates survive the modeled configuration steps.

| Expected policy path | Candidate rates in kHz |
|---|---|
| Primary or raw, ordinary helper | 44.1, 48, 88.2, 96, 176.4, 192 |
| Deep buffer, ordinary helper | Same six plus 352.8 and 384 |
| Deep buffer, EQ helper | First six only |
| Deep buffer, P2D helper | Only 176.4 remains numerically equal. P2D changes representation, so exclude it from PCM bypass |
| Deep buffer, fields already matching and conversion skipped | All eight plus 705.6 and 768 if those rates were already established |

For example, 44.1 kHz decoded into a 48 kHz mixer fails the test even if the DAC later reports 44.1. For offload, require a granted compatible profile, matching codec rate, unchanged DSP output and matching backend rate. The offline data cannot establish the DSP output. If the one-line flag is set, the FPGA argument doubles and needs a separate transport interpretation. No row proves bit-perfect samples, a measured clock or Android 14 compatibility.

<details>
<summary>Reproduce the policy and rate intersections</summary>

Run after section 9.3 in the same Python session with both vendor XML files extracted. The clock set comes from section 9.4. The last path tests an identity mapping, without assuming it is reachable for every rate. The duration and ID checks model the branch boundaries.

```python
import xml.etree.ElementTree as ET
def ports(folder, digest):
    xml=read('vendor/etc/'+folder+'audio_policy_configuration.xml',digest)
    module=ET.fromstring(xml).find('.//module[@name="primary"]')
    return {p.get('name'):p.findall('profile')
            for p in module.findall('./mixPorts/mixPort[@role="source"]')}
first=ports('audio/','254c11f695b0449b40c9d0d6b02957e94a680dc3c37e6a0d6b7e32e88aff6f48')
fallback=ports('','999533fe9a53df8b61905b3dfcf5f167ea8ec72769770ee8a538c7a61fa0d339')
assert not first['compressed_offload'] and len(fallback['compressed_offload'])==4
assert [p.get('format') for p in first['direct_pcm']]==[
    'AUDIO_FORMAT_DSD_16_BIT','AUDIO_FORMAT_DSD_32_BIT']
assert [us>=30*1000000 for us in (-1,29999999,30000000)]==[False,False,True]
assert [i for i in range(16) if ((i-3)&0xffffffff)<9]==list(range(3,12))
clock={base<<n for base in (44100,48000) for n in range(5)}
def candidates(profile, target):
    offered=set(map(int,profile.get('samplingRates').split(',')))
    return {r for r in offered if r==target(r)==rates[index(target(r))] and r in clock}
paths=[convert,lambda r:convert(r,0,1),lambda r:convert(r,1),lambda r:r]
assert len(first['deep_buffer'])==4
for profile in first['deep_buffer']:
    results=[candidates(profile,path) for path in paths]
    assert results==[set(rates[3:11]),set(rates[3:9]),{176400},clock]
for name in ('primary output','raw'):
    assert candidates(first[name][0],convert)==set(rates[3:9])
    assert candidates(fallback[name][0],convert)=={48000}
assert candidates(fallback['deep_buffer'][0],convert)=={44100,48000}
```

</details>

## 11. High-resolution playback reachability

### 11.1 One-line I2S setting

**The stock kernel defaults to no doubling.** The section 8.1 kernel symbol soc_i2s_use_one_line is zero-initialized BSS at +0x2ac7ff0. Three successive ARM64 relative relocations starting at +0x1d22d18 connect the parameter at +0x1ada468 to its name es9038pro_dual.soc_i2s_use_one_line (+0x15fe4c4), param_ops_int (+0x11889a0) and that storage. The mode at parameter +24 is 0644. A privileged runtime change is possible.

No literal parameter name appeared in the boot header, decompressed ramdisk, remaining boot data after the kernel payload, DTBO, or raw vendor, system, system_ext and product images. Also searched 71 compressed DEX, SO and RC entries in APK, JAR and APEX files across those four filesystems. This does not inspect bootloader additions, generated names or live state.

Replayed the section 9.4 PCM comparisons for ten high-rate table entries with flag values 0, 1 and 2. Only exactly 1 doubles the rate at 0xe04f04–0xe04f10.

| Flag | Input rates with a defined PCM setting | Result for 705600 and 768000 Hz |
|---|---|---|
| 0 or 2 | All ten | Codes 0x50 and 0x90 |
| 1 | Eight through 352800 and 384000 | Doubled arguments 1411200 and 1536000 hit the unsupported branch |

This tests the FPGA command argument. Transport clock doubling alone does not demonstrate sample conversion. A read of /sys/module/es9038pro_dual/parameters/soc_i2s_use_one_line on the matching stock system would distinguish the live cases.

### 11.2 Dynamic profile discovery

An empty mix port starts a capability probe. It gives no guarantee of a playable format.

1. The section 10.1 manager references mixPort and mixPorts at 0xe1a20 and 0xe1a3c. After parsing profiles it compares the vector bounds at 0xe1d80. An empty vector leads to createFullDynamic(0) and add at 0xe1dac and 0xe1db8. This applies to compressed_offload and hifi_playback in the expected XML.
2. openOutputWithProfileAndDevice calls updateAudioProfiles at 0x43b24. Dynamic formats are checked at 0x5be2c and added at 0x5c11c. Per-format rate and channel checks at 0x5c300 and 0x5c570 lead to parameter queries and profile insertion at 0x5c88c. The validity check at 0x43b58 uses getFirstValidProfile at 0x5ca30. Failure closes the output at 0x43d74. Dynamic success closes, picks and reopens at 0x43bc8, 0x43c3c and 0x43c7c. Reopen failure skips addOutput.
3. Stock primary HAL output setup installs the handler at 0x43fac via 0x3f820–0x3f830. It checks sup_channels, sup_formats and sup_sampling_rates at 0x44060, 0x44518 and 0x446d8. It reads per-stream lists, so the following tables bound what this handler can return. A stream may return fewer entries or none.

| Response table | Encodable values |
|---|---|
| Formats at VA 0xae588 | PCM 16, packed 24, PCM 32, AC3, E-AC3, E-AC3 JOC, Dolby TrueHD, DTS, DTS HD, IEC61937 |
| Rates at VA 0xae5d8 | 32000, 44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000 Hz |

The comparison chains at 0x44558–0x44680 and 0x44750–0x44880 skip unknown values. This response path cannot advertise FLAC, ALAC, MP3, AAC, 705600 or 768000. A player can decode to PCM before Android output selection. Fixed XML profiles and dedicated DSD paths require separate checks.

### 11.3 Local playback paths

**The fixed deep-buffer profile has a conditional route to 705.6 and 768 kHz.** The stock system and vendor properties set audio.deep_buffer.media=true. The separate vendor.audio.feature.deepbuffer_as_primary.enable is false. Neither forces a particular track onto this path.

- On the PCM open branch with no higher-priority flag selected, 0x3fdb4 tests flag 8 (deep buffer). The branch at 0x3fdb8 goes to 0x4087c. The packed relocation at 0xaf19c selects pcm_config_deep_buffer, initially 48000 Hz. The copy is followed by a 20 ms period calculation at 0x408c0. For stereo 16- and 32-bit PCM the section below checks all ten rates against the arithmetic at 0x3d7a8–0x3d7d4. The two highest yield 14112 and 15360 frames at this step. Later period updates are possible.
- A nonzero period takes 0x408f4 to 0x40f5c. On the local branch with negative USB card ID, 0x40fbc loads the config rate and 0x40fc8–0x40fcc overwrite both +240 and +176. Thus the 48 kHz template does not fix the final rate. On a subsequent ordinary request for the same rate with both fields intact and overrides inactive, 0x99ba0 can skip conversion. A change that enters the ordinary helper instead reduces 705600 to 176400 and 768000 to 192000.
- The fixed XML list avoids the dynamic response ceiling. It does not prove Android chose that rate when opening the output. The equality check cannot recover a rate already lost in the player, mixer or DSP.

| Expected stock policy path | Local reachability |
|---|---|
| Primary and raw | Fixed PCM profiles through 192 kHz |
| Deep buffer | Eight ordinary candidates through 384 kHz. Two additional candidates require matching configuration and no doubling |
| compressed_offload | Local routes exist. The traced dynamic reply cannot advertise the top two rates. Actual decoder support remains unresolved |
| hifi_playback and compress_passthrough | USB and HDMI respectively. Neither routes to the local analog sinks |
| direct_pcm and dsd_compress_passthrough | DSD-specific profiles. The latter lists 2.8224 and 5.6448 MHz on Wired Headset, Wired Headphones and Line. PCM clock tests do not validate DSD |

**Verification boundary.** These are static paths and arithmetic tests on Android 12. No hardware playback, DSP negotiation, live flag read or Android 14 boot was performed. To confirm the highest rates, correlate an actual selected profile, track and mixer rates, PCM frontend constraints and backend clock with an independent measurement. A software rate event alone cannot confirm native playback.

<details>
<summary>Reproduce the route, table, parameter and period checks</summary>

Continue the section 10.3 Python session with the decompressed stock kernel named kernel. The flag comparison uses the section 9.4 clock set. The period model uses bytes per stereo frame.

```python
kernel=read('kernel','100109d9749238d43ffdffbaaa6a5d1c7fe646c8fb24a22d749a295ce6920920')
base=0xffffff8008080000
for i,(field,dest) in enumerate([(0,0x15fe4c4),(16,0x11889a0),(32,0x2ac7ff0)]):
    assert struct.unpack_from('<QQQ',kernel,0x1d22d18+i*24)==(
        base+0x1ada468+field,1027,base+dest)
assert struct.unpack_from('<H',kernel,0x1ada468+24)[0]==0o644
def table(va,count):
    for i in range(count):
        p,n=struct.unpack_from('<II',hal,va-8192+8*i)
        yield hal[p:hal.index(b'\0',p)].decode(),n
assert list(table(0xae5d8,9))==[(str(r),r) for r in rates[2:11]]
formats=['PCM_16_BIT','PCM_24_BIT_PACKED','PCM_32_BIT','AC3','E_AC3',
         'E_AC3_JOC','DOLBY_TRUEHD','DTS','DTS_HD','IEC61937']
assert [s for s,n in table(0xae588,10)]==['AUDIO_FORMAT_'+s for s in formats]
def word(pc):return struct.unpack_from('<I',hal,pc-4096)[0]
def branch(pc):
    w=word(pc)
    return pc+8+4*(((w&0xffffff)^0x800000)-0x800000)
assert word(0x3fdb4)==0xe3170008 and branch(0x3fdb8)==0x4087c
assert branch(0x408f4)==0x40f5c and branch(0x99ba0)==0x99ae4
assert [word(p) for p in (0x40fbc,0x40fc8,0x40fcc)]==[0xe5941000,0xe58b10f0,0xe58b10b0]
root=ET.parse('vendor/etc/audio/audio_policy_configuration.xml')
routes=root.find('.//module[@name="primary"]').findall('./routes/route')
def sinks(port):return {r.get('sink') for r in routes if port in r.get('sources').split(',')}
assert sinks('hifi_playback')=={'USB Device Out','USB Headset Out'}
assert sinks('compress_passthrough')=={'HDMI'}
assert sinks('dsd_compress_passthrough')=={'Wired Headset','Wired Headphones','Line'}
assert sinks('dsd_compress_passthrough')<=sinks('deep_buffer')
assert [len([r for r in clock if r<<(flag==1) in clock]) for flag in (0,1,2)]==[10,8,10]
for r in sorted(clock):
    for frame in (4,8):
        period=(((20*r*frame*0x10624dd3)>>38)+32*frame-1)//(32*frame)*32
        assert period==((r+1599)//1600)*32
    print(r,period,convert(r),rates[index(r)])
```

</details>

## 12. Negotiating 705.6 and 768 kHz PCM

### 12.1 Android output selection

In the stock policy manager from section 10.1, getOutputForDevices tests for music (stream 3) at 0x6d3d0. Zero flags, direct alone or the offload bit can reach the next check. If the virtual call at 0x6d400 returns a clear low bit, 0x6d414 reads audio.deep_buffer.media (true in the stock properties). This is a preference, subject to the preceding policy checks.

- The direct attempt at 0x6d504 uses the original flags on this path. Return −2 can lead to mixed PCM fallback after the flag and format tests at 0x6d510–0x6d528. The active local direct_pcm profiles describe DSD variants, so there is no fixed ordinary direct PCM profile for these two rates.
- The fallback enumerates outputs for the selected devices at 0x6d554. When the preference is set, 0x6d594 selects flag 8 and 0x6d5a8 stores it. The call to selectOutput at 0x6d5d8 receives the flags, format, channel mask and requested rate.
- selectOutput saves the request at 0x51da4. It compares the candidate rate with the request at 0x52324–0x52334. For requests above 48000, the comparison at 0x524bc–0x524c8 skips the rate score at 0x52504 when the candidate is slower. It continues evaluating the candidate. This check neither opens a new output nor forces the selected mixer to run at the requested rate.

For a 705600 Hz request, both 705600 and 768000 clear the high-rate comparison but only 705600 is equal. For 768000 Hz only 768000 clears it among the ten section 11.3 rates. A mixer already at 384000 misses both comparisons for either request. The section 9.2 reconfiguration path remains relevant even with a deep-buffer preference.

### 12.2 MultiMedia1 playback limits

**Both rates are present in the stock kernel and the regular DSP frontend.** This result applies to the following route, subject to the active platform and mixer configuration.

- The section 11.3 deep-buffer branch sets use case 0 at 0x40898. platform_get_pcm_device_id at 0x60478–0x6048c uses an eight-byte row at VA 0xb1b2c. Row zero defaults to playback device 0. No deep-buffer ID override was found in the six vendor audio_platform_info XML files. The base vendor/etc/mixer_paths.xml connects deep-buffer-playback and its headphones variant to PRI_MI2S_RX Audio Mixer MultiMedia1. Other mixer files have different routes.
- The stock machine module links MultiMedia1 to msm-pcm-dsp.0 (string relocations at .data +0x40d8/+0x4120 and .rodata +0xd4f8/+0xd540). Both boot trees contain qcom,msm-pcm-dsp-id 0. In audio_platform.ko, the MultiMedia1 playback descriptor at .data +0x1978 has rate mask 0x8007fffe and range 8000–1536000. Its startup list at .data +0xace0 includes both target rates.
- The regular DSP probe registers component +0x1ae08 at .text +0x1fd70. Its ops relocation +0x1aec8 points to .rodata +0xb8e8. Open at +0x21f08 selects the playback hardware at .rodata +0xbbd0 and applies the 19-entry list at .data +0x1afb8 via +0x21ff0. The separate no-IRQ playback template at +0xb6b8 stops at 192000. Do not use that limit for the regular path.
- Kernel snd_pcm_hw_rule_rate at 0xdbd9c8 uses 19 known rates at 0x15f0198. Bits 15 and 16 represent 705600 and 768000. Both survive the regular playback mask 0x7fffe.

Regular playback allows 1–8 channels, periods of 128–122880 bytes, 2–8 periods and a buffer up to 983040 bytes. Additional calls at +0x22000–0x22074 require integer period count, playback buffer of at least 256 bytes and 32-byte steps for period and buffer. These are host limits. A successful allocation, backend activation and DSP response are separate requirements.

### 12.3 DSP request and boundary tests

**Both rates can be represented and requested on the regular stereo PCM path. Successful negotiation with the DSP remains unconfirmed.** The result assumes the local MultiMedia1 route from section 12.2, a matching mixer and HAL configuration, no conversion or clock doubling, and the initial two-period template.

**Opening vs selecting.** PolicyAudioPort::pickAudioProfile calls pickSamplingRate at 0xe032c. On its non-direct maximum-selection path, 0xdf2dc–0xdf2e8 sets a limit of 768000 or unsigned maximum depending on port type. The loop at 0xdf308–0xdf320 retains the largest eligible rate. Applied to each fixed deep-buffer list from section 10.1, either limit yields 768000. For 705600 to remain native, an output must already match or be reconfigured. A 768000 mixer would still be a mismatch. The picker alone does not establish the live mixer rate.

| Rate in Hz | Stereo PCM bits | Initial frames per period | Bytes per period | Two-period buffer bytes |
|---:|---:|---:|---:|---:|
| 705600 | 16 | 14112 | 56448 | 112896 |
| 705600 | 32 | 14112 | 112896 | 225792 |
| 768000 | 16 | 15360 | 61440 | 122880 |
| 768000 | 32 | 15360 | 122880 | 245760 |

All four pass the extracted masks, rate lists, ranges and alignment tests. At 768000 Hz stereo 32-bit, the period reaches the exact limit. Even four extra frames (32 bytes, still aligned) exceed it. Eight periods at that size reach the buffer maximum. These calculations cover the initial setup. The HAL can change period size later at 0x99f90.

**Request path.** In audio_platform.ko, hw_params at +0x22774 divides buffer bytes by period bytes and calls q6asm_audio_client_buf_alloc_contiguous at +0x2277c. The allocator in audio_q6.ko checks the product against signed 32-bit capacity at +0x18ab0–0x18ac0 before page rounding. All four products fit. Allocation and physical stream registration at platform +0x22cb0 must succeed.

On the uncompressed prepare branch, the API version query at +0x22cec selects v5 for version 2 or above and v4 otherwise. The rate and channel count load at +0x22cf8 feeds the calls at +0x22d24 and +0x22d44. In audio_q6.ko, v5 saves the rate in w26 at +0x1e958 and stores all 32 bits at +0x1e9cc before apr_send_pkt at +0x1ea20. The v4 equivalents are +0x1e70c, +0x1e764 and +0x1e7b4. The send and wait paths can fail. The platform checks for a negative return at +0x22d48.

The next evidence needed is the actual selected output, final PCM parameters, DSP acknowledgement and measured clock on the matching stock build. No playback or device changes were performed. Android 14 compatibility remains blocked by section 7.6.

<details>
<summary>Reproduce the stereo frontend checks and negative controls</summary>

Continue the section 11.3 Python session with audio_platform.ko and audio_q6.ko from the same vendor/lib/modules directory. Keep assertions enabled. This checks the stock files and models host constraints without loading either module.

```python
platform=read('audio_platform.ko','e8b907042264ab554fb51c33e4c3ff8c5a3133bfea4380c304fe0768943903bc')
q6=read('audio_q6.ko','5b1c66036bccd179da87ff37e9b5291b0d46f6f1d7cfb3ce56272fda7fb3cc86')
def fields(b,p,fmt):return struct.unpack_from('<'+fmt,b,p)
data12=0x10cc98
cpu=fields(platform,data12+0x1980,'Q5I')
hw=fields(platform,0x35e40+0xbbd0,'I4xQ5I4x3Q2I')
_,formats,mask,low,high,cmin,cmax,bufmax,pmin,pmax,nmin,nmax=hw
known=fields(kernel,0x15f0198,'19I')
lists=[fields(platform,data12+p,'19I') for p in (0xace0,0x1afb8)]
assert all(fields(platform,data12+p+8,'II')==(19,0) for p in (0xacd0,0x1afa8))
assert fields(hal,0xb1b2c-0x3000,'i')==(0,)
count=fields(hal,0xb1218-0x3000+12,'I')[0]
assert count==2
def fits(r,width,frames,n):
    size=frames*2*(width//8)
    fmt={16:2,32:10}[width]
    return (r in known and all(r in values for values in lists)
            and bool(cpu[1]&mask&(1<<known.index(r)))
            and bool(cpu[0]&formats&(1<<fmt))
            and max(cpu[2],low)<=r<=min(cpu[3],high)
            and max(cpu[4],cmin)<=2<=min(cpu[5],cmax)
            and pmin<=size<=pmax and size%32==0
            and nmin<=n<=nmax and 256<=size*n<=bufmax)
for r,frames in [(705600,14112),(768000,15360)]:
    assert known.index(r) in (15,16)
    for width in (16,32):
        assert fits(r,width,frames,count)
        assert not fits(r,width,frames,1)
        print(r,width,frames,frames*width//4,frames*width//4*count)
assert fits(768000,32,15360,8)
assert not fits(768000,32,15364,2)
assert not fits(768000,32,15361,2)
assert not fits(768001,32,15360,2)
for pc,offset in [(0x1e764,68),(0x1e9cc,76)]:
    insn=fields(q6,0x7c+pc,'I')[0]
    assert insn==0xb9000000|((offset//4)<<10)|(31<<5)|26
```

</details>

## 13. Backend routing and clock requests

### 13.1 Application-rate fallback

**A 48 kHz processing request can coexist with a high-rate PCM stream.** The stock HAL tries audio_io_policy.conf at 0x8a308–0x8a328 and falls back to audio_output_policy.conf at 0x8a370–0x8a390. Only the latter was found in the vendor image (SHA-256 a19b5f63a86d6db26074e005451c479224f395c00cbd4c60fd63108fff021ac5). This separate file describes DSP application types. The section 10.1 XML describes Android ports.

- The deep_buffer entry has flag 8, PCM 16, 48000 Hz and app type 69936. For a matching 16-bit profile the search at 0x8ae40 skips rates below the request. After exhaustion, 0x8ae9c–0x8aedc retries at 48000 and stores 48000. Both 705600 and 768000 take that fallback given this list. The speaker branch can start at 48000 already (0x8afc4).
- A 32-bit PCM request cannot match that format list. The exact flags check at 0x8b170 excludes the direct profiles. The primary fallback at 0x8b208–0x8b210 and 0x8b288–0x8b290 can copy the default profile (48000, 16, 69937). A missing primary entry has a separate 48000/16 default at 0x8b244. These are application parameters, separate from the PCM width and rate.
- Before sending, the HAL calls audio_extn_utils_get_app_sample_rate_for_device at 0x8c598. Its jump table at 0x8bcf8 selects the platform rate adjustment at 0x8bda4 for sound device IDs 30, 32 and 64 (HDMI, DisplayPort and USB headset). Local speaker, line and headphone IDs 2, 8 and 9 skip that table. For ordinary high-rate PCM, a speaker device match at 0x8beb8 forces 48000, while a non-speaker can retain stream field +508. The result is read at 0x8bfb4 and stored as word three at 0x8c5f8 before mixer_ctl_set_array at 0x8c70c.

This identifies a potential conversion point. It does not establish the live application profile or the sample processing performed by DSP firmware.

### 13.2 Qualcomm processing rate

**The application rate reaches the Audio Device Manager (ADM) open request on two routing paths.** This is stronger evidence than the configuration file alone. It does not establish the frequency at the physical pins.

- In section 12's audio_platform.ko, the regular playback app-type setter at .text +0x20db8–0x20ddc reads the third mixer value at +88. When nonzero it replaces the rate in the 12-byte record passed to msm_pcm_routing_reg_stream_app_type_cfg. That function stores it at record +8 at +0x23e90. The table relocation at +0x23e5c targets .bss +0x689b0.
- With a nonzero app type, msm_pcm_routing_reg_phy_stream selects this same table at +0x24e84. It adds 8 to the indexed record at +0x24eac, loads the rate into w28 at +0x24ee0 and passes it in w2 to adm_open at +0x24f90–0x24fa4. Without an app type the alternative branch at +0x24eb4 uses backend data instead.
- In msm_pcm_routing_prepare, the nonzero app-type path also loads record +8 at +0x2b074–0x2b080 and passes it in w2 at +0x2b160–0x2b190. In audio_q6.ko, adm_open saves w2 in w24 at +0x4704. There are additional mode and topology checks, including a 48000 override at +0x4834 when the incoming w5 equals 2.

Given a successfully applied 48000 application record and the above nonzero app-type path, **both high-rate test cases fail an unchanged-rate check at ADM input** even if section 12's stream request passed. The DSP can have separate stream, processing and device rates. A measured resampling ratio or a claim that the DAC always runs at 48 kHz would go beyond this evidence. Confirm the live app record and processing topology before attributing native playback to the stock path.

### 13.3 Primary MI2S and DAC interface

**The ordinary deep-buffer branch requests 16-bit serial audio even for a 32-bit frontend.** This finding applies to update_hw_pcm_config_params with successful mixer writes. Later writers and specialized paths could change the values.

- In the stock HAL, the lookups at 0x96c50, 0x96c64 and 0x96c78 identify PRIM_MI2S_RX SampleRate, Format and Channels. The non-offload branch at 0x96cf4 selects format index 0. It writes this at 0x96d30 and channel index 3 at 0x96d60. In machine.ko, mi2s_rx_format_put maps index 0 to ALSA format 2 (S16_LE) at +0x600 and mi2s_rx_ch_put adds one at +0x784, producing four backend channels. The section 9.4 fixup applies these fields along with the selected rate. A 32-bit frontend does not establish 32-bit delivery to the DAC.
- Both boot trees give primary RX line mask 3. In audio_platform.ko, two set bits select +0xebd0. Mask 3 maps to mode 5 at +0xed00. Four channels select +0xf448 and mode 5 passes the mask at +0xf464. The rate loads from parameters +296 at +0xf500 and goes into the interface configuration at +0xf59c. Prepare calls afe_port_start at +0xf7e0 if the port needs starting.
- The primary playback descriptor at .data +0xefc0 admits four channels. The kernel es9038pro_dual_dai descriptor at 0x2107420 advertises up to two. Both masks include 705600 and 768000. The machine link byte at .rodata +0x8d40+161 is 0x44. In soc_pcm_open the test at 0xdf9aa0–0xdf9aa8 takes the early activation path, skipping the usual capability intersection. The descriptor difference alone cannot establish rejection or how the four transport channels map to analog outputs.

**Clock source and timing.** Both enabled sound nodes named sound (one per boot tree) provide four cells each for qcom,msm-mi2s-master and qcom,msm-mi2s-ext-mclk. The machine driver requests at least five at +0x4774 and +0x47b4. On those unmodified nodes the short reads skip the stores, leaving the zero-initialized primary fields at .bss +0x3c0+36 and +40. The first-user path selects external bit-clock ID 257 at +0x34a8–0x34c8 and skips the additional master-clock request at +0x34f8. This is an inference from stock files, subject to live tree and state changes.

The startup call at +0x34d4 reaches msm_mi2s_set_sclk. For playback it reads mi2s_rx_cfg at +0x36ec, selects a multiplier of 64 for format codes 6, 10 and 32 or 32 for S16_LE, then multiplies at +0x3730. The call at +0x3750 passes the result to afe_set_lpass_clock_v2. With the target rate already set, the expected S16_LE bit-clock requests are 22.5792 MHz at 705.6 kHz and 24.576 MHz at 768 kHz. These values describe a request for an external clock. The initial template is 48000 Hz and a subsequent user can skip setup at +0x3478. The order of mixer writes and startup therefore matters.

**Result.** The serial configuration can represent both rates. The modeled application record falls back to 48000 in all four cases. Neither a high-rate event nor an accepted frontend proves end-to-end native playback. No hardware was accessed.

<details>
<summary>Reproduce the application and interface checks</summary>

Continue the section 12.3 session with vendor/etc/audio_output_policy.conf copied to the current folder. The model assumes the ordinary deep-buffer flags, a matching 16-bit or unmatched 32-bit PCM format and the stock primary fallback. It checks selected instruction encodings and tables. It does not execute vendor code or measure the bus.

```python
import re
policy=read('audio_output_policy.conf','a19b5f63a86d6db26074e005451c479224f395c00cbd4c60fd63108fff021ac5').decode()
def profile13(name):
    body=re.search(r'(?m)^\s*'+name+r'\s*\{([^}]*)\}',policy).group(1)
    return dict(line.split() for line in body.splitlines() if line.strip())
deep,primary=map(profile13,('deep_buffer','default'))
assert deep['flags']=='AUDIO_OUTPUT_FLAG_DEEP_BUFFER'
assert primary['flags']=='AUDIO_OUTPUT_FLAG_PRIMARY'
def application13(rate,width):
    profile=deep if deep['formats']==f'AUDIO_FORMAT_PCM_{width}_BIT' else primary
    options=list(map(int,profile['sampling_rates'].split('|')))
    selected=next((x for x in options if x>=rate),None)
    if selected is None and any(x>=48000 for x in options):selected=48000
    return selected,int(profile['app_type'])
def op13(blob,pc):return fields(blob,124+pc,'I')[0]
assert [op13(platform,i) for i in (0x23e90,0x24ee0,0x24f90,0x2b080,0x2b160)]==[
    0xb900094c,0xb940011c,0x2a1c03e2,0xb9400114,0x2a1403e2]
assert [0x8bcf8+word(0x8bcf8+4*i) for i in (0,2,34)]==[0x8bd84]*3
assert word(0x96d2c)==0xe3a02000 and word(0x96d58)==0xe3a02003
assert op13(ko,0x600)==0x52800048 and op13(ko,0x784)==0x11000508
assert fields(ko,0x250f8+0x1008,'III')==(48000,2,2)
assert fields(ko,0x96a0+0x4eb8,'I')==(257,)
assert platform[0x35e40+0x118f+bin(3).count("1")]*4+0xeba0==0xebd0
assert platform[0x35e40+0x11b4+3]*4+0xf41c==0xf448
serial=fields(platform,data12+0xefc8,'Q5I')
codec=fields(kernel,0x2107420+0xd0,'Q5I')
assert serial[4:]==(1,4) and codec[4:]==(1,2)
assert not serial[0]&(1<<10) and serial[0]&codec[0]&(1<<2)
assert ko[0x96a0+0x8d40+161]&0xc0
assert op13(ko,0x3730)==0x1b0a7d29
for r in (705600,768000):
    assert serial[1]&codec[1]&(1<<known.index(r))
    assert rates[index(r)]==r
    for width,app in [(16,69936),(32,69937)]:
        assert application13(r,width)==(48000,app)
        print(r,width,app,48000,r*32)
```

</details>

## 14. FiiO playback services and startup order

### 14.1 Service selection and overrides

**Offline finding.** On the ordinary high-rate local PCM path, the HAL requests the stream rate at the serial mixer while retaining format index 0. I found no service write replacing the section 13 application-rate fallback. The fallback applies when that application profile is selected. Neither the fallback nor a serial request establishes the rate inside the DSP.

These are virtual addresses in the section 9.3 stock 32-bit HAL. `get_output_mode` at `0x96988–0x969b0` distinguishes local (0), USB (1) and A2DP (2). The physical selector in section 9.1 has a separate numbering scheme.

- At `0x3b634`, startup initializes processing flags. The reads at `0x9977c/0x997b0/0x997f8/0x9980c` cover All to DSD, DSD to PCM and EQ.
- Both the open helper (`0x98a40`) and service start (`0x99958`) call `0x98fa8`. For ordinary PCM with PCM-to-DSD, EQ and resampling marks clear, follow `0x9908c` to the unsigned comparison against 96,001 at `0x990a4–0x990b4`. Both 705,600 and 768,000 take `0x99134 → 0x99008 → 0x99018` and return false. A resampling mark can also take an earlier exit. This predicate alone cannot prove bypass.
- False selects the ordinary hardware update at `0x98ad4` and clears the processing mark at `0x99998` on service start. True sets the mark and starts processing at `0x99988–0x99990`. Worker creation appears at `0x9cf30/0x9cf90`. The write path tests the mark at `0x981ac` before the ring buffer at `0x981c4`.
- Ordinary PCM, DSD-to-PCM and MQA write format index 0 at `0x96d30/0x974bc/0x9772c`. PCM-to-DSD has its own branch at `0x98a5c`, open format 49 at `0x98a70` and mixer index 4 at `0x97b4c`. This exception does not establish wider native PCM.

**Scope of the service search.** Searching decompressed DEX and native libraries in `system/system/app/FiiOMusic/FiiOMusic.apk` found `setParameters` in classes3.dex and classes4.dex. None contained the literal strings `PRIM_MI2S_RX`, `App Type Cfg`, `mixer_ctl_set_value`, `/dev/snd/` or `tinyalsa`. The dynamic symbols of `vendor/lib/libfiioaqm.so` showed no direct mixer, open, write or ioctl calls. Indirect commands and other processes remain possible.

| Stock file | SHA-256 |
|---|---|
| FiiOMusic.apk | `2704b852a68bb081c9d9ded77a8167a6097c125ed6e35e7ece1962337a70d9f4` |
| libfiioaqm.so | `277d281a1e0a2034d1f1339717e4d04670dae024827ae37f375119f7668a67d9` |

### 14.2 Mixer and clock order

This trace follows a successful, fresh, local deep-buffer start with processing off and a route that needs enabling. Addresses follow call order across functions. Kernel addresses are Image offsets, and machine offsets refer to the section 13 module.

| Order | Stock path | Effect |
|---|---|---|
| 1 | HAL write at `0x4596c` → start_output_stream → `0x3b634` | Initialize flags. When the local device field at +476 is zero, `0x3b650 → 0x3b734` reaches update_deepbuffer_period_size at `0x3b74c`. For these high rates without PCM-to-DSD, `0x99fc4 → 0x99f90` sets 7,680 frames at stream +180. |
| 2 | select_devices at `0x3b90c` | Follow the application configuration update at `0x383fc` and route enable at `0x3861c` when required. The send at `0x35ea4` includes rate selection at `0x8c598` and the application mixer array at `0x8c70c`, before calibration at `0x35ec4` and route application at `0x36010`. |
| 3 | Local branch `0x3bd40–0x3bd48 → 0x3bdd4`, open helper at `0x3bdf0` | The helper copies stream +172…211 to stack +16…55 at `0x989ec–0x98a24`. It replaces format with 0 and channels with 4 at `0x98a20–0x98a30`, retaining rate, period and count. Stock vendor/lib/libtinyalsa.so maps format 0 to 16 bits in pcm_format_to_bits at Thumb `0x46e8–0x46fa`. |
| 4 | Ordinary update at `0x98ad4` | PRIM_MI2S_RX SampleRate at `0x96cc8` (index 11 or 12), then Format at `0x96d30` (0), then Channels at `0x96d60` (3). The playback info update at `0x98ce4` and change broadcast at `0x98cf0` precede the open. |
| 5 | pcm_open at `0x98de8` with stack +16 | DPCM frontend open calls backend startup at `0xdfc194`, then soc_pcm_open at `0xdf9750` and link startup at `0xdf9a94`. First user reaches machine +0x34d4 and the external clock request at +0x3750. An existing user can skip this at +0x3478. |
| 6 | Tinyalsa HW_PARAMS ioctl at `0x561c` inside pcm_open | Kernel `0xdfc7b0` calls backend hw_params, which reaches soc_pcm_hw_params at `0xdfaf20` for an eligible backend. Frontend parameters follow at `0xdfc7c0`. See sections 9.4 and 13.3 for fixup and interface setup. |
| 7 | pcm_is_ready at `0x98ea4`, pcm_prepare at `0x98eb4` | On successful return for local use case 0, the service start decision follows at `0x3c0e0–0x3c0f0`. Flag initialization and worker startup occur at different stages. |

**Implication.** Successful writes can replace the initial 48 kHz serial template before first-user clock setup. The expected requests are 22.5792 MHz and 24.576 MHz respectively. The separate application-rate decision occurs earlier. A broadcast can precede a failed open, and a shared backend can retain a previous clock. Neither case establishes the physical clock from the display.

### 14.3 Local PCM checks

**Revision to section 12.3.** Its stereo cases describe initial candidates. For the ordinary local helper in section 14.2, test the actual open request as four S16_LE channels. Both rates pass the checked host constraints. With two periods the results are as follows.

| Rate (Hz) | Period after update (frames) | Bytes per period | Buffer bytes | Bytes per period if initial 20 ms retained |
|---|---:|---:|---:|---:|
| 705600 | 7680 | 61440 | 122880 | 112896 |
| 768000 | 7680 | 61440 | 122880 | 122880 |

**Precision remains open.** Four 16-bit slots and two 32-bit samples both occupy eight bytes per frame. At HAL `0x98398 → 0x98870`, the format dispatch reads stream +248. Android PCM_32_BIT (3) takes `0x988e0 → 0x988e8`. For regular non-offload, non-mmap output, the buffer pointer and length go to pcm_write at `0x98980–0x98988` without a narrowing conversion in this helper. PCM_16_BIT (1) instead reaches `0x98918 → 0x9a25c` and pcm16_convert_pcm32 at `0x9a284`. This distinction warrants tracing sample order through the transport before inferring precision at the DAC.

Run after section 13.3 in the same Python session. These checks pin call sites, instructions and size limits. Branch reachability and ordering above come from static inspection. No live mixer, DSP or clock measurement was performed.

```python
def calls14(target,*sites):
    for pc in sites:
        assert word(pc)>>24==0xeb and branch(pc)==target
calls14(0x98fa8,0x98a40,0x99958)
assert [word(p) for p in range(0x990a4,0x990b8,4)]==[
    0xe59400f0,0xe3071701,0xe3401001,0xe1500001,0x2a00001e]
assert branch(0x990b4)==0x99134
for pc,target in [(0x3b634,0xaa240),(0x3b74c,0xaa270),(0x3b90c,0xa9f40),
                  (0x3bdf0,0xaa340),(0x98ad4,0xacd10),(0x98ce4,0xacd40),
                  (0x98cf0,0xacd50),(0x98de8,0xaa180),(0x98ea4,0xaa160),
                  (0x98eb4,0xaa1b0),(0x3c0f0,0xaa3d0)]:
    calls14(target,pc)
calls14(0xaa440,0x96cc8,0x96d30,0x96d60)
assert [word(p) for p in (0x98a20,0x98a28,0x98a2c,0x98a30,0x98dd0,0x98de4)]==[
    0xe3a00000,0xe58d0020,0xe3a00004,0xe58d0010,0xe28d7010,0xe1a03007]
assert word(0x99fc4)==0xe3a00c1e and branch(0x99fc8)==0x99f8c
assert word(0x99f90)==0xe58400b4
def kernel_call14(pc):
    w=fields(kernel,pc,'I')[0]
    assert w>>26==0x25
    return pc+4*(((w&0x3ffffff)^0x2000000)-0x2000000)
assert kernel_call14(0xdfc7b0)==0xdfae28
assert kernel_call14(0xdfaf20)==kernel_call14(0xdfc7c0)
assert max(cpu[4],cmin)<=4<=min(cpu[5],cmax)
assert cpu[0]&formats&(1<<2)
assert 4*16==2*32
for r,slot,initial in [(705600,11,14112),(768000,12,15360)]:
    assert index(r)==slot and application13(r,32)==(48000,69937)
    assert cpu[1]&mask&(1<<known.index(r)) and all(r in a for a in lists)
    assert max(cpu[2],low)<=r<=min(cpu[3],high)
    for frames in (7680,initial):
        size=frames*4*2
        assert pmin<=size<=pmax and size%32==0
        assert nmin<=count<=nmax and 256<=size*count<=bufmax
        print(r,slot,frames,size,size*count,r*32)
assert 15360*8==pmax and 15364*8>pmax
```

## 15. Android 14 audio compatibility shim

### 15.1 Reproduce the dispatch failure

The host test used extracted libraries only. No Binder driver, running Android guest or R9 was involved. Repeating the proxy and Thumb branch walks from section 7.2 gave the same failure on both device tables. Direct dispatch gets 1/25 IDevice and 1/41 IPrimaryDevice calls right, including inherited operations.

Run the Python blocks in section 15 in order in one normal Python 3 session with GNU binutils on PATH. Use a working directory beside the r9 checkout containing the three extracted trees below. The tests use the section 7.2 addresses and digests. They check the proxy ID instructions, primary jump table and named call targets. The links from cases to calls rely on the prior branch walk. No vendor code is executed.

```python
from pathlib import Path
import hashlib, re, struct, subprocess
report = Path('../r9/Android 14 port/README.md').read_text()
table = report.split('IPrimaryDevice method IDs and call sites')[1].split('</details>')[0]
rows = [line.split(' | ') for line in table.splitlines() if re.match(r'^\| \d+ ', line)]
assert len(rows) == 49
def library(root, digest):
    path = Path(root, 'android.hardware.audio@6.0.so')
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    return data
pins = re.findall(r'`([a-f0-9]{64})`', report.split('### 7.2')[1].split('<details>')[0])
stock, gsi, vendor = map(library, ['system/system/lib64','gsi/system/lib64','vendor/lib'], pins)
rel = subprocess.check_output(['readelf','-Wr','vendor/lib/android.hardware.audio@6.0.so'],text=True)
slots = [line.split()[4] for line in rel.splitlines() if 'JUMP_SLOT' in line]
def verify_proxy(blob, addr, code):
    assert struct.unpack_from('<I',blob,int(addr,16))[0] == 0x52800001 | code << 5
client, server = {}, {}
for i, row in enumerate(rows,1):
    num, name, ga, handler, sa, case, call = row
    assert num == f'| {i}'
    if i <= 41:
        verify_proxy(gsi,ga,i)
        client[i] = name
    verify_proxy(stock,sa,i)
    offset, = struct.unpack_from('<H',vendor,0x48e6a + 2*(i-1))
    assert 0x49e6a + 2*offset == int(case,16)
    pc = int(call.split()[0],16)
    a,b = struct.unpack_from('<HH',vendor,pc-4096)
    # Positive Thumb BLX immediates on this build only.
    assert a & 0xfc00 == 0xf000 and b & 0xf801 == 0xe800
    target = ((pc+4)&~3) + ((a&1023)<<12) + ((b&2046)<<1)
    idx, remainder = divmod(target-0x77610,16)
    assert idx >= 0 and remainder == 0
    server[i] = re.search(r'BnHw(?:Primary)?Device\d+_hidl_(\w+?)EPN',slots[idx])[1]
    assert server[i] == handler
assert [i for i in client if client[i] == server[i]] == [1]
```

### 15.2 Test a scoped transaction shim

**Pass for dispatch only.** A simulated Android 14 client can address every standard method on this R9 build. Keep ID 1, add six to IDs 2–7 and add eight to IDs 8–41. For example, master volume goes to 8, output open goes to 17 and setVoiceVolume goes to 34. The expected methods come independently from the ELF checks above. Testing both endpoints covers 25 base operations and 16 additional primary operations.

The model assumes a known R9 backend, synchronous device methods and an already validated HIDL 6.0 descriptor represented by its short name. Inherited methods carry the declaring interface token. A real adapter must distinguish objects returned by openDevice and openPrimaryDevice and support inherited calls on primary objects. Keep IBase operations such as interfaceChain on their generated path outside this translator. The ten rejection cases include an IBase ID, a stream object, a one-way call and incorrect tokens. No standard translation lands on a FiiO extension.

```python
device, primary = 'IDevice', 'IPrimaryDevice'
def translate(endpoint, token, code, flags=0):
    if flags != 0 or type(code) is not int:
        raise ValueError
    if endpoint == device and not 1 <= code <= 25:
        raise ValueError
    if endpoint not in (device,primary) or not 1 <= code <= 41:
        raise ValueError
    if token != (device if code <= 25 else primary):
        raise ValueError
    return code if code == 1 else code + (6 if code <= 7 else 8)

for endpoint, limit in [(device,25),(primary,41)]:
    outputs = set()
    for code in range(1,limit+1):
        token = device if code <= 25 else primary
        mapped = translate(endpoint,token,code)
        assert server[mapped] == client[code]
        outputs.add(mapped)
    assert len(outputs) == limit
    assert set(range(1,limit+9))-outputs == {2,3,4,5,6,7,14,15}
for bad in [(device,device,0),(device,primary,26),(primary,device,26),
            (primary,primary,1),(primary,primary,42),(primary,primary,49),
            ('IStream',device,2),(device,'IStream',2),(device,device,2,1),
            (device,device,256067662)]:
    try:
        translate(*bad)
    except ValueError:
        continue
    raise AssertionError(bad)
```

### 15.3 Parcel calls and adapter placement

**A narrow client adapter is worth guest testing.** The R9 manifest declares android.hardware.audio@6.0::IDevicesFactory/default over hwbinder. The GSI HAL adapter and stock vendor implementation each depend on their respective audio 6.0 bindings and libhidlbase. These are declared dependencies. Confirm the selected version and loaded library paths in the guest.

For all 41 shared methods the two ARM64 client libraries have the same declaring proxy and ordered list of direct calls through the procedure linkage table to Parcel and embedded helpers. Each includes a token write. In particular the effect IDs use writeUint64, consistent with the vendor readUint64 in both effect handlers (entries 0x3913c and 0x39260). ARM64 unsigned long and ARM32 unsigned long long in these signatures both carry 64 bits.

This strengthens the section 7.6 sample checks. It does not compare token values, buffer contents, indirect reply readers, runtime object ownership or error paths. The test scans instructions in address order. Include the extracted manifest and two additional libraries named below from the section 7.1 images.

```python
def proxy_calls(path, blob, plt):
    def output(*args):
        return subprocess.check_output([*args,path],text=True)
    jumps = [line.split()[4].split('@')[0] for line in output('readelf','-Wr').splitlines()
             if 'JUMP_SLOT' in line]
    targets = {plt+32+16*j:name for j,name in enumerate(jumps)}
    symbols = output('nm','-DSC')
    result = {}
    for pc,size,owner,name in re.findall(
            r'^(\w+) (\w+) T .*::BpHw((?:Primary)?Device)::_hidl_(\w+)\(',symbols,re.M):
        start = int(pc,16)
        calls = []
        for pos in range(start,start+int(size,16),4):
            op, = struct.unpack_from('<I',blob,pos)
            if op >> 26 != 0x25:
                continue
            dest = pos + 4*(((op&0x3ffffff)^0x2000000)-0x2000000)
            symbol = targets.get(dest,'')
            if 'Parcel' in symbol or 'Embedded' in symbol:
                calls.append(symbol)
        assert sum('writeInterfaceToken' in s for s in calls) == 1
        result[name] = (owner,calls)
    return result
old = proxy_calls('system/system/lib64/android.hardware.audio@6.0.so',stock,0xa3f40)
new = proxy_calls('gsi/system/lib64/android.hardware.audio@6.0.so',gsi,0xad470)
assert set(new) == set(client.values()) and set(old) == set(server.values())
for code,name in client.items():
    assert new[name][0] == ('Device' if code <= 25 else 'PrimaryDevice')
    assert new[name] == old[name], name
for name in ('addDeviceEffect','removeDeviceEffect'):
    assert any('writeUint64' in s for s in new[name][1])

import xml.etree.ElementTree as ET
manifest = ET.parse('vendor/etc/vintf/manifest.xml')
audio, = [h for h in manifest.findall('hal') if h.findtext('name') == 'android.hardware.audio']
assert audio.get('format') == 'hidl' and audio.findtext('transport') == 'hwbinder'
assert audio.findtext('fqname') == '@6.0::IDevicesFactory/default'
for path,digest in [
    ('gsi/system/lib64/libaudiohal@6.0.so','c7be8a4becd1270098c327525220cb2be5e61aaa12d6f51340f2e9afb379250e'),
    ('vendor/lib/hw/android.hardware.audio@6.0-impl.so','ae93a74175603e31aa1e44452ec5943ac159f25605476e1ffe4cfee3d9156e73')]:
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
    dynamic = subprocess.check_output(['readelf','-d',path],text=True)
    for soname in ('android.hardware.audio@6.0.so','libhidlbase.so'):
        assert f'Shared library: [{soname}]' in dynamic
```

### 15.4 Guest test plan

Select the private binding only for a verified R9 backend. The HIDL version alone cannot identify it. Keep system Binder libraries unchanged and avoid competing registrations for the factory name.

- [x] Exercise the R9 layout with a 64-bit client and 32-bit recording service over hwbinder. Verify the standard control, the original mismatch, all 41 translated method IDs, typed control examples, stream metadata, rejected configurations and service restart. See [section 16](#161-results-per-service).
- [x] Test generated client discovery, both factory returns and live input and output Binder references against guest fixtures. See [section 17](#17-generated-audio-bindings-in-the-guest).
- [ ] Verify full payloads and error paths beyond the tested examples. Test callback registration, shared queues, reference cleanup and recovery of cached handles.
- [ ] Integrate a private binding into the target build. Confirm loaded library paths, backend selection and standard behavior for unrelated clients with production service discovery and the actual FiiO HAL. Keep the section 6 safeguards in place.

## 16. Isolated Android 14 Binder guest

**The scoped translation worked over real kernel Binder with a recording service.** The unmodified mapping still fails. Three independent guest boots passed after a clean offline preparation. Each boot used one ARM64 client and two successive ARM32 service processes. Each service received 135 synchronous calls with replies and one final call interrupted deliberately. No R9, USB connection, ADB session or device image change was involved.

### 16.1 Results per service

| Guest test | Observed |
|---|---|
| Standard IDs against standard layout | 41/41 names and descriptors matched |
| Standard IDs against R9 layout | 1/41 matched, reproducing section 7.2 |
| Translated IDs against R9 layout | 41/41 matched, including inherited operations |
| Master volume and mute | Eight calls set and read back 0.25 and 0.75, then true and false in the corresponding rounds |
| Input and output buffer fixtures | Both directions transferred a 48-byte address, 88-byte config and 16-byte header with a nested 32-byte test buffer. Both echoed 48000 Hz and rejected zero Hz with fixture status −22 |
| Exit during initCheck | The client received BR_DEAD_REPLY. After the first exit it launched a replacement service and repeated every check on the same client connection |

The [probe](../scripts/audio-guest/probe.c) uses Android 14 libhidlbase Parcel routines and Binder scatter/gather transactions on /dev/hwbinder. It checks the relocated child pointer and contents in the receiving process. The 41-method sweep sends only a descriptor and code and checks a diagnostic name reply. The two method lists come from section 7.2. The service selects handlers using its own table, independently of the translation arithmetic. The twelve typed calls use test replies and synthetic metadata. No stream object or sound is produced.

**Scope.** QEMU 10.0.13 emulates a Cortex-A57 with 512 MiB RAM, no NIC, no host disk and no passthrough. The guest runs the Google UQ1A.231205.015 linkers, Bionic and HIDL libraries on Debian ARM64 Linux 6.12.117 with its matching Binder module, protocol 8. Both sides use the Google runtime. The test supplies a minimal init and explicit library paths. The linker warns about the missing generated linkerconfig. Android framework startup, production namespaces and SELinux policy remain untested.

The recording process occupies Binder handle zero directly in this private guest. The client explicitly selects the translation for the R9 fixture. This setup exercises actual cross-process IPC without hwservicemanager, generated audio proxies, the FiiO HAL or automatic discovery. The restart check covers a new context manager, not recovery of cached factory or stream handles.

### 16.2 Offline replay

Use a fresh directory outside Git on Debian 13 x86-64 with Bash, Python 3, coreutils, findutils, dpkg-deb, xz, Linux UAPI headers, libLLVM19 and the distribution runtime libraries. The [package list](../scripts/audio-guest/packages.sha256) records SHA-256 and Debian archive paths for the additional tools and kernel. Supply the original .deb basenames in a flat cache. Package hashes were checked against signed Debian trixie indexes. Use the section 7.1 Google image extracted with system/lib, system/lib64 and system/system_ext/apex under its root. The [runtime list](../scripts/audio-guest/runtime.sha256) pins all 36 guest files including the section 17 and 18 libraries. Keep all extracted files outside the checkout.

```bash
guest=/absolute/path/to/r9/scripts/audio-guest
bash "$guest/prepare.sh" /absolute/path/to/deb-cache /absolute/path/to/extracted-gsi
bash "$guest/run.sh"
```

[Preparation](../scripts/audio-guest/prepare.sh) unpacks locally without installing packages. The [runner](../scripts/audio-guest/run.sh) verifies the runtime, kernel and module, builds both test binaries, boots a temporary ramdisk and requires the R9 GUEST PASS marker. Repeat only the runner for subsequent boots. No network access or root privileges are needed for replay.

Section 17 follows up on the generated client, registration and stream references.

## 17. Generated audio bindings in the guest

**The guest client discovered the registered factory and used both returned streams.** The Android 14 proxy sent master volume to the wrong R9 handler without translation. The private binding corrected that call and completed both stream paths. This supports continuing with a scoped client adapter. The full Android system and the FiiO service remain untested.

### 17.1 Registration and discovery

Three processes used the section 16 guest kernel. The ARM64 [client](../scripts/audio-guest/client.cpp) called the GSI's generated HIDL service manager 1.0 and audio 6.0 proxy methods. Two separate ARM32 processes ran the [test registry and recording factory](../scripts/audio-guest/registry.c). Only the registry held context handle zero. The kernel transferred the factory, device and stream references between processes.

1. The factory sent an IServiceManager add request with an embedded default instance name and a strong local Binder node. The fixture constructs this wire request manually. The registry issued a nested IBase interfaceChain call and checked IDevicesFactory followed by IBase before accepting the handle. The fixture rejected a duplicate registration by design.
2. The generated BpHwServiceManager::get returned null for the missing instance and a non-null remote object for android.hardware.audio@6.0::IDevicesFactory/default. The client used that object's Binder reference to construct the factory proxy.
3. Generated openDevice("primary") and openPrimaryDevice callbacks supplied distinct device proxies. The client called the generated control and stream methods while their callback references were live.

### 17.2 Control and stream results

| Path | Guest observation |
|---|---|
| Original GSI control | The 0.375 volume request reached ID 2, assigned to setMasterVolumeDac on the R9. The mock deliberately returned an error. This establishes the collision only. |
| Translated IDevice | ID 8 decoded volume 0.375. ID 17 carried the output open to device node 102. |
| Translated IPrimaryDevice | Inherited ID 12 decoded mute true. ID 18 carried the input open to primary node 103. |
| Output | Node 105 received IStream getSampleRate at ID 4 and close at ID 26. The proxy returned the fixture's 48000 Hz. |
| Input | Node 104 received the same two operations and returned the fixture's 44100 Hz. |

The generated clients serialized device strings, a 48-byte address, an 88-byte config and a nonempty metadata vector. The service checked a 12-byte output track or 64-byte input track, then returned a strong stream node and echoed the config. The client checked both callback results and used the returned proxies for the query and close. Rates are test values. No samples were transferred.

### 17.3 Replay and limitations

Start with section 16.2 preparation in a fresh directory. The updated lists include the four GSI binding libraries and three compile-time header packages. Older prepared directories lack these files. Run all three modes in the prepared directory.

```bash
bash "$guest/run.sh" control
bash "$guest/run.sh" bindings
bash "$guest/run.sh" baseline
```

All three boots passed. Control requires evidence of the expected rejection. Bindings requires successful callbacks on both paths. Baseline reruns section 16, including service death and replacement. Check the runner exit status because the generic guest completion line alone does not distinguish the two generated-client outcomes.

The [binding builder](../scripts/audio-guest/bindings.py) verifies the section 7.2 GSI hash and each original transaction instruction. In the temporary guest copy it remaps 40 device constants by method name and confirms the changed instruction set. ID 1, factory and stream methods stay unchanged. The guest variant SHA-256 was `5c9908fd2590b901b62eba6f4855f58a61877c3b1f487508b499c5e5ec166e23`. The extracted original stays intact. No modified binary is checked in.

The client uses build-specific C++ ABI declarations and pins its top-level references until guest exit. This tests generated methods against a small registry and mock service. It does not establish compatibility with production hwservicemanager, VINTF, SELinux, the Android linker namespaces or the vendor HAL. The section 16 linker warning is still present. Stream close does not establish reference cleanup, queue operation or playback.

Section 18 checks the wider platform requirements before further audio work.

## 18. Framework and vendor VINTF compatibility

**The pinned Google Android 14 framework and R9 Android 12 vendor descriptors pass in both directions.** No additional mandatory HAL mismatch surfaced. The build must include the system_ext VNDK 31 declaration. The section 17 audio mismatch remains possible even with a VINTF pass.

### 18.1 Guest matrix tests

The [guest probe](../scripts/audio-guest/vintf.cpp) calls the Google image's ARM64 libvintf.so. It loads both manifests and both matrices through VintfObject, checks each manifest against the opposite matrix with HalManifest::checkCompatibility, then runs VintfObject::checkCompatibility. The [staging script](../scripts/audio-guest/vintf.py) pins the XML trees by file count and SHA-256 over sorted relative paths and file hashes. The candidate used 20 vendor, 16 Google system and one Google system_ext XML files. No separate product or vendor/odm VINTF XML appeared in the inspected images. The stock comparison uses 12 stock system XML files and one stock system_ext file with the same Android 14 checker.

| Profile | Input change | Device vs framework | Framework vs device | Combined return |
|---|---|---|---|---|
| stock | R9 Android 12 descriptors throughout | Pass | Pass | 0 |
| gsi | Google system and bundled system_ext with R9 vendor | Pass | Pass | 0 |
| mixed | Google system with stock system_ext XML | Pass | Pass | 0 |
| kernel | Google candidate with stock kernel facts added | Pass | Pass | 0 |
| no-ext | Omit system_ext XML | Pass | Fail, VNDK 31 absent | 1 |
| missing-hal | Remove Google allocator fragment | Pass | Fail, IAllocator/ashmem absent | 1 |
| bad-policy | Change vendor policy version to 99.0 | Fail, unsupported version | Pass | 1 |
| bad-kernel | Limit Binder devices to binder alone | Fail, missing hwbinder and vndbinder | Pass | 1 |

The last four rows are deliberate negative controls on temporary guest copies. All eight tests produced their expected results. Both system_ext variants declare VNDK 31. Only the XML was swapped in the mixed test. This gives no assurance about using stock system_ext binaries with Android 14.

**Framework requirements.** The R9 manifest targets framework compatibility matrix (FCM) level 4. The Google image includes levels 4–8. All 61 HAL entries in its level 4 matrix are optional. The vendor SELinux policy version 31.0 is listed in compatibility_matrix.device.xml. This checks the version declaration only.

**Vendor requirements.** The R9 device matrix requires VNDK 31, system SDK 29 and six HIDL instances. The Google framework supplies ISensorManager/default, IAllocator/ashmem, IServiceManager/default, IMapper/ashmem, ITokenManager/default and Wi-Fi IKeystore/default. The service manager's 1.2 declaration satisfies the requested 1.0 interface.

### 18.2 Kernel requirements

QEMU runs a Debian kernel. To check the R9 independently, the kernel profiles read the exact decompressed stock Image from section 8.4, extract the embedded IKCONFIG and place its settings and version 4.19.157 into a temporary device manifest. The library's kernel check is enabled with flag 4. RuntimeInfo is excluded so the guest cannot supply its own kernel or AVB measurements.

The 4.19 branch at FCM 4 requires at least 4.19.42. A separate XML comparison matched all 227 settings from three applicable groups including the ARM64 conditions. Removing the two additional Binder device names from the synthetic manifest triggered the expected failure in libvintf. Keep the declared target level for upgrade planning. Raising the target would change the requirements. For example, the level 5 4.19 rules require CONFIG_DEBUG_FS=n while the R9 has y, and level 6 requires at least 4.19.191 for that kernel family.

### 18.3 Other services and feature risks

The 88 vendor HAL XML entries include repeated packages and multiple versions. A declaration says what the image advertises. It cannot establish that a service starts, registers or works with Android 14.

| Area | R9 declarations or finding | Follow-up |
|---|---|---|
| Audio | HIDL 6.0 audio and effect factories | Preserve the section 17 translation test. The VINTF pass did not detect the transaction collision. |
| Display | Composer 2.1, allocator and mapper 3.0 and 4.0 | Test the graphics libraries and both mapper architectures in the intended linker namespaces. |
| Connectivity | Bluetooth HCI 1.0, Bluetooth audio 2.0, Wi-Fi 1.5, supplicant 1.4, hostapd 1.3, USB 1.0 | Confirm framework client support and vendor service startup. |
| Power and lighting | AIDL IPower/default and ILights/default | Check registration and policy before any functional trial. |
| Security and boot | Keymaster 4.0, Gatekeeper 1.0, boot control 1.1 fragment | Key storage, verified boot and rollback remain separate gates. |

**Two optional framework services disappear in the Google candidate.** The R9 device matrix marks both optional. The stock system manifest declares them. Neither the Google framework XML nor the GSI file listing contains the corresponding service. The mixed XML profile does not restore the missing stock system manifest entries.

- The stock system_ext executable qccsyshalservice provides the QCC service. The vendor executable qcc-trd and both architectures of libqcc_file_agent.so and libqdma_file_agent.so import IQccsyshal::getService.
- The stock system executable sigma_miracasthalservice provides the Sigma Miracast service. Both vendor architectures of libmiracast.so import Isigma_miracast::getService.

These imports establish possible callers. Whether the R9 uses them, retries indefinitely or tolerates absence is unknown. Inspect init triggers and failure handling before deciding whether to port either provider.

**Vendor extension.** android.hardware.quectelat@1.0::IQuectelat/default is present on vendor but absent from the Google framework matrices. The stock system clients mango-lwm2m and libquecteltel.so import its getService method. Neither client was found in the GSI. This requires a separate extension and unused-HAL review if those features matter. The guest did not run the full VTS suite or metadata-based deprecation and unused-HAL checks.

### 18.4 Replay and next test

Use the section 16.2 clean setup with the current runtime list. Keep inputs outside Git. Under the input root, preserve the extracted etc/vintf directories beneath vendor, system/system, system_ext, gsi/system and gsi/system/system_ext. Add the section 8.4 decompressed Image as kernel at that root. The runner stages only the required XML and reads the kernel locally for the two kernel profiles. It never boots the R9 image.

```bash
inputs=/absolute/path/to/input-root
for profile in stock gsi mixed kernel no-ext missing-hal bad-policy bad-kernel; do
    bash "$guest/run.sh" vintf "$inputs" "$profile" || exit 1
done
```

The runner requires the expected direction and diagnostic on each negative control. A clean preparation also passed the kernel profile and all three section 17 modes. To repeat the optional caller checks with GNU binutils, include the binaries below under the same partition roots.

```bash
(
    cd "$inputs" || exit 1
    for file in vendor/bin/qcc-trd vendor/lib{,64}/lib{qcc_file_agent,qdma_file_agent,miracast}.so \
                system/system/bin/mango-lwm2m system/system/lib64/libquecteltel.so; do
        printf '%s\n' "$file"
        nm -DC "$file" | grep -E '::(IQccsyshal|Isigma_miracast|IQuectelat)::getService' || exit 1
    done
)
```

**Next test.** Compile the combined Android 14 platform and R9 vendor SELinux policy offline. Check service labels, init dependencies and linker namespace visibility for the retained vendor services. The guest has explicit library paths and no generated linkerconfig. This milestone did not verify policy compilation, runtime registration, AVB, a full system boot or recovery. Keep the R9 on its working build.

## Data appendix

Expand a section to view the original CSV rows. To reuse a table, copy its code block into a file with the indicated name. Earlier tables record narrower checks. A blank Android 14 field in the initial dependency inventory means that comparison had not yet been performed. The final two tables describe the same 11 scenarios, with one row per scenario and one row per unresolved reference respectively.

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

<details>
<summary>Individual and grouped import counts · 12 rows</summary>

`r9-android14-summary.csv`

```csv
Component,Bits,Direct dependencies,Strong imports,Unmatched individually,Unmatched as group,Excluded weak imports
android.hardware.audio.service,32,11,20,0,0,0
audio.primary.sdm660.so,32,19,263,0,0,0
libfiioaqm.so,32,5,19,0,0,0
android.hardware.audio@6.0-impl.so,32,17,220,0,0,3
android.hardware.audio.effect@6.0-impl.so,32,18,253,0,0,3
audio.usb.default.so,32,9,55,0,0,0
audio.bluetooth_qti.default.so,32,12,43,0,0,0
audioserver,64,20,27,1,1,0
libaudioflinger.so,64,30,592,21,18,4
libaudioclient.so,64,27,477,56,56,3
libaudiopolicymanagerdefault.so,64,17,249,18,18,0
libaudiohal@6.0.so,64,28,176,3,3,0
```

</details>

<details>
<summary>Direct symbol comparison · 2,394 rows</summary>

`r9-android14-symbols.csv`

```csv
Android 12 component,Architecture,Strong import name,Stock direct libraries exporting it,Matched against Android 14 + vendor,Matched with five Android 12 framework files kept together,Demangled missing symbol
vendor/bin/hw/android.hardware.audio.service,32,_ZN7android12ProcessState14initWithDriverEPKc,libbinder.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZN7android12ProcessState15startThreadPoolEv,libbinder.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZN7android12ProcessState4selfEv,libbinder.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZN7android8hardware12ProcessState16initWithMmapSizeEj,libhidlbase.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZN7android8hardware17joinRpcThreadpoolEv,libhidlbase.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZN7android8hardware22configureRpcThreadpoolEjb,libhidlbase.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZN7android8hardware40registerPassthroughServiceImplementationERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEES9_S9_,libhidlbase.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZNK7android7RefBase9decStrongEPKv,libutils.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZNKSt3__120__vector_base_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEC1ERKS5_,libc++.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_ZdlPv,libc++.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,_Znwj,libc++.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,__android_log_assert,liblog.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,__android_log_print,liblog.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,__libc_init,libc.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,__stack_chk_fail,libc.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,__stack_chk_guard,libc.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,memcpy,libc.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,property_get_int32,libcutils.so,True,True,
vendor/bin/hw/android.hardware.audio.service,32,signal,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,XML_GetBuffer,libexpat.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,XML_ParseBuffer,libexpat.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,XML_ParserCreate,libexpat.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,XML_ParserFree,libexpat.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,XML_SetElementHandler,libexpat.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android14sp_report_raceEv,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android23sp_report_stack_pointerEv,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android7RefBase10onFirstRefEv,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android7RefBase13onLastWeakRefEPKv,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android7RefBase15onLastStrongRefEPKv,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android7RefBase20onIncStrongAttemptedEjPKv,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android7RefBaseC2Ev,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android7RefBaseD2Ev,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android8hardware5power4V1_26IPower10getServiceERKNSt3__112basic_stringIcNS4_11char_traitsIcEENS4_9allocatorIcEEEEb,android.hardware.power@1.2.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZN7android8hardware7details13return_statusD2Ev,libhidlbase.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNK7android7RefBase9decStrongEPKv,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNK7android7RefBase9incStrongEPKv,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNK7android8hardware6Status11descriptionEv,libhidlbase.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNK7android8hardware7details13return_status16onValueRetrievalEv,libhidlbase.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNKSt3__121__basic_string_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKcj,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6resizeEjc,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE9push_backEc,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEj,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE4syncEv,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE5imbueERKNS_6localeE,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE5uflowEv,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6setbufEPci,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6xsgetnEPci,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6xsputnEPKci,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE9showmanycEv,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEEC2Ev,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__15mutex4lockEv,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__15mutex6unlockEv,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__15mutexD1Ev,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__18ios_base4initEPv,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZNSt3__19basic_iosIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZTv0_n12_NSt3__113basic_ostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZTv0_n12_NSt3__113basic_ostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_ZdlPv,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,_Znwj,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__android_log_assert,liblog.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__android_log_print,liblog.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__b64_pton,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__cxa_atexit,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__cxa_finalize,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__cxa_guard_acquire,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__cxa_guard_release,libc++.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__errno,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__memcpy_chk,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__memset_chk,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__open_2,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__stack_chk_fail,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__stack_chk_guard,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__strlcat_chk,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__strlcpy_chk,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__strlen_chk,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__vsnprintf_chk,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,__vsprintf_chk,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,access,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_decode,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_flush,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_getBitDepth,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_getCurrentAudioType,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_getCurrentSampleRate,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_getMaximumEmptyChunkSize,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_getMinimumEmptyChunkSize,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_getOriginalSampleRate,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_getOutput,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_getOutputState,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,aqm_initialise,libfiioaqm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,atof,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,atoi,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,atrace_begin_body,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,atrace_end_body,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,atrace_get_enabled_tags,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,audio_route_apply_and_update_path,libaudioroute.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,audio_route_free,libaudioroute.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,audio_route_init,libaudioroute.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,audio_route_reset_and_update_path,libaudioroute.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,calloc,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,chdir,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,clock_gettime,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,close,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,closedir,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_close,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_drain,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_get_error,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_get_metadata,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_get_tstamp,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_next_track,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_nonblock,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_open,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_partial_drain,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_pause,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_read,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_resume,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_set_gapless_metadata,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_set_max_poll_wait,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_set_metadata,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_set_next_track_param,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_start,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_stop,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_wait,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,compress_write,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,config_find,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,config_free,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,config_load,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,config_node,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,cos,libm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,dlclose,libdl.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,dlerror,libdl.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,dlopen,libdl.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,dlsym,libdl.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,dprintf,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,error_log_create,libaudioutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,error_log_destroy,libaudioutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,error_log_dump,libaudioutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,exp,libm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,exp2,libm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,fclose,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,ferror,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,fgets,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,fopen,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,fread,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,free,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,fwrite,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,getcwd,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,hal_log_mask,libaudio_log_utils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,hashmapCreate,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,hashmapForEach,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,hashmapFree,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,hashmapGet,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,hashmapPut,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,hashmapRemove,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,ioctl,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,is_compress_ready,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,is_compress_running,libtinycompress.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,load_file,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,log,libm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,log_utils_deinit,libaudio_log_utils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,log_utils_init,libaudio_log_utils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,lrint,libm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,malloc,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,memcmp,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,memcpy,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,memcpy_by_audio_format,libaudioutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,memset,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_close,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_array,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_enum_string,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_name,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_num_enums,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_num_values,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_range_max,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_range_min,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_type,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_type_string,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_get_value,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_set_array,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_set_enum_by_string,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_set_value,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_ctl_update,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_get_ctl,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_get_ctl_by_name,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_get_name,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_get_num_ctls,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,mixer_open,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,opendir,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_bytes_to_frames,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_close,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_frames_to_bytes,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_get_buffer_size,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_get_error,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_get_htimestamp,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_get_poll_fd,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_is_ready,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_mmap_begin,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_mmap_commit,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_mmap_get_hw_ptr,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_mmap_read,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_mmap_write,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_open,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_params_free,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_prepare,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_read,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_start,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_stop,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pcm_write,libtinyalsa.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pow,libm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,prctl,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,profile_init,libalsautils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,profile_is_format_valid,libalsautils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,profile_is_sample_rate_valid,libalsautils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,profile_is_valid,libalsautils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,profile_read_device_info,libalsautils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,property_get,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,property_get_bool,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,property_get_int32,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,property_set,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_attr_init,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_attr_setdetachstate,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_cond_destroy,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_cond_init,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_cond_signal,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_cond_timedwait,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_cond_wait,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_condattr_init,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_condattr_setclock,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_create,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_exit,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_join,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_mutex_destroy,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_mutex_init,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_mutex_lock,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_mutex_trylock,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_mutex_unlock,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_mutexattr_destroy,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_mutexattr_init,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,pthread_mutexattr_settype,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,read,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,readdir,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,register_for_dynamic_logging,libaudio_log_utils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,sched_get_priority_min,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,sched_setaffinity,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,sched_setscheduler,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,set_sched_policy,libprocessgroup.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,setpriority,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,sin,libm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,sincos,libm.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,sscanf,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,stderr,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_add_int,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_add_str,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_create,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_create_str,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_del,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_destroy,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_get_int,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_get_str,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_has_key,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,str_parms_to_str,libcutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strcasecmp,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strchr,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strcmp,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strdup,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strerror,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strlcat,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strlcpy,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strlen,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strncmp,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strstr,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strtok_r,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strtol,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,strtoul,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,systemTime,libutils.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,usleep,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,vsnprintf,libc.so,True,True,
vendor/lib/hw/audio.primary.sdm660.so,32,write,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,_Unwind_Resume,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,_ZNKSt3__120__vector_base_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
vendor/lib/libfiioaqm.so,32,_ZSt9terminatev,libc++.so,True,True,
vendor/lib/libfiioaqm.so,32,_ZdlPv,libc++.so,True,True,
vendor/lib/libfiioaqm.so,32,_Znwj,libc++.so,True,True,
vendor/lib/libfiioaqm.so,32,__aeabi_unwind_cpp_pr0,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,__aeabi_unwind_cpp_pr1,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,__android_log_print,liblog.so,True,True,
vendor/lib/libfiioaqm.so,32,__cxa_atexit,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,__cxa_begin_catch,libc++.so,True,True,
vendor/lib/libfiioaqm.so,32,__cxa_finalize,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,__gxx_personality_v0,libc++.so,True,True,
vendor/lib/libfiioaqm.so,32,__stack_chk_fail,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,__stack_chk_guard,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,abort,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,memcmp,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,memcpy,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,memset,libc.so,True,True,
vendor/lib/libfiioaqm.so,32,strlen,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android10VectorImpl13finish_vectorEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android10VectorImplC2ERKS0_,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter10keyRoutingE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter11keyChannelsE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter11keyHwAvSyncE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter13keyFrameCountE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter14keyInputSourceE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter14keyScreenStateE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter15keySamplingRateE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter16keyDeviceConnectE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter17keyStreamHwAvSyncE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter18valueListSeparatorE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter19keyDeviceDisconnectE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter25keyStreamSupportedFormatsE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter26keyStreamSupportedChannelsE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter31keyStreamSupportedSamplingRatesE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter3addERKNS_7String8ES3_,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter6addIntERKNS_7String8Ei,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter6addKeyERKNS_7String8E,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter7valueOnE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter8addFloatERKNS_7String8Ef,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter8valueOffE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter9keyBtNrecE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameter9keyFormatE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameterC1ERKNS_7String8E,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14AudioParameterD1Ev,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android14sp_report_raceEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android16SortedVectorImplC2Ejj,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android16SortedVectorImplD2Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android17formatsFromStringERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEEPKc,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android22channelMasksFromStringERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEEPKc,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android23samplingRatesFromStringERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEEPKc,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android23sp_report_stack_pointerEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase11linkToDeathERKNS_2spINS_8hardware20hidl_death_recipientEEEy,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase12getDebugInfoENSt3__18functionIFvRKNS2_9DebugInfoEEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase12getHashChainENSt3__18functionIFvRKNS_8hardware8hidl_vecINS6_10hidl_arrayIhLj32EJEEEEEEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase13unlinkToDeathERKNS_2spINS_8hardware20hidl_death_recipientEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase14interfaceChainENSt3__18functionIFvRKNS_8hardware8hidl_vecINS6_11hidl_stringEEEEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase19interfaceDescriptorENSt3__18functionIFvRKNS_8hardware11hidl_stringEEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase21notifySyspropsChangedEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase21setHALInstrumentationEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase4pingEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase5debugERKNS_8hardware11hidl_handleERKNS4_8hidl_vecINS4_11hidl_stringEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android6Thread10readyToRunEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android6Thread11requestExitEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android6Thread3runEPKcij,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android6Thread4joinEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android6ThreadC2Eb,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android6ThreadD0Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android6ThreadD1Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android6ThreadD2Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7RefBase10onFirstRefEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7RefBase13onLastWeakRefEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7RefBase15onLastStrongRefEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7RefBase20onIncStrongAttemptedEjPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7RefBaseC2Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7RefBaseD2Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7String85clearEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7String85setToEPKc,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7String8C1EPKc,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7String8C1ERKS0_,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7String8C1Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android7String8D1Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_handleC1EPK13native_handle,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_handleD1Ev,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_handleaSEOS1_,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_stringC1EPKc,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_stringC1ERKS1_,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_stringC1Ev,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_stringD1Ev,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_stringaSEOS1_,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_stringaSEPKc,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware11hidl_stringaSERKS1_,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut21notifySyspropsChangedEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut21setHALInstrumentationEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut4pingEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_010IStreamOut5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice21notifySyspropsChangedEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice21setHALInstrumentationEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice4pingEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014IPrimaryDevice5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014implementation9CoreUtils17sinkMetadataToHalERKNS1_6common4V6_012SinkMetadataEPNSt3__16vectorI21record_track_metadataNSA_9allocatorISC_EEEE,android.hardware.audio@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014implementation9CoreUtils18deviceAddressToHalERKNS1_6common4V6_013DeviceAddressEP15audio_devices_tPc,android.hardware.audio@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014implementation9CoreUtils19sourceMetadataToHalERKNS1_6common4V6_014SourceMetadataEPNSt3__16vectorI23playback_track_metadataNSA_9allocatorISC_EEEE,android.hardware.audio@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014implementation9CoreUtils20deviceAddressFromHalE15audio_devices_tPKcPNS1_6common4V6_013DeviceAddressE,android.hardware.audio@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_014implementation9CoreUtils21microphoneInfoFromHalERK33audio_microphone_characteristic_tPNS2_14MicrophoneInfoE,android.hardware.audio@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory21notifySyspropsChangedEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory21setHALInstrumentationEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory4pingEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_015IDevicesFactory5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice21notifySyspropsChangedEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice21setHALInstrumentationEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice4pingEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IDevice5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream21notifySyspropsChangedEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream21setHALInstrumentationEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream4pingEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_07IStream5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn21notifySyspropsChangedEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn21setHALInstrumentationEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn4pingEv,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio4V6_09IStreamIn5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils14audioPortToHalERKNS3_9AudioPortEP10audio_port,android.hardware.audio.common@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils16audioConfigToHalERKNS3_11AudioConfigEP12audio_config,android.hardware.audio.common@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils16audioPortFromHalERK10audio_portPNS3_9AudioPortE,android.hardware.audio.common@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils18audioConfigFromHalERK12audio_configbPNS3_11AudioConfigE,android.hardware.audio.common@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils20audioPortConfigToHalERKNS3_15AudioPortConfigEP17audio_port_config,android.hardware.audio.common@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils21audioPortConfigsToHalERKNS0_8hidl_vecINS3_15AudioPortConfigEEEPNSt3__110unique_ptrIA_17audio_port_configNSB_14default_deleteISE_EEEE,android.hardware.audio.common@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware7details13errorWriteLogEiPKc,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware7details13return_statusD2Ev,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware7details13return_statusaSEOS2_,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware7details8logErrorERKNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEE,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware9EventFlag15createEventFlagEPNSt3__16atomicIjEEPPS1_,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware9EventFlag15deleteEventFlagEPPS1_,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware9EventFlag4waitEjPjxb,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android8hardware9EventFlag4wakeEj,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android9EffectMap3getERKy,android.hardware.audio.common-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android9SingletonINS_9EffectMapEE5sLockE,android.hardware.audio.common-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZN7android9SingletonINS_9EffectMapEE9sInstanceE,android.hardware.audio.common-util.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android14AudioParameter12toStringImplEb,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android14AudioParameter3getERKNS_7String8ERS1_,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android14AudioParameter5getAtEjRNS_7String8ES2_,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android14AudioParameter6getIntERKNS_7String8ERi,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android6Thread6getTidEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android7RefBase9decStrongEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android7RefBase9incStrongEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android8hardware11hidl_handle15getNativeHandleEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android8hardware11hidl_handleptEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android8hardware11hidl_string5c_strEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNK7android8hardware6Status11descriptionEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNKSt3__120__vector_base_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNKSt3__121__basic_string_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKc,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKcj,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6insertEjPKc,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNSt3__15mutex4lockEv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNSt3__15mutex6unlockEv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNSt3__15mutexD1Ev,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNSt3__19to_stringEi,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZNSt3__19to_stringEj,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZSt7nothrow,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZTVN7android14AudioParameterE,libmedia_helper.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZTv0_n12_N7android6ThreadD0Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZTv0_n12_N7android6ThreadD1Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZdaPv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZdlPv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_Znaj,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZnajRKSt9nothrow_t,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_Znwj,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,_ZnwjRKSt9nothrow_t,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__android_log_assert,liblog.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__android_log_print,liblog.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__assert,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__cxa_atexit,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__cxa_finalize,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__cxa_guard_acquire,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__cxa_guard_release,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__cxa_pure_virtual,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__errno,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__stack_chk_fail,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,__stack_chk_guard,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,abort,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,ashmem_create_region,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,ashmem_set_prot_region,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,atrace_begin_body,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,atrace_end_body,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,atrace_get_enabled_tags,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,close,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,free,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,getpid,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,hw_get_module_by_class,libhardware.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,memcpy,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,memmove,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,memset,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,mmap,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,munmap,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,native_handle_close,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,native_handle_create,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,native_handle_delete,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,pthread_mutex_lock,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,pthread_mutex_unlock,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,strcmp,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,strerror,libc.so,True,True,
vendor/lib/hw/android.hardware.audio@6.0-impl.so,32,strlen,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,EffectCreate,libeffects.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,EffectCreateOnDevice,libeffects.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,EffectDumpEffects,libeffects.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,EffectGetDescriptor,libeffects.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,EffectQueryEffect,libeffects.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,EffectQueryNumberEffects,libeffects.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,EffectRelease,libeffects.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android10VectorImpl13finish_vectorEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android10VectorImpl13removeItemsAtEjj,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android14sp_report_raceEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android16SortedVectorImpl3addEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android16SortedVectorImplC2Ejj,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android16SortedVectorImplD2Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android23sp_report_stack_pointerEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase11linkToDeathERKNS_2spINS_8hardware20hidl_death_recipientEEEy,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase12getDebugInfoENSt3__18functionIFvRKNS2_9DebugInfoEEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase12getHashChainENSt3__18functionIFvRKNS_8hardware8hidl_vecINS6_10hidl_arrayIhLj32EJEEEEEEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase13unlinkToDeathERKNS_2spINS_8hardware20hidl_death_recipientEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase14interfaceChainENSt3__18functionIFvRKNS_8hardware8hidl_vecINS6_11hidl_stringEEEEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase19interfaceDescriptorENSt3__18functionIFvRKNS_8hardware11hidl_stringEEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase21notifySyspropsChangedEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase21setHALInstrumentationEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase4pingEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android4hidl4base4V1_05IBase5debugERKNS_8hardware11hidl_handleERKNS4_8hidl_vecINS4_11hidl_stringEEE,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android6Thread10readyToRunEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android6Thread11requestExitEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android6Thread3runEPKcij,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android6Thread4joinEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android6ThreadC2Eb,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android6ThreadD0Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android6ThreadD1Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android6ThreadD2Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android7RefBase10onFirstRefEv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android7RefBase12weakref_type16attemptIncStrongEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android7RefBase12weakref_type7decWeakEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android7RefBase12weakref_type7incWeakEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android7RefBase13onLastWeakRefEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android7RefBase15onLastStrongRefEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android7RefBase20onIncStrongAttemptedEjPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android7RefBaseC2Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android7RefBaseD2Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_handleC1EPK13native_handle,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_handleC1Ev,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_handleD1Ev,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_handleaSERKS1_,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_stringC1EPKc,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_stringC1Ev,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_stringD1Ev,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_stringaSEOS1_,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_stringaSEPKc,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware11hidl_stringaSERKS1_,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6common4V6_014implementation9UuidUtils12uuidToStringERK12audio_uuid_s,android.hardware.audio.common@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6common4V6_014implementation9UuidUtils9uuidToHalERKNS3_4UuidEP12audio_uuid_s,android.hardware.audio.common@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014IDownmixEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014implementation11EffectUtils17effectConfigToHalERKNS3_12EffectConfigEP15effect_config_s,android.hardware.audio.effect@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014implementation11EffectUtils19effectConfigFromHalERK15effect_config_sbPNS3_12EffectConfigE,android.hardware.audio.effect@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_014implementation11EffectUtils23effectDescriptorFromHalERK19effect_descriptor_sPNS3_16EffectDescriptorE,android.hardware.audio.effect@6.0-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IBassBoostEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_016IEqualizerEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_017IVisualizerEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_018IVirtualizerEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_019IPresetReverbEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023ILoudnessEnhancerEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_023INoiseSuppressionEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_026IEnvironmentalReverbEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAcousticEchoCancelerEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_027IAutomaticGainControlEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEy,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLj32EJEEEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect21notifySyspropsChangedEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect21setHALInstrumentationEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect4pingEv,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware5audio6effect4V6_07IEffect5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio.effect@6.0.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware7details13errorWriteLogEiPKc,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware7details13return_statusD2Ev,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware7details8logErrorERKNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEE,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware9EventFlag15createEventFlagEPNSt3__16atomicIjEEPPS1_,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware9EventFlag15deleteEventFlagEPPS1_,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware9EventFlag4waitEjPjxb,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware9EventFlag4wakeEj,libfmq.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android8hardware9mapMemoryERKNS0_11hidl_memoryE,libhidlmemory.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android9EffectMap10INVALID_IDE,android.hardware.audio.common-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android9EffectMap3addEPP18effect_interface_s,android.hardware.audio.common-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android9EffectMap6removeEPP18effect_interface_s,android.hardware.audio.common-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android9SingletonINS_9EffectMapEE5sLockE,android.hardware.audio.common-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZN7android9SingletonINS_9EffectMapEE9sInstanceE,android.hardware.audio.common-util.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNK7android16SortedVectorImpl7indexOfEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNK7android7RefBase10createWeakEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNK7android7RefBase9decStrongEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNK7android7RefBase9incStrongEPKv,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNK7android8hardware11hidl_handle15getNativeHandleEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNK7android8hardware11hidl_handleptEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNK7android8hardware7details13return_status16onValueRetrievalEv,libhidlbase.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNKSt3__120__vector_base_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKc,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKcj,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6insertEjPKc,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNSt3__15mutex4lockEv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNSt3__15mutex6unlockEv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNSt3__19to_stringEi,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZNSt3__19to_stringEj,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZSt7nothrow,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZTv0_n12_N7android6ThreadD0Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZTv0_n12_N7android6ThreadD1Ev,libutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZdaPv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZdlPv,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_Znaj,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_Znwj,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,_ZnwjRKSt9nothrow_t,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,__android_log_print,liblog.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,__assert,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,__cxa_atexit,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,__cxa_finalize,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,__cxa_pure_virtual,libc++.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,__errno,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,__memcpy_chk,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,__stack_chk_fail,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,__stack_chk_guard,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,abort,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,ashmem_create_region,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,ashmem_set_prot_region,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,atrace_begin_body,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,atrace_end_body,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,atrace_get_enabled_tags,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,close,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,memcmp,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,memcpy,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,memmove,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,memset,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,mmap,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,munmap,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,native_handle_close,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,native_handle_create,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,native_handle_delete,libcutils.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,pthread_mutex_destroy,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,pthread_mutex_init,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,pthread_mutex_lock,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,pthread_mutex_unlock,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,strcmp,libc.so,True,True,
vendor/lib/hw/android.hardware.audio.effect@6.0-impl.so,32,strerror,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,__android_log_assert,liblog.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,__android_log_print,liblog.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,__cxa_finalize,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,__stack_chk_fail,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,__stack_chk_guard,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,adjust_channels,libaudioutils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,atoi,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,calloc,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,dprintf,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,free,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,memcpy,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,memset,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_dump,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_get_channel_count_strs,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_get_closest_channel_count,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_get_default_channel_count,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_get_default_format,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_get_default_sample_rate,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_get_format_strs,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_get_highest_sample_rate,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_get_sample_rate_strs,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_init,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_is_cached_for,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_is_format_valid,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_is_sample_rate_valid,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,profile_read_device_info,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_close,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_dump,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_get_capture_position,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_get_channel_count,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_get_format,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_get_latency,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_get_period_size,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_get_presentation_position,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_get_sample_rate,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_open,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_prepare,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_read,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,proxy_write,libalsautils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,pthread_mutex_init,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,pthread_mutex_lock,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,pthread_mutex_trylock,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,pthread_mutex_unlock,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,realloc,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,sleep,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,str_parms_add_str,libcutils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,str_parms_create,libcutils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,str_parms_create_str,libcutils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,str_parms_destroy,libcutils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,str_parms_get_str,libcutils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,str_parms_has_key,libcutils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,str_parms_to_str,libcutils.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,strcmp,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,strdup,libc.so,True,True,
vendor/lib/hw/audio.usb.default.so,32,usleep,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z10adev_closeP11hw_device_t,libbluetooth_audio_session_qti.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z13adev_dump_2_1PK15audio_hw_devicei,libbluetooth_audio_session_qti_2_1.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z19adev_set_parametersP15audio_hw_devicePKc,libbluetooth_audio_session_qti.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z22adev_open_input_streamP15audio_hw_devicei15audio_devices_tP12audio_configPP15audio_stream_in19audio_input_flags_tPKc14audio_source_t,libbluetooth_audio_session_qti.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z23adev_close_input_streamP15audio_hw_deviceP15audio_stream_in,libbluetooth_audio_session_qti.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z23adev_open_output_streamP15audio_hw_devicei15audio_devices_t20audio_output_flags_tP12audio_configPP16audio_stream_outPKc,libbluetooth_audio_session_qti.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z23adev_set_parameters_2_1P15audio_hw_devicePKc,libbluetooth_audio_session_qti_2_1.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z24adev_close_output_streamP15audio_hw_deviceP16audio_stream_out,libbluetooth_audio_session_qti.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z26adev_get_input_buffer_sizePK15audio_hw_devicePK12audio_config,libbluetooth_audio_session_qti.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z26adev_open_input_stream_2_1P15audio_hw_devicei15audio_devices_tP12audio_configPP15audio_stream_in19audio_input_flags_tPKc14audio_source_t,libbluetooth_audio_session_qti_2_1.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z27adev_close_input_stream_2_1P15audio_hw_deviceP15audio_stream_in,libbluetooth_audio_session_qti_2_1.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z27adev_open_output_stream_2_1P15audio_hw_devicei15audio_devices_t20audio_output_flags_tP12audio_configPP16audio_stream_outPKc,libbluetooth_audio_session_qti_2_1.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z28adev_close_output_stream_2_1P15audio_hw_deviceP16audio_stream_out,libbluetooth_audio_session_qti_2_1.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z30adev_get_input_buffer_size_2_1PK15audio_hw_devicePK12audio_config,libbluetooth_audio_session_qti_2_1.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Z9adev_dumpPK15audio_hw_devicei,libbluetooth_audio_session_qti.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZN6vendor3qti9btoffload21bt_audio_pre_init_qtiEv,libbluetooth_audio_session_qti.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZN6vendor3qti9btoffload4V2_121bt_audio_pre_init_qtiEv,libbluetooth_audio_session_qti_2_1.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZN7android4base10LogMessage6streamEv,libbase.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZN7android4base10LogMessageC1EPKcjNS0_11LogSeverityES3_i,libbase.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZN7android4base10LogMessageD1Ev,libbase.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZN7android4base9ShouldLogENS0_11LogSeverityEPKc,libbase.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNKSt3__16locale9use_facetERNS0_2idE,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNKSt3__18ios_base6getlocEv,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEE6sentryC1ERS3_,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEE6sentryD1Ev,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEb,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEf,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEi,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNSt3__15ctypeIcE2idE,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNSt3__16localeD1Ev,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZNSt3__18ios_base5clearEj,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_ZdlPv,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,_Znwj,libc++.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,__cxa_finalize,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,__errno,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,__stack_chk_fail,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,__stack_chk_guard,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,calloc,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,free,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,memset,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,strcmp,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,strdup,libc.so,True,True,
vendor/lib/hw/audio.bluetooth_qti.default.so,32,strlen,libc.so,True,True,
system/bin/audioserver,64,_ZN7android12AudioFlinger11instantiateEv,libaudioflinger.so,True,True,
system/bin/audioserver,64,_ZN7android12ProcessState15startThreadPoolEv,libbinder.so,True,True,
system/bin/audioserver,64,_ZN7android12ProcessState4selfEv,libbinder.so,True,True,
system/bin/audioserver,64,_ZN7android13AAudioServiceC1Ev,libaaudioservice.so,True,True,
system/bin/audioserver,64,_ZN7android14IPCThreadState14joinThreadPoolEb,libbinder.so,True,True,
system/bin/audioserver,64,_ZN7android14IPCThreadState4selfEv,libbinder.so,True,True,
system/bin/audioserver,64,_ZN7android18AudioPolicyServiceC1Ev,libaudiopolicyservice.so,True,True,
system/bin/audioserver,64,_ZN7android18limitProcessMemoryEPKcmm,libmediautils.so,True,True,
system/bin/audioserver,64,_ZN7android21defaultServiceManagerEv,libbinder.so,True,True,
system/bin/audioserver,64,_ZN7android23sp_report_stack_pointerEv,libutils.so,True,True,
system/bin/audioserver,64,_ZN7android8String16C1EPKc,libutils.so,True,True,
system/bin/audioserver,64,_ZN7android8String16D1Ev,libutils.so,True,True,
system/bin/audioserver,64,_ZN7android8hardware22configureRpcThreadpoolEmb,libhidlbase.so,True,True,
system/bin/audioserver,64,_ZN7android9TimeCheck23setSystemReadyTimeoutMsEj,libmediautils.so,False,False,android::TimeCheck::setSystemReadyTimeoutMs(unsigned int)
system/bin/audioserver,64,_ZNK7android7RefBase9decStrongEPKv,libutils.so,True,True,
system/bin/audioserver,64,_ZNK7android7RefBase9incStrongEPKv,libutils.so,True,True,
system/bin/audioserver,64,_Znwm,libc++.so,True,True,
system/bin/audioserver,64,__android_log_print,liblog.so,True,True,
system/bin/audioserver,64,__cfi_slowpath,libdl.so,True,True,
system/bin/audioserver,64,__libc_init,libc.so,True,True,
system/bin/audioserver,64,__stack_chk_fail,libc.so,True,True,
system/bin/audioserver,64,abort,libc.so,True,True,
system/bin/audioserver,64,dlerror,libdl.so,True,True,
system/bin/audioserver,64,dlopen,libdl.so,True,True,
system/bin/audioserver,64,dlsym,libdl.so,True,True,
system/bin/audioserver,64,property_get_int32,libcutils.so,True,True,
system/bin/audioserver,64,signal,libc.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10AudioMixer12sInitRoutineEv,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10AudioMixer12sOnceControlE,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10AudioMixer17setBufferProviderEiPNS_19AudioBufferProviderE,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10IInterface8asBinderERKNS_2spIS0_EE,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10IInterfaceC2Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10IInterfaceD0Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10IInterfaceD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10IInterfaceD2Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10PipeReaderC1ERNS_4PipeE,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImpl13editArrayImplEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImpl13finish_vectorEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImpl13removeItemsAtEmm,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImpl16editItemLocationEm,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImpl3addEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImpl3popEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImpl4pushEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImpl5clearEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImpl8insertAtEPKvmm,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImplC2ERKS0_,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImplC2Emj,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImplD2Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10VectorImplaSERKS0_,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android10mediautils7UidInfo7getInfoEj,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioEffect12guidToStringEPK12audio_uuid_sPcm,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem10startInputEi,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem10stopOutputEi,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem11startOutputEi,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem12releaseInputEi,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem13releaseOutputEi,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem13setCodecParamEjjjj,libaudioclient.so,False,True,"android::AudioSystem::setCodecParam(unsigned int, unsigned int, unsigned int, unsigned int)"
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem14registerEffectEPK19effect_descriptor_siNS_18product_strategy_tE15audio_session_ti,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem15getInputForAttrEPK18audio_attributes_tPii15audio_session_tRKNS_7content22AttributionSourceStateEPK17audio_config_base19audio_input_flags_tS4_S4_,libaudioclient.so,False,True,"android::AudioSystem::getInputForAttr(audio_attributes_t const*, int*, int, audio_session_t, android::content::AttributionSourceState const&, audio_config_base const*, audio_input_flags_t, int*, int*)"
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem15moveEffectsToIoERKNSt3__16vectorIiNS1_9allocatorIiEEEEi,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem16getOutputForAttrEP18audio_attributes_tPi15audio_session_tP19audio_stream_type_tRKNS_7content22AttributionSourceStateEPK12audio_config20audio_output_flags_tS3_S3_PNSt3__16vectorIiNSF_9allocatorIiEEEE,libaudioclient.so,False,True,"android::AudioSystem::getOutputForAttr(audio_attributes_t*, int*, audio_session_t, audio_stream_type_t*, android::content::AttributionSourceState const&, audio_config const*, audio_output_flags_t, int*, int*, std::__1::vector<int, std::__1::allocator<int>>*)"
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem16setEffectEnabledEib,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem16unregisterEffectEi,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem18getOutputForEffectEPK19effect_descriptor_s,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem20getStrategyForStreamE19audio_stream_type_t,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem22calculateMinFrameCountEjjjjf,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem24getDeviceConnectionStateE15audio_devices_tPKc,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem24get_audio_policy_serviceEv,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem26onNewAudioModulesAvailableEv,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11AudioSystem9stopInputEi,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11ClientProxy12obtainBufferEPNS_5Proxy6BufferEPK8timespecPS4_,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11ClientProxy13releaseBufferEPNS_5Proxy6BufferE,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11ClientProxyC1EPNS_18audio_track_cblk_tEPvmmbb,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11ClientProxyC2EPNS_18audio_track_cblk_tEPvmmbb,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11ServerProxyC2EPNS_18audio_track_cblk_tEPvmmbb,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11audio_utils7Balance10setBalanceEf,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11audio_utils7Balance14setChannelMaskE20audio_channel_mask_t,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11audio_utils7Balance7processEPfm,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android11dumpAllowedEv,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12MemoryDealerC1EmPKcj,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12SPDIFEncoder17isFormatSupportedE14audio_format_t,libaudiospdif.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12SPDIFEncoder5resetEv,libaudiospdif.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12SPDIFEncoder5writeEPKvm,libaudiospdif.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12SPDIFEncoderC2E14audio_format_t,libaudiospdif.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12SPDIFEncoderD2Ev,libaudiospdif.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12checkIMemoryERKNS_2spINS_7IMemoryEEE,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12mediametrics4Item10selfrecordEv,libmediametrics.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12mediametrics4ItemD1Ev,libmediametrics.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12mediametrics8BaseItem12submitBufferEPKcm,libmediametrics.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android12uptimeMillisEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android13IAudioFlinger16CreateTrackInput8fromAidlERKNS_5media18CreateTrackRequestE,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android13IAudioFlinger17CreateRecordInput8fromAidlERKNS_5media19CreateRecordRequestE,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android13TypeConverterINS_13DefaultTraitsI12audio_mode_tEEE6mTableE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioMixerBase12process__nopEv,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioMixerBase6createEi20audio_channel_mask_t14audio_format_ti,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioMixerBase6enableEi,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioMixerBase7destroyEi,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioMixerBase7disableEi,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter10keyRoutingE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter11keyChannelsE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter11keyHwAvSyncE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter13keyFrameCountE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter13keyMonoOutputE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter14keyInputSourceE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter14keyScreenStateE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter15keySamplingRateE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter16keyDeviceConnectE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter17keyStreamHwAvSyncE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter18valueListSeparatorE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter19keyDeviceDisconnectE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter25keyStreamSupportedFormatsE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter26keyStreamSupportedChannelsE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter31keyStreamSupportedSamplingRatesE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter3addERKNS_7String8ES3_,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter6addIntERKNS_7String8Ei,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter6removeERKNS_7String8E,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter8valueOffE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter9keyBtNrecE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameter9keyFormatE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameterC1ERKNS_7String8E,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioParameterD1Ev,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioValidator17validateAudioPortERK13audio_port_v7NSt3__117basic_string_viewIcNS4_11char_traitsIcEEEE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioValidator18validateAudioPatchERK11audio_patchNSt3__117basic_string_viewIcNS4_11char_traitsIcEEEE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioValidator20validateDualMonoModeE22audio_dual_mono_mode_t,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioValidator20validatePlaybackRateERK19audio_playback_rate,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioValidator23validateAudioPortConfigERK17audio_port_configNSt3__117basic_string_viewIcNS4_11char_traitsIcEEEE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14AudioValidator32validateAudioDescriptionMixLevelEf,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14Format_InvalidE,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14Format_isEqualERKNS_12NBAIO_FormatES2_,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14IPCThreadState13flushCommandsEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14IPCThreadState4selfEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14MonoPipeReaderC1EPNS_8MonoPipeE,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android14sp_report_raceEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android15BatteryNotifier13noteStopAudioEj,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android15BatteryNotifier14noteResetAudioEv,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android15BatteryNotifier14noteStartAudioEj,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android15BatteryNotifierC1Ev,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android15dumpDeviceTypesERKNSt3__13setI15audio_devices_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android15requestPriorityEiiibb,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android15settingsAllowedEv,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android16Format_frameSizeERKNS_12NBAIO_FormatE,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android16Format_from_SR_CEjj14audio_format_t,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android16SortedVectorImpl3addEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android16SortedVectorImpl6removeEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android16SortedVectorImplC2Emj,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android16SortedVectorImplD2Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android16SortedVectorImplaSERKS0_,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android16recordingAllowedERKNS_7content22AttributionSourceStateE14audio_source_t,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android17Format_sampleRateERKNS_12NBAIO_FormatE,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android18AudioStreamOutSinkC1ENS_2spINS_21StreamOutHalInterfaceEEE,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android18audio_track_cblk_tC1Ev,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android19AudioDeviceTypeAddr10setAddressERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android19AudioDeviceTypeAddr5resetEv,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android19AudioDeviceTypeAddrC1E15audio_devices_tRKNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEE,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android19AudioStreamInSourceC1ENS_2spINS_20StreamInHalInterfaceEEE,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android19Format_channelCountERKNS_12NBAIO_FormatE,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android19dumpMemoryAddressesEm,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android19getAudioDeviceTypesERKNSt3__16vectorINS_19AudioDeviceTypeAddrENS0_9allocatorIS2_EEEE,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android20DeviceDescriptorBase10setAddressERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android20DeviceDescriptorBaseC1E15audio_devices_t,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android20PermissionController17getPackagesForUidEjRNS_6VectorINS_8String16EEE,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android20PermissionControllerC1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android21AudioTrackServerProxy15getPlaybackRateEv,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android21AudioTrackServerProxy16setStreamEndDoneEv,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android21RecordBufferConverter5resetEv,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android21RecordBufferConverter7convertEPvPNS_19AudioBufferProviderEm,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android21RecordBufferConverterC1E20audio_channel_mask_t14audio_format_tjS1_S2_j,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android21RecordBufferConverterD1Ev,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android21captureHotwordAllowedERKNS_7content22AttributionSourceStateE,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android21defaultServiceManagerEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android23sp_report_stack_pointerEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android25AudioFlingerServerAdapterC1ERKNS_2spINS0_8DelegateEEE,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android25SourceAudioBufferProviderC1ERKNS_2spINS_12NBAIO_SourceEEE,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android25aidl2legacy_int32_t_pid_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android25aidl2legacy_int32_t_uid_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android25legacy2aidl_pid_t_int32_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android25legacy2aidl_uid_t_int32_tEj,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android26DevicesFactoryHalInterface6createEv,libaudiohal.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android26EffectsFactoryHalInterface10isNullUuidEPK12audio_uuid_s,libaudiohal.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android26EffectsFactoryHalInterface6createEv,libaudiohal.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android26GetUnreachableMemoryStringEbm,libmemunreachable.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android27StaticAudioTrackServerProxyC1EPNS_18audio_track_cblk_tEPvmmj,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android27getAudioDeviceOutAllA2dpSetEv,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android27legacy2aidl_String16_stringERKNS_8String16E,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os13IPowerManager11asInterfaceERKNS_2spINS_7IBinderEEE,libpowermanager.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os17ExternalVibrationC1EiNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEERK18audio_attributes_tNS_2spINS0_28IExternalVibrationControllerEEE,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os18isValidHapticScaleENS0_11HapticScaleE,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os20ParcelFileDescriptorD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os24IExternalVibratorService11asInterfaceERKNS_2spINS_7IBinderEEE,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os28IExternalVibrationController10descriptorE,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os28IExternalVibrationControllerD0Ev,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os28IExternalVibrationControllerD1Ev,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os28IExternalVibrationControllerD2Ev,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os29BnExternalVibrationController10onTransactEjRKNS_6ParcelEPS2_j,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android2os29BnExternalVibrationControllerC2Ev,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android30deviceTypeAddrsFromDescriptorsERKNSt3__16vectorINS_2spINS_20DeviceDescriptorBaseEEENS0_9allocatorIS4_EEEE,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android32aidl2legacy_DeviceDescriptorBaseERKNS_5media9AudioPortE,libaudiofoundation.so,False,False,android::aidl2legacy_DeviceDescriptorBase(android::media::AudioPort const&)
system/lib64/libaudioflinger.so,64,_ZN7android32aidl2legacy_string_view_String16ENSt3__117basic_string_viewIcNS0_11char_traitsIcEEEE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android32modifyDefaultAudioEffectsAllowedERKNS_7content22AttributionSourceStateE,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media11AudioDeviceE,libaudiofoundation.so,False,False,android::aidl2legacy_AudioDeviceTypeAddress(android::media::AudioDevice const&)
system/lib64/libaudioflinger.so,64,_ZN7android35aidl2legacy_int32_t_audio_session_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android37aidl2legacy_int32_t_audio_io_handle_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android37legacy2aidl_audio_io_handle_t_int32_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media11AudioConfigE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioConfig_audio_config_t(android::media::AudioConfig const&)
system/lib64/libaudioflinger.so,64,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_config,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_config_t_AudioConfig(audio_config const&)
system/lib64/libaudioflinger.so,64,_ZN7android41aidl2legacy_int32_t_audio_module_handle_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android42aidl2legacy_AudioSourceType_audio_source_tENS_5media15AudioSourceTypeE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioSourceType_audio_source_t(android::media::AudioSourceType)
system/lib64/libaudioflinger.so,64,_ZN7android44aidl2legacy_int32_t_audio_input_flags_t_maskEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android44legacy2aidl_NullableIMemory_SharedFileRegionERKNS_2spINS_7IMemoryEEE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android45aidl2legacy_int32_t_audio_output_flags_t_maskEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android45legacy2aidl_audio_output_flags_t_int32_t_maskE20audio_output_flags_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android47legacy2aidl_AudioIoDescriptor_AudioIoDescriptorERKNS_2spINS_17AudioIoDescriptorEEE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android48aidl2legacy_EffectDescriptor_effect_descriptor_tERKNS_5media16EffectDescriptorE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android48legacy2aidl_effect_descriptor_t_EffectDescriptorERK19effect_descriptor_s,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android49legacy2aidl_AudioTimestamp_AudioTimestampInternalERKNS_14AudioTimestampE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android4PipeC1EmRKNS_12NBAIO_FormatEPv,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android51aidl2legacy_AudioPlaybackRate_audio_playback_rate_tERKNS_5media17AudioPlaybackRateE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioPlaybackRate_audio_playback_rate_t(android::media::AudioPlaybackRate const&)
system/lib64/libaudioflinger.so,64,_ZN7android51legacy2aidl_audio_playback_rate_t_AudioPlaybackRateERK19audio_playback_rate,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android52aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_tENS_5media17AudioDualMonoModeE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_t(android::media::AudioDualMonoMode)
system/lib64/libaudioflinger.so,64,_ZN7android52legacy2aidl_audio_dual_mono_mode_t_AudioDualMonoModeE22audio_dual_mono_mode_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android52legacy2aidl_audio_io_config_event_AudioIoConfigEventENS_21audio_io_config_eventE,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_io_config_event_AudioIoConfigEvent(android::audio_io_config_event)
system/lib64/libaudioflinger.so,64,_ZN7android5NBLog6Writer14logEventHistTsENS0_5EventEm,libnblog.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5NBLog6Writer3logENS0_5EventEPKvm,libnblog.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5NBLog6WriterC1ERKNS_2spINS_7IMemoryEEEm,libnblog.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5NBLog8Timeline10sharedSizeEm,libnblog.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5Proxy25setStartThresholdInFramesEj,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media11IAudioTrack10descriptorE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media11IAudioTrackD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media11IAudioTrackD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media11IAudioTrackD2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media12BnAudioTrack10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media12BnAudioTrackC2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media12IAudioRecord10descriptorE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media12IAudioRecordD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media12IAudioRecordD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media12IAudioRecordD2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media13BnAudioRecord10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media13BnAudioRecordC2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media17VolumeShaperState14readFromParcelEPKNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,av-types-aidl-cpp.so,False,False,android::media::MicrophoneInfoData::readFromParcel(android::Parcel const*)
system/lib64/libaudioflinger.so,64,_ZN7android5media21VolumeShaperOperation14readFromParcelEPKNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media25VolumeShaperConfiguration14readFromParcelEPKNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media32convertIMemoryToSharedFileRegionERKNS_2spINS_7IMemoryEEEPNS0_16SharedFileRegionE,libshmemcompat.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media7IEffect10descriptorE,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media7IEffectD0Ev,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media7IEffectD1Ev,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media7IEffectD2Ev,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media8BnEffect10onTransactEjRKNS_6ParcelEPS2_j,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android5media8BnEffectC2Ev,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Parcel10writeInt32Ei,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Parcel13writeString16ERKNS_8String16E,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Parcel13writeString16ERKNSt3__18optionalINS_8String16EEE,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Parcel16writeNoExceptionEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Parcel17writeStrongBinderERKNS_2spINS_7IBinderEEE,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Parcel19writeInterfaceTokenERKNS_8String16E,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Parcel9writeBoolEb,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6ParcelC1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6ParcelD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Thread10readyToRunEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Thread11requestExitEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Thread18requestExitAndWaitEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Thread3runEPKcim,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6Thread4joinEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6ThreadC2Eb,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6ThreadD0Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6ThreadD1Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6ThreadD2Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6binder6Status17fromExceptionCodeEiPKc,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6binder6Status24fromServiceSpecificErrorEiPKc,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android6binder6Status2okEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinder10onTransactEjRKNS_6ParcelEPS1_j,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinder10pingBinderEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinder11linkToDeathERKNS_2spINS_7IBinder14DeathRecipientEEEPvj,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinder11localBinderEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinder12attachObjectEPKvPvS3_PFvS2_S3_S3_E,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinder12detachObjectEPKv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinder13unlinkToDeathERKNS_2wpINS_7IBinder14DeathRecipientEEEPvjPS4_,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinder4dumpEiRKNS_6VectorINS_8String16EEE,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinder8transactEjRKNS_6ParcelEPS1_j,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinderC1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinderC2Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinderD0Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinderD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7BBinderD2Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7IBinder11localBinderEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7IBinder12remoteBinderEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7IBinder19queryLocalInterfaceERKNS_8String16E,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7IBinderD0Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7IBinderD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBase10onFirstRefEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBase10renameRefsEmRKNS_16ReferenceRenamerE,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBase11renameRefIdEPS0_PKvS3_,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBase12weakref_type16attemptIncStrongEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBase12weakref_type7decWeakEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBase12weakref_type7incWeakEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBase13onLastWeakRefEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBase15onLastStrongRefEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBase20onIncStrongAttemptedEjPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBaseC2Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7RefBaseD2Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String810lockBufferEm,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String812appendFormatEPKcz,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String812unlockBufferEm,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String85clearEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String85setToERKS0_,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String86appendEPKc,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String86appendERKS0_,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String86formatEPKcz,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String8C1EPKc,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String8C1ERKS0_,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String8C1Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android7String8D1Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android8MonoPipe12setAvgFramesEm,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android8MonoPipeC1EmRKNS_12NBAIO_FormatEb,libnbaio.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android8String16C1EPKc,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android8String16C1ERKS0_,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android8String16C1Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android8String16D1Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android8String16D2Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android8toStringERKNSt3__13setI15audio_devices_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,libaudiofoundation.so,False,False,"android::toString(std::__1::set<audio_devices_t, std::__1::less<audio_devices_t>, std::__1::allocator<audio_devices_t>> const&)"
system/lib64/libaudioflinger.so,64,_ZN7android9BpRefBase10onFirstRefEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android9BpRefBase15onLastStrongRefEPKv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android9BpRefBase20onIncStrongAttemptedEjPKv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android9BpRefBaseC2ERKNS_2spINS_7IBinderEEE,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android9BpRefBaseD0Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android9BpRefBaseD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android9BpRefBaseD2Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android9SingletonINS_15BatteryNotifierEE5sLockE,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android9SingletonINS_15BatteryNotifierEE9sInstanceE,libmediautils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZN7android9TimeCheck15setAudioHalPidsERKNSt3__16vectorIiNS1_9allocatorIiEEEE,libmediautils.so,False,False,"android::TimeCheck::setAudioHalPids(std::__1::vector<int, std::__1::allocator<int>> const&)"
system/lib64/libaudioflinger.so,64,_ZN7android9TimeCheck23setSystemReadyTimeoutMsEj,libmediautils.so,False,False,android::TimeCheck::setSystemReadyTimeoutMs(unsigned int)
system/lib64/libaudioflinger.so,64,_ZN7android9TimeCheckC1EPKc,libmediautils.so,False,False,android::TimeCheck::TimeCheck(char const*)
system/lib64/libaudioflinger.so,64,_ZN7android9TimeCheckD1Ev,libmediautils.so,False,False,android::TimeCheck::~TimeCheck()
system/lib64/libaudioflinger.so,64,_ZNK7android11audio_utils7Balance20computeStereoBalanceEfPfS2_,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android11audio_utils7Balance8toStringEv,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android13IAudioFlinger17CreateTrackOutput6toAidlEv,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android13IAudioFlinger18CreateRecordOutput6toAidlEv,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android14AudioMixerBase10trackNamesEv,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android14AudioMixerBase19getUnreleasedFramesEi,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android14AudioParameter12toStringImplEb,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android14AudioParameter3getERKNS_7String8ERS1_,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android14AudioParameter6getIntERKNS_7String8ERi,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android14IPCThreadState13getCallingPidEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android14IPCThreadState13getCallingUidEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android16SortedVectorImpl7indexOfEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android19AudioDeviceTypeAddr10getAddressEv,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android19AudioDeviceTypeAddr7addressEv,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android19AudioDeviceTypeAddrltERKS0_,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android20DeviceDescriptorBase8toStringEb,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android2os28IExternalVibrationController22getInterfaceDescriptorEv,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android5Proxy25getStartThresholdInFramesEv,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android5media11IAudioTrack22getInterfaceDescriptorEv,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android5media12IAudioRecord22getInterfaceDescriptorEv,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android5media17VolumeShaperState13writeToParcelEPNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,av-types-aidl-cpp.so,False,False,android::media::MicrophoneInfoData::writeToParcel(android::Parcel*) const
system/lib64/libaudioflinger.so,64,_ZNK7android5media21VolumeShaperOperation13writeToParcelEPNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android5media25VolumeShaperConfiguration13writeToParcelEPNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android5media7IEffect22getInterfaceDescriptorEv,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Parcel12readString16EPNS_8String16E,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Parcel12readString16EPNSt3__18optionalINS_8String16EEE,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Parcel12readString16Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Parcel14checkInterfaceEPNS_7IBinderE,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Parcel16readStrongBinderEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Parcel17readExceptionCodeEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Parcel8readBoolEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Parcel8readByteEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Parcel9readInt32Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Thread11exitPendingEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android6Thread6getTidEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7BBinder10findObjectEPKv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7BBinder13isBinderAliveEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7BBinder22getInterfaceDescriptorEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7IBinder13checkSubclassEPKv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7IMemory15unsecurePointerEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7IMemory4sizeEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7RefBase10createWeakEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7RefBase22incStrongRequireStrongEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7RefBase9decStrongEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7RefBase9incStrongEPKv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android7String86lengthEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNK7android8String164sizeEv,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNKSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE7compareEmmPKcm,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNKSt3__120__vector_base_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNKSt3__120__vector_base_commonILb1EE20__throw_out_of_rangeEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNKSt3__121__basic_string_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNKSt3__121__basic_string_commonILb1EE20__throw_out_of_rangeEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNKSt3__16locale9use_facetERNS0_2idE,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNKSt3__18ios_base6getlocEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt13exception_ptrC1ERKS_,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt13exception_ptrD1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__112__next_primeEm,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKc,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKcm,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6assignEPKc,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6insertEmPKc,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6resizeEmc,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE9push_backEc,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEC1ERKS5_,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEaSERKS5_,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_istreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_istreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEE5writeEPKcl,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEE6sentryC1ERS3_,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEE6sentryD1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEPKv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEd,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEf,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEi,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEj,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEl,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEm,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__114__shared_countD2Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__114basic_iostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__114basic_iostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__114basic_iostreamIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115__thread_structC1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115__thread_structD1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE4syncEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE5imbueERKNS_6localeE,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE5uflowEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6setbufEPcl,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6xsgetnEPcl,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6xsputnEPKcl,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE9showmanycEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEEC2Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__117__assoc_sub_state10__sub_waitERNS_11unique_lockINS_5mutexEEE,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__117__assoc_sub_state4waitEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__118condition_variable10notify_allEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__118condition_variable10notify_oneEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__118condition_variable15__do_timed_waitERNS_11unique_lockINS_5mutexEEENS_6chrono10time_pointINS5_12system_clockENS5_8durationIxNS_5ratioILl1ELl1000000000EEEEEEE,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__118condition_variable4waitERNS_11unique_lockINS_5mutexEEE,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__118condition_variableD1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__119__thread_local_dataEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__120__throw_system_errorEiPKc,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__15ctypeIcE2idE,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__15mutex4lockEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__15mutex6unlockEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__15mutexD1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__16chrono12steady_clock3nowEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__16chrono12system_clock3nowEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__16localeD1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__16thread6detachEv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__16threadD1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__18ios_base4initEPv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__18ios_base5clearEj,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__19basic_iosIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__19to_stringEf,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZNSt3__19to_stringEi,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZSt17rethrow_exceptionSt13exception_ptr,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android10AudioMixerE,libaudioprocessing.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android14AudioParameterE,libmedia_helper.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android19AudioDeviceTypeAddrE,libaudiofoundation.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android21AudioTrackClientProxyE,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android21AudioTrackServerProxyE,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android22AudioRecordServerProxyE,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android2os10WorkSourceE,libpowermanager.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android2os20ParcelFileDescriptorE,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5NBLog6WriterE,libnblog.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media10AudioPatchE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPatch
system/lib64/libaudioflinger.so,64,_ZTVN7android5media16EffectDescriptorE,audioclient-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media16SharedFileRegionE,libaudioclient.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media17AudioIoDescriptorE,audioclient-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media17AudioVibratorInfoE,audioclient-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media17VolumeShaperStateE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media18InterpolatorConfigE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media18MicrophoneInfoDataE,av-types-aidl-cpp.so,False,False,vtable for android::media::MicrophoneInfoData
system/lib64/libaudioflinger.so,64,_ZTVN7android5media19CreateTrackResponseE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media20CreateRecordResponseE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media21VolumeShaperOperationE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media25VolumeShaperConfigurationE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVN7android5media9AudioUuidE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioUuid
system/lib64/libaudioflinger.so,64,_ZTVN7android7content22AttributionSourceStateE,libpermission.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTVNSt3__117__assoc_sub_stateE,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZThn16_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZThn16_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZThn8_N7android2os29BnExternalVibrationController10onTransactEjRKNS_6ParcelEPS2_j,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZThn8_N7android5media12BnAudioTrack10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZThn8_N7android5media13BnAudioRecord10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZThn8_N7android5media8BnEffect10onTransactEjRKNS_6ParcelEPS2_j,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android10IInterfaceD0Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android10IInterfaceD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android2os28IExternalVibrationControllerD0Ev,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android2os28IExternalVibrationControllerD1Ev,libvibrator.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android5media11IAudioTrackD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android5media11IAudioTrackD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android5media12IAudioRecordD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android5media12IAudioRecordD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android5media7IEffectD0Ev,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android5media7IEffectD1Ev,effect-aidl-cpp.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android6ThreadD0Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android6ThreadD1Ev,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android7BBinderD0Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android7BBinderD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android7IBinderD0Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android7IBinderD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android9BpRefBaseD0Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_N7android9BpRefBaseD1Ev,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_NSt3__113basic_istreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_NSt3__113basic_istreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_NSt3__113basic_ostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_NSt3__113basic_ostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n24_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n32_N7android9BpRefBase10onFirstRefEv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n40_N7android9BpRefBase15onLastStrongRefEPKv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZTv0_n48_N7android9BpRefBase20onIncStrongAttemptedEjPKv,libbinder.so,True,True,
system/lib64/libaudioflinger.so,64,_ZdaPv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_ZdlPv,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_Znam,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,_Znwm,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,__android_log_assert,liblog.so,True,True,
system/lib64/libaudioflinger.so,64,__android_log_error_write,liblog.so,True,True,
system/lib64/libaudioflinger.so,64,__android_log_print,liblog.so,True,True,
system/lib64/libaudioflinger.so,64,__cfi_slowpath,libdl.so,True,True,
system/lib64/libaudioflinger.so,64,__cxa_atexit,libc.so,True,True,
system/lib64/libaudioflinger.so,64,__cxa_finalize,libc.so,True,True,
system/lib64/libaudioflinger.so,64,__cxa_guard_acquire,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,__cxa_guard_release,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,__cxa_pure_virtual,libc++.so,True,True,
system/lib64/libaudioflinger.so,64,__errno,libc.so,True,True,
system/lib64/libaudioflinger.so,64,__stack_chk_fail,libc.so,True,True,
system/lib64/libaudioflinger.so,64,__strlcpy_chk,libc.so,True,True,
system/lib64/libaudioflinger.so,64,__strlen_chk,libc.so,True,True,
system/lib64/libaudioflinger.so,64,__strncpy_chk2,libc.so,True,True,
system/lib64/libaudioflinger.so,64,__vsnprintf_chk,libc.so,True,True,
system/lib64/libaudioflinger.so,64,__write_chk,libc.so,True,True,
system/lib64/libaudioflinger.so,64,abort,libc.so,True,True,
system/lib64/libaudioflinger.so,64,accumulate_float,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,adjust_channels,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,adjust_channels_non_destructive,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,adjust_selected_channels,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,atoi,libc.so,True,True,
system/lib64/libaudioflinger.so,64,atrace_begin_body,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,atrace_end_body,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,atrace_get_enabled_tags,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,atrace_int_body,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,calloc,libc.so,True,True,
system/lib64/libaudioflinger.so,64,clock_gettime,libc.so,True,True,
system/lib64/libaudioflinger.so,64,close,libc.so,True,True,
system/lib64/libaudioflinger.so,64,dprintf,libc.so,True,True,
system/lib64/libaudioflinger.so,64,fclose,libc.so,True,True,
system/lib64/libaudioflinger.so,64,float_from_gain,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,free,libc.so,True,True,
system/lib64/libaudioflinger.so,64,gain_from_float,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,getpid,libc.so,True,True,
system/lib64/libaudioflinger.so,64,gettid,libc.so,True,True,
system/lib64/libaudioflinger.so,64,localtime_r,libc.so,True,True,
system/lib64/libaudioflinger.so,64,log10f,libm.so,True,True,
system/lib64/libaudioflinger.so,64,malloc,libc.so,True,True,
system/lib64/libaudioflinger.so,64,memchr,libc.so,True,True,
system/lib64/libaudioflinger.so,64,memcmp,libc.so,True,True,
system/lib64/libaudioflinger.so,64,memcpy,libc.so,True,True,
system/lib64/libaudioflinger.so,64,memcpy_by_audio_format,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,memcpy_to_float_from_i16,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,memcpy_to_i16_from_float,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,memmove,libc.so,True,True,
system/lib64/libaudioflinger.so,64,memset,libc.so,True,True,
system/lib64/libaudioflinger.so,64,mono_blend,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,multiuser_get_app_id,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,nanosleep,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pipe2,libc.so,True,True,
system/lib64/libaudioflinger.so,64,poll,libc.so,True,True,
system/lib64/libaudioflinger.so,64,posix_memalign,libc.so,True,True,
system/lib64/libaudioflinger.so,64,powf,libm.so,True,True,
system/lib64/libaudioflinger.so,64,property_get,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,property_get_bool,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,property_get_int32,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,property_get_int64,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,property_set,libcutils.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_cond_broadcast,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_cond_destroy,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_cond_init,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_cond_signal,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_cond_timedwait,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_cond_wait,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_condattr_destroy,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_condattr_init,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_condattr_setclock,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_create,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_getspecific,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_key_create,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_key_delete,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_mutex_destroy,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_mutex_init,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_mutex_lock,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_mutex_timedlock,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_mutex_trylock,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_mutex_unlock,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_mutexattr_destroy,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_mutexattr_init,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_mutexattr_setpshared,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_once,libc.so,True,True,
system/lib64/libaudioflinger.so,64,pthread_setspecific,libc.so,True,True,
system/lib64/libaudioflinger.so,64,qsort,libc.so,True,True,
system/lib64/libaudioflinger.so,64,read,libc.so,True,True,
system/lib64/libaudioflinger.so,64,realloc,libc.so,True,True,
system/lib64/libaudioflinger.so,64,roundup,libaudioutils.so,True,True,
system/lib64/libaudioflinger.so,64,sched_getscheduler,libc.so,True,True,
system/lib64/libaudioflinger.so,64,sched_yield,libc.so,True,True,
system/lib64/libaudioflinger.so,64,sleep,libc.so,True,True,
system/lib64/libaudioflinger.so,64,sscanf,libc.so,True,True,
system/lib64/libaudioflinger.so,64,strcmp,libc.so,True,True,
system/lib64/libaudioflinger.so,64,strcpy,libc.so,True,True,
system/lib64/libaudioflinger.so,64,strdup,libc.so,True,True,
system/lib64/libaudioflinger.so,64,strerror,libc.so,True,True,
system/lib64/libaudioflinger.so,64,strlcpy,libc.so,True,True,
system/lib64/libaudioflinger.so,64,strlen,libc.so,True,True,
system/lib64/libaudioflinger.so,64,strncmp,libc.so,True,True,
system/lib64/libaudioflinger.so,64,strtoul,libc.so,True,True,
system/lib64/libaudioflinger.so,64,strzcmp16,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,syscall,libc.so,True,True,
system/lib64/libaudioflinger.so,64,systemTime,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,toMillisecondTimeoutDelay,libutils.so,True,True,
system/lib64/libaudioflinger.so,64,usleep,libc.so,True,True,
system/lib64/libaudioflinger.so,64,vsnprintf,libc.so,True,True,
system/lib64/libaudioflinger.so,64,write,libc.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10IInterface8asBinderERKNS_2spIS0_EE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10IInterfaceC2Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10IInterfaceD0Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10IInterfaceD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10IInterfaceD2Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10VectorImpl13finish_vectorEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10VectorImpl13removeItemsAtEmm,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10VectorImpl3addEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10VectorImpl5clearEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10VectorImplC2Emj,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android10VectorImplD2Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android12MemoryDealerC1EmPKcj,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android12ProcessState15startThreadPoolEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android12ProcessState4selfEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android12mediametrics4Item10selfrecordEv,libmediametrics.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android12mediametrics4ItemD1Ev,libmediametrics.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android12mediametrics8BaseItem12submitBufferEPKcm,libmediametrics.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android13IAudioManager11asInterfaceERKNS_2spINS_7IBinderEEE,libaudiomanager.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14AudioParameter12keyProgramIdE,libmedia_helper.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14AudioParameter15keySamplingRateE,libmedia_helper.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14AudioParameter17keyPresentationIdE,libmedia_helper.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14AudioParameter18valueListSeparatorE,libmedia_helper.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14AudioParameter6addIntERKNS_7String8Ei,libmedia_helper.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14AudioParameter9keyFormatE,libmedia_helper.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14AudioParameterD1Ev,libmedia_helper.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14IPCThreadState13flushCommandsEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14IPCThreadState20clearCallingIdentityEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14IPCThreadState22restoreCallingIdentityEl,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14IPCThreadState4selfEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android14sp_report_raceEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android16SortedVectorImpl3addEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android16SortedVectorImpl6removeEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android16SortedVectorImplC2Emj,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android16SortedVectorImplD2Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android20AudioProductStrategy17attributesMatchesE18audio_attributes_tS1_,libaudiopolicy.so,False,False,"android::AudioProductStrategy::attributesMatches(audio_attributes_t, audio_attributes_t)"
system/lib64/libaudioclient.so,64,_ZN7android20legacy2aidl_AudioMixERKNS_8AudioMixE,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android21defaultServiceManagerEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android23sp_report_stack_pointerEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android25aidl2legacy_int32_t_pid_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android25aidl2legacy_int32_t_uid_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android25legacy2aidl_pid_t_int32_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android25legacy2aidl_uid_t_int32_tEj,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android26legacy2aidl_String8_stringERKNS_7String8E,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android27legacy2aidl_String16_stringERKNS_8String16E,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android28aidl2legacy_AudioVolumeGroupERKNS_5media16AudioVolumeGroupE,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android2os20ParcelFileDescriptorC1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android2os20ParcelFileDescriptorD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android31aidl2legacy_string_view_String8ENSt3__117basic_string_viewIcNS0_11char_traitsIcEEEE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android32aidl2legacy_AudioProductStrategyERKNS_5media20AudioProductStrategyE,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media11AudioDeviceE,libaudiofoundation.so,False,False,android::aidl2legacy_AudioDeviceTypeAddress(android::media::AudioDevice const&)
system/lib64/libaudioclient.so,64,_ZN7android34aidl2legacy_AudioMode_audio_mode_tENS_5media9AudioModeE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioMode_audio_mode_t(android::media::AudioMode)
system/lib64/libaudioclient.so,64,_ZN7android34aidl2legacy_AudioPatch_audio_patchERKNS_5media10AudioPatchE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioPatch_audio_patch(android::media::AudioPatch const&)
system/lib64/libaudioclient.so,64,_ZN7android34aidl2legacy_AudioUuid_audio_uuid_tERKNS_5media9AudioUuidE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioUuid_audio_uuid_t(android::media::AudioUuid const&)
system/lib64/libaudioclient.so,64,_ZN7android34aidl2legacy_int32_t_volume_group_tEi,"libaudioclient_aidl_conversion.so, libaudiopolicy.so",True,True,
system/lib64/libaudioclient.so,64,_ZN7android34legacy2aidl_AudioDeviceTypeAddressERKNS_19AudioDeviceTypeAddrE,libaudiofoundation.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android34legacy2aidl_audio_mode_t_AudioModeE12audio_mode_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android34legacy2aidl_audio_patch_AudioPatchERK11audio_patch,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_patch_AudioPatch(audio_patch const&)
system/lib64/libaudioclient.so,64,_ZN7android34legacy2aidl_audio_uuid_t_AudioUuidERK12audio_uuid_s,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android35aidl2legacy_AudioClient_AudioClientERKNS_5media11AudioClientE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android35aidl2legacy_AudioPort_audio_port_v7ERKNS_5media9AudioPortE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioPort_audio_port_v7(android::media::AudioPort const&)
system/lib64/libaudioclient.so,64,_ZN7android35aidl2legacy_int32_t_audio_devices_tEi,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_int32_t_audio_devices_t(int)
system/lib64/libaudioclient.so,64,_ZN7android35aidl2legacy_int32_t_audio_hw_sync_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android35aidl2legacy_int32_t_audio_session_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android35legacy2aidl_AudioClient_AudioClientERKNS_11AudioClientE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android35legacy2aidl_audio_devices_t_int32_tE15audio_devices_t,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_devices_t_int32_t(audio_devices_t)
system/lib64/libaudioclient.so,64,_ZN7android35legacy2aidl_audio_hw_sync_t_int32_tEj,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android35legacy2aidl_audio_port_v7_AudioPortERK13audio_port_v7,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_port_v7_AudioPort(audio_port_v7 const&)
system/lib64/libaudioclient.so,64,_ZN7android35legacy2aidl_audio_session_t_int32_tE15audio_session_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android36legacy2aidl_audio_usage_t_AudioUsageE13audio_usage_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android36legacy2aidl_device_role_t_DeviceRoleE13device_role_t,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android37aidl2legacy_int32_t_audio_io_handle_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android37aidl2legacy_int32_t_audio_unique_id_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android37legacy2aidl_audio_io_handle_t_int32_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android37legacy2aidl_audio_unique_id_t_int32_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media11AudioConfigE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioConfig_audio_config_t(android::media::AudioConfig const&)
system/lib64/libaudioclient.so,64,_ZN7android38aidl2legacy_AudioFormat_audio_format_tENS_5media5audio6common11AudioFormatE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioFormat_audio_format_t(android::media::audio::common::AudioFormat)
system/lib64/libaudioclient.so,64,_ZN7android38aidl2legacy_int32_t_product_strategy_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_config,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_config_t_AudioConfig(audio_config const&)
system/lib64/libaudioclient.so,64,_ZN7android38legacy2aidl_audio_format_t_AudioFormatE14audio_format_t,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_format_t_AudioFormat(audio_format_t)
system/lib64/libaudioclient.so,64,_ZN7android38legacy2aidl_product_strategy_t_int32_tENS_18product_strategy_tE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android39aidl2legacy_int32_t_audio_port_handle_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android39legacy2aidl_audio_port_handle_t_int32_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android40aidl2legacy_int32_t_audio_channel_mask_tEi,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_int32_t_audio_channel_mask_t(int)
system/lib64/libaudioclient.so,64,_ZN7android40aidl2legacy_int32_t_audio_patch_handle_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android40legacy2aidl_audio_channel_mask_t_int32_tE20audio_channel_mask_t,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_channel_mask_t_int32_t(audio_channel_mask_t)
system/lib64/libaudioclient.so,64,_ZN7android40legacy2aidl_audio_patch_handle_t_int32_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android41aidl2legacy_int32_t_audio_module_handle_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android41legacy2aidl_audio_module_handle_t_int32_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android42aidl2legacy_AudioSourceType_audio_source_tENS_5media15AudioSourceTypeE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioSourceType_audio_source_t(android::media::AudioSourceType)
system/lib64/libaudioclient.so,64,_ZN7android42legacy2aidl_audio_source_t_AudioSourceTypeE14audio_source_t,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_source_t_AudioSourceType(audio_source_t)
system/lib64/libaudioclient.so,64,_ZN7android43legacy2aidl_audio_flags_mask_t_int32_t_maskE18audio_flags_mask_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android43legacy2aidl_audio_port_role_t_AudioPortRoleE17audio_port_role_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android43legacy2aidl_audio_port_type_t_AudioPortTypeE17audio_port_type_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android44aidl2legacy_NullableSharedFileRegion_IMemoryERKNSt3__18optionalINS_5media16SharedFileRegionEEE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android44aidl2legacy_int32_t_audio_input_flags_t_maskEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android44legacy2aidl_NullableIMemory_SharedFileRegionERKNS_2spINS_7IMemoryEEE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android44legacy2aidl_audio_input_flags_t_int32_t_maskE19audio_input_flags_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android45aidl2legacy_AudioPortConfig_audio_port_configERKNS_5media15AudioPortConfigE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioPortConfig_audio_port_config(android::media::AudioPortConfig const&)
system/lib64/libaudioclient.so,64,_ZN7android45aidl2legacy_int32_t_audio_output_flags_t_maskEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android45legacy2aidl_AudioAttributes_AudioAttributesExERKNS_15AudioAttributesE,libaudiopolicy.so,False,False,android::legacy2aidl_AudioAttributes_AudioAttributesEx(android::AudioAttributes const&)
system/lib64/libaudioclient.so,64,_ZN7android45legacy2aidl_audio_output_flags_t_int32_t_maskE20audio_output_flags_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android45legacy2aidl_audio_port_config_AudioPortConfigERK17audio_port_config,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_port_config_AudioPortConfig(audio_port_config const&)
system/lib64/libaudioclient.so,64,_ZN7android47aidl2legacy_AudioConfigBase_audio_config_base_tERKNS_5media15AudioConfigBaseE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioConfigBase_audio_config_base_t(android::media::AudioConfigBase const&)
system/lib64/libaudioclient.so,64,_ZN7android47aidl2legacy_AudioIoDescriptor_AudioIoDescriptorERKNS_5media17AudioIoDescriptorE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android47aidl2legacy_AudioStreamType_audio_stream_type_tENS_5media15AudioStreamTypeE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioStreamType_audio_stream_type_t(android::media::AudioStreamType)
system/lib64/libaudioclient.so,64,_ZN7android47legacy2aidl_audio_config_base_t_AudioConfigBaseERK17audio_config_base,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_config_base_t_AudioConfigBase(audio_config_base const&)
system/lib64/libaudioclient.so,64,_ZN7android47legacy2aidl_audio_stream_type_t_AudioStreamTypeE19audio_stream_type_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android48aidl2legacy_EffectDescriptor_effect_descriptor_tERKNS_5media16EffectDescriptorE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android48legacy2aidl_effect_descriptor_t_EffectDescriptorERK19effect_descriptor_s,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android49aidl2legacy_AudioOffloadMode_audio_offload_mode_tENS_5media16AudioOffloadModeE,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android49aidl2legacy_AudioTimestampInternal_AudioTimestampERKNS_5media22AudioTimestampInternalE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android49legacy2aidl_audio_offload_info_t_AudioOffloadInfoERK20audio_offload_info_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android50aidl2legacy_AudioUniqueIdUse_audio_unique_id_use_tENS_5media16AudioUniqueIdUseE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android50legacy2aidl_audio_unique_id_use_t_AudioUniqueIdUseE21audio_unique_id_use_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android51aidl2legacy_AudioPlaybackRate_audio_playback_rate_tERKNS_5media17AudioPlaybackRateE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioPlaybackRate_audio_playback_rate_t(android::media::AudioPlaybackRate const&)
system/lib64/libaudioclient.so,64,_ZN7android51legacy2aidl_audio_playback_rate_t_AudioPlaybackRateERK19audio_playback_rate,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android52aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_tENS_5media17AudioDualMonoModeE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_t(android::media::AudioDualMonoMode)
system/lib64/libaudioclient.so,64,_ZN7android52aidl2legacy_AudioIoConfigEvent_audio_io_config_eventENS_5media18AudioIoConfigEventE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioIoConfigEvent_audio_io_config_event(android::media::AudioIoConfigEvent)
system/lib64/libaudioclient.so,64,_ZN7android52legacy2aidl_audio_dual_mono_mode_t_AudioDualMonoModeE22audio_dual_mono_mode_t,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android54aidl2legacy_AudioAttributesInternal_audio_attributes_tERKNS_5media23AudioAttributesInternalE,libaudioclient_aidl_conversion.so,False,False,android::aidl2legacy_AudioAttributesInternal_audio_attributes_t(android::media::AudioAttributesInternal const&)
system/lib64/libaudioclient.so,64,_ZN7android54legacy2aidl_audio_attributes_t_AudioAttributesInternalERK18audio_attributes_t,libaudioclient_aidl_conversion.so,False,False,android::legacy2aidl_audio_attributes_t_AudioAttributesInternal(audio_attributes_t const&)
system/lib64/libaudioclient.so,64,_ZN7android56legacy2aidl_audio_policy_force_use_t_AudioPolicyForceUseE24audio_policy_force_use_t,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android59aidl2legacy_AudioPolicyDeviceState_audio_policy_dev_state_tENS_5media22AudioPolicyDeviceStateE,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android59legacy2aidl_audio_policy_dev_state_t_AudioPolicyDeviceStateE24audio_policy_dev_state_t,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media17VolumeShaperState14readFromParcelEPKNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,av-types-aidl-cpp.so,False,False,android::media::MicrophoneInfoData::readFromParcel(android::Parcel const*)
system/lib64/libaudioclient.so,64,_ZN7android5media19IAudioFlingerClient10descriptorE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media19IAudioFlingerClientD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media19IAudioFlingerClientD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media19IAudioFlingerClientD2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media19IAudioPolicyService11asInterfaceERKNS_2spINS_7IBinderEEE,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media19IAudioTrackCallback10descriptorE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media19IAudioTrackCallbackD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media19IAudioTrackCallbackD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media19IAudioTrackCallbackD2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media20BnAudioFlingerClient10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media20BnAudioFlingerClientC2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media20BnAudioTrackCallback10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media20BnAudioTrackCallbackC2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media20IAudioFlingerService10descriptorE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media20IAudioFlingerService11asInterfaceERKNS_2spINS_7IBinderEEE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media20IAudioFlingerServiceD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media20IAudioFlingerServiceD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media20IAudioFlingerServiceD2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media21BnAudioFlingerService10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media21BnAudioFlingerServiceC2Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media21ICaptureStateListener10descriptorE,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media21ICaptureStateListenerD0Ev,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media21ICaptureStateListenerD1Ev,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media21ICaptureStateListenerD2Ev,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media21VolumeShaperOperation14readFromParcelEPKNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media22BnCaptureStateListener10onTransactEjRKNS_6ParcelEPS2_j,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media22BnCaptureStateListenerC2Ev,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media25IAudioPolicyServiceClient10descriptorE,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media25IAudioPolicyServiceClientD0Ev,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media25IAudioPolicyServiceClientD1Ev,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media25IAudioPolicyServiceClientD2Ev,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media25VolumeShaperConfiguration14readFromParcelEPKNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media26BnAudioPolicyServiceClient10onTransactEjRKNS_6ParcelEPS2_j,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media26BnAudioPolicyServiceClientC2Ev,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android5media32convertSharedFileRegionToIMemoryERKNS0_16SharedFileRegionEPNS_2spINS_7IMemoryEEE,libshmemcompat.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android61aidl2legacy_AudioPolicyForcedConfig_audio_policy_forced_cfg_tENS_5media23AudioPolicyForcedConfigE,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android61legacy2aidl_audio_policy_forced_cfg_t_AudioPolicyForcedConfigE25audio_policy_forced_cfg_t,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android65aidl2legacy_TrackSecondaryOutputInfo_TrackSecondaryOutputInfoPairERKNS_5media24TrackSecondaryOutputInfoE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android65legacy2aidl_TrackSecondaryOutputInfoPair_TrackSecondaryOutputInfoERKNSt3__14pairIiNS0_6vectorIiNS0_9allocatorIiEEEEEE,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Parcel10writeFloatEf,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Parcel10writeInt32Ei,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Parcel10writeInt64El,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Parcel13markForBinderERKNS_2spINS_7IBinderEEE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Parcel15writeByteVectorERKNSt3__16vectorIhNS1_9allocatorIhEEEE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Parcel15writeParcelableERKNS_10ParcelableE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Parcel19writeInterfaceTokenERKNS_8String16E,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Parcel9writeBoolEb,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6ParcelC1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6ParcelD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Thread10readyToRunEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Thread11requestExitEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Thread18requestExitAndWaitEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6Thread3runEPKcim,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6ThreadC2Eb,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6ThreadD0Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6ThreadD1Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6ThreadD2Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6binder6Status11fromStatusTEi,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6binder6Status14setFromStatusTEi,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6binder6Status17fromExceptionCodeEi,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6binder6Status17fromExceptionCodeEiPKc,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6binder6Status24fromServiceSpecificErrorEiPKc,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android6binder6Status2okEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinder10onTransactEjRKNS_6ParcelEPS1_j,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinder10pingBinderEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinder11linkToDeathERKNS_2spINS_7IBinder14DeathRecipientEEEPvj,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinder11localBinderEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinder12attachObjectEPKvPvS3_PFvS2_S3_S3_E,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinder12detachObjectEPKv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinder13unlinkToDeathERKNS_2wpINS_7IBinder14DeathRecipientEEEPvjPS4_,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinder4dumpEiRKNS_6VectorINS_8String16EEE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinder8transactEjRKNS_6ParcelEPS1_j,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinderC1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinderC2Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinderD0Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinderD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7BBinderD2Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7IBinder11localBinderEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7IBinder12remoteBinderEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7IBinder19queryLocalInterfaceERKNS_8String16E,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7IBinderD0Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7IBinderD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBase10onFirstRefEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBase10renameRefsEmRKNS_16ReferenceRenamerE,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBase11renameRefIdEPS0_PKvS3_,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBase12weakref_type16attemptIncStrongEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBase12weakref_type7decWeakEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBase12weakref_type7incWeakEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBase13onLastWeakRefEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBase15onLastStrongRefEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBase20onIncStrongAttemptedEjPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBaseC2Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7RefBaseD2Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7String812appendFormatEPKcz,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7String85setToERKS0_,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7String86appendEPKc,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7String8C1EPKc,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7String8C1ERKNS_8String16E,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7String8C1ERKS0_,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7String8C1Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android7String8D1Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android8String16C1EPKc,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android8String16D1Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android8String16D2Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android8internal9Stability19markCompilationUnitEPNS_7IBinderE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android9BpRefBase10onFirstRefEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android9BpRefBase15onLastStrongRefEPKv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android9BpRefBase20onIncStrongAttemptedEjPKv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android9BpRefBaseC2ERKNS_2spINS_7IBinderEEE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android9BpRefBaseD0Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android9BpRefBaseD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZN7android9BpRefBaseD2Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android14AudioParameter12toStringImplEb,libmedia_helper.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android14IPCThreadState13getCallingPidEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android14IPCThreadState13getCallingUidEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android16SortedVectorImpl7indexOfEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android5media17VolumeShaperState13writeToParcelEPNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,av-types-aidl-cpp.so,False,False,android::media::MicrophoneInfoData::writeToParcel(android::Parcel*) const
system/lib64/libaudioclient.so,64,_ZNK7android5media19IAudioFlingerClient22getInterfaceDescriptorEv,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android5media19IAudioTrackCallback22getInterfaceDescriptorEv,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android5media20IAudioFlingerService22getInterfaceDescriptorEv,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android5media21ICaptureStateListener22getInterfaceDescriptorEv,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android5media21VolumeShaperOperation13writeToParcelEPNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android5media25IAudioPolicyServiceClient22getInterfaceDescriptorEv,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android5media25VolumeShaperConfiguration13writeToParcelEPNS_6ParcelE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel12dataPositionEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel14checkInterfaceEPNS_7IBinderE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel14readByteVectorEPNSt3__16vectorIhNS1_9allocatorIhEEEE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel14readParcelableEPNS_10ParcelableE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel15setDataPositionEm,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel8readBoolEPb,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel9readFloatEPf,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel9readInt32EPi,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel9readInt32Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Parcel9readInt64EPl,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Thread11exitPendingEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6Thread6getTidEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android6binder6Status13writeToParcelEPNS_6ParcelE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7BBinder10findObjectEPKv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7BBinder13isBinderAliveEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7BBinder22getInterfaceDescriptorEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7IBinder13checkSubclassEPKv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7IMemory15unsecurePointerEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7RefBase10createWeakEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7RefBase22incStrongRequireStrongEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7RefBase9decStrongEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7RefBase9incStrongEPKv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android7String86lengthEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZNK7android8String164sizeEv,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZNKSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE7compareEmmPKcm,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNKSt3__120__vector_base_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNKSt3__120__vector_base_commonILb1EE20__throw_out_of_rangeEv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNKSt3__121__basic_string_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNKSt3__16locale9use_facetERNS0_2idE,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNKSt3__18ios_base6getlocEv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__111this_thread9sleep_forERKNS_6chrono8durationIxNS_5ratioILl1ELl1000000000EEEEE,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__112__next_primeEm,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKc,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKcm,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6assignEPKc,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6resizeEmc,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE9push_backEc,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEC1ERKS5_,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEaSERKS5_,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__113basic_istreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__113basic_istreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEE6sentryC1ERS3_,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEE6sentryD1Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEf,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEi,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__114basic_iostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__114basic_iostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__114basic_iostreamIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE4syncEv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE5imbueERKNS_6localeE,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE5uflowEv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6setbufEPcl,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6xsgetnEPcl,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6xsputnEPKcl,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE9showmanycEv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEEC2Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__15ctypeIcE2idE,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__16chrono12steady_clock3nowEv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__16localeD1Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__18ios_base4initEPv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__18ios_base5clearEj,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__19basic_iosIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZNSt3__19to_stringEi,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android14AudioParameterE,libmedia_helper.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android15AudioAttributesE,libaudiopolicy.so,False,False,vtable for android::AudioAttributes
system/lib64/libaudioclient.so,64,_ZTVN7android16AudioVolumeGroupE,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android19AudioDeviceTypeAddrE,libaudiofoundation.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android20AudioProductStrategyE,libaudiopolicy.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android2os20ParcelFileDescriptorE,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media10AudioPatchE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPatch
system/lib64/libaudioclient.so,64,_ZTVN7android5media10CodecParamE,audioflinger-aidl-cpp.so,False,False,vtable for android::media::CodecParam
system/lib64/libaudioclient.so,64,_ZTVN7android5media11AudioClientE,audioclient-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media11AudioConfigE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioConfig
system/lib64/libaudioclient.so,64,_ZTVN7android5media11AudioDeviceE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioDevice
system/lib64/libaudioclient.so,64,_ZTVN7android5media12AudioIoFlagsE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioIoFlags
system/lib64/libaudioclient.so,64,_ZTVN7android5media12AudioPortExtE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortExt
system/lib64/libaudioclient.so,64,_ZTVN7android5media14RenderPositionE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media15AudioConfigBaseE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioConfigBase
system/lib64/libaudioclient.so,64,_ZTVN7android5media15AudioGainConfigE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioGainConfig
system/lib64/libaudioclient.so,64,_ZTVN7android5media15AudioPortConfigE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortConfig
system/lib64/libaudioclient.so,64,_ZTVN7android5media15AudioPortMixExtE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortMixExt
system/lib64/libaudioclient.so,64,_ZTVN7android5media16AudioOffloadInfoE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioOffloadInfo
system/lib64/libaudioclient.so,64,_ZTVN7android5media16EffectDescriptorE,audioclient-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media16RecordClientInfoE,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media17AudioAttributesExE,audiopolicy-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media17AudioPlaybackRateE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPlaybackRate
system/lib64/libaudioclient.so,64,_ZTVN7android5media17VolumeShaperStateE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media18AudioPortConfigExtE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortConfigExt
system/lib64/libaudioclient.so,64,_ZTVN7android5media18AudioPortDeviceExtE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortDeviceExt
system/lib64/libaudioclient.so,64,_ZTVN7android5media18CreateTrackRequestE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media18InterpolatorConfigE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media18MicrophoneInfoDataE,av-types-aidl-cpp.so,False,False,vtable for android::media::MicrophoneInfoData
system/lib64/libaudioclient.so,64,_ZTVN7android5media19AudioPortSessionExtE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortSessionExt
system/lib64/libaudioclient.so,64,_ZTVN7android5media19CreateEffectRequestE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media19CreateRecordRequestE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media19CreateTrackResponseE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media19SoundTriggerSessionE,audiopolicy-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media20CreateEffectResponseE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media20CreateRecordResponseE,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media21AudioPortConfigMixExtE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortConfigMixExt
system/lib64/libaudioclient.so,64,_ZTVN7android5media21VolumeShaperOperationE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media22AudioTimestampInternalE,audioclient-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media23AudioAttributesInternalE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioAttributesInternal
system/lib64/libaudioclient.so,64,_ZTVN7android5media23GetInputForAttrResponseE,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media24AudioPortConfigDeviceExtE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortConfigDeviceExt
system/lib64/libaudioclient.so,64,_ZTVN7android5media24GetOutputForAttrResponseE,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media24TrackSecondaryOutputInfoE,audioclient-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media25AudioPortConfigSessionExtE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortConfigSessionExt
system/lib64/libaudioclient.so,64,_ZTVN7android5media25VolumeShaperConfigurationE,av-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media28AudioPortConfigMixExtUseCaseE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPortConfigMixExtUseCase
system/lib64/libaudioclient.so,64,_ZTVN7android5media3IntE,audiopolicy-aidl-cpp.so,False,False,vtable for android::media::Int
system/lib64/libaudioclient.so,64,_ZTVN7android5media8AudioMixE,audiopolicy-types-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTVN7android5media9AudioPortE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioPort
system/lib64/libaudioclient.so,64,_ZTVN7android5media9AudioUuidE,audioclient-types-aidl-cpp.so,False,False,vtable for android::media::AudioUuid
system/lib64/libaudioclient.so,64,_ZTVN7android7content22AttributionSourceStateE,framework-permission-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZThn16_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZThn16_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZThn8_N7android5media20BnAudioFlingerClient10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZThn8_N7android5media20BnAudioTrackCallback10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZThn8_N7android5media21BnAudioFlingerService10onTransactEjRKNS_6ParcelEPS2_j,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZThn8_N7android5media22BnCaptureStateListener10onTransactEjRKNS_6ParcelEPS2_j,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZThn8_N7android5media26BnAudioPolicyServiceClient10onTransactEjRKNS_6ParcelEPS2_j,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android10IInterfaceD0Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android10IInterfaceD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media19IAudioFlingerClientD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media19IAudioFlingerClientD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media19IAudioTrackCallbackD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media19IAudioTrackCallbackD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media20IAudioFlingerServiceD0Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media20IAudioFlingerServiceD1Ev,audioflinger-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media21ICaptureStateListenerD0Ev,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media21ICaptureStateListenerD1Ev,capture_state_listener-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media25IAudioPolicyServiceClientD0Ev,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android5media25IAudioPolicyServiceClientD1Ev,audiopolicy-aidl-cpp.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android6ThreadD0Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android6ThreadD1Ev,libutils.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android7BBinderD0Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android7BBinderD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android7IBinderD0Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android7IBinderD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android9BpRefBaseD0Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_N7android9BpRefBaseD1Ev,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_NSt3__113basic_istreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_NSt3__113basic_istreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_NSt3__113basic_ostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_NSt3__113basic_ostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n24_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n32_N7android9BpRefBase10onFirstRefEv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n40_N7android9BpRefBase15onLastStrongRefEPKv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZTv0_n48_N7android9BpRefBase20onIncStrongAttemptedEjPKv,libbinder.so,True,True,
system/lib64/libaudioclient.so,64,_ZdaPv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_ZdlPv,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_Znam,libc++.so,True,True,
system/lib64/libaudioclient.so,64,_Znwm,libc++.so,True,True,
system/lib64/libaudioclient.so,64,__android_log_assert,liblog.so,True,True,
system/lib64/libaudioclient.so,64,__android_log_print,liblog.so,True,True,
system/lib64/libaudioclient.so,64,__cfi_slowpath,libdl.so,True,True,
system/lib64/libaudioclient.so,64,__cxa_atexit,libc.so,True,True,
system/lib64/libaudioclient.so,64,__cxa_finalize,libc.so,True,True,
system/lib64/libaudioclient.so,64,__cxa_pure_virtual,libc++.so,True,True,
system/lib64/libaudioclient.so,64,__errno,libc.so,True,True,
system/lib64/libaudioclient.so,64,__stack_chk_fail,libc.so,True,True,
system/lib64/libaudioclient.so,64,__strlen_chk,libc.so,True,True,
system/lib64/libaudioclient.so,64,__vsnprintf_chk,libc.so,True,True,
system/lib64/libaudioclient.so,64,__write_chk,libc.so,True,True,
system/lib64/libaudioclient.so,64,abort,libc.so,True,True,
system/lib64/libaudioclient.so,64,androidSetThreadPriority,libutils.so,True,True,
system/lib64/libaudioclient.so,64,atoi,libc.so,True,True,
system/lib64/libaudioclient.so,64,clock_gettime,libc.so,True,True,
system/lib64/libaudioclient.so,64,close,libc.so,True,True,
system/lib64/libaudioclient.so,64,dlerror,libdl.so,True,True,
system/lib64/libaudioclient.so,64,dlopen,libdl.so,True,True,
system/lib64/libaudioclient.so,64,dlsym,libdl.so,True,True,
system/lib64/libaudioclient.so,64,expf,libm.so,True,True,
system/lib64/libaudioclient.so,64,free,libc.so,True,True,
system/lib64/libaudioclient.so,64,gain_from_float,libaudioutils.so,True,True,
system/lib64/libaudioclient.so,64,get_sched_policy,libprocessgroup.so,True,True,
system/lib64/libaudioclient.so,64,getpid,libc.so,True,True,
system/lib64/libaudioclient.so,64,getpriority,libc.so,True,True,
system/lib64/libaudioclient.so,64,isnanf,libc.so,True,True,
system/lib64/libaudioclient.so,64,logf,libm.so,True,True,
system/lib64/libaudioclient.so,64,memcmp,libc.so,True,True,
system/lib64/libaudioclient.so,64,memcpy,libc.so,True,True,
system/lib64/libaudioclient.so,64,memmove,libc.so,True,True,
system/lib64/libaudioclient.so,64,memset,libc.so,True,True,
system/lib64/libaudioclient.so,64,powf,libm.so,True,True,
system/lib64/libaudioclient.so,64,property_get,libcutils.so,True,True,
system/lib64/libaudioclient.so,64,property_get_bool,libcutils.so,True,True,
system/lib64/libaudioclient.so,64,property_set,libcutils.so,True,True,
system/lib64/libaudioclient.so,64,pthread_cond_broadcast,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_cond_destroy,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_cond_init,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_cond_signal,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_cond_timedwait,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_cond_wait,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_condattr_destroy,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_condattr_init,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_condattr_setclock,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_mutex_destroy,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_mutex_init,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_mutex_lock,libc.so,True,True,
system/lib64/libaudioclient.so,64,pthread_mutex_unlock,libc.so,True,True,
system/lib64/libaudioclient.so,64,rand,libc.so,True,True,
system/lib64/libaudioclient.so,64,realloc,libc.so,True,True,
system/lib64/libaudioclient.so,64,roundup,libaudioutils.so,True,True,
system/lib64/libaudioclient.so,64,sched_getscheduler,libc.so,True,True,
system/lib64/libaudioclient.so,64,set_sched_policy,libprocessgroup.so,True,True,
system/lib64/libaudioclient.so,64,setpriority,libc.so,True,True,
system/lib64/libaudioclient.so,64,sincos,libm.so,True,True,
system/lib64/libaudioclient.so,64,sscanf,libc.so,True,True,
system/lib64/libaudioclient.so,64,strchr,libc.so,True,True,
system/lib64/libaudioclient.so,64,strcmp,libc.so,True,True,
system/lib64/libaudioclient.so,64,strcpy,libc.so,True,True,
system/lib64/libaudioclient.so,64,strerror,libc.so,True,True,
system/lib64/libaudioclient.so,64,strlen,libc.so,True,True,
system/lib64/libaudioclient.so,64,strstr,libc.so,True,True,
system/lib64/libaudioclient.so,64,strzcmp16,libutils.so,True,True,
system/lib64/libaudioclient.so,64,syscall,libc.so,True,True,
system/lib64/libaudioclient.so,64,systemTime,libutils.so,True,True,
system/lib64/libaudioclient.so,64,usleep,libc.so,True,True,
system/lib64/libaudioclient.so,64,vsnprintf,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImpl13editArrayImplEv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImpl13finish_vectorEv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImpl13removeItemsAtEmm,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImpl3addEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImpl4pushEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImpl5clearEv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImpl8insertAtEPKvmm,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImplC2ERKS0_,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImplC2Emj,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImplD2Ev,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android10VectorImplaSERKS0_,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android12AudioProfile11setChannelsERKNSt3__13setI20audio_channel_mask_tNS1_4lessIS3_EENS1_9allocatorIS3_EEEE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android12AudioProfile14setSampleRatesERKNSt3__13setIjNS1_4lessIjEENS1_9allocatorIjEEEE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android12AudioProfile17createFullDynamicE14audio_format_t,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android12AudioProfileC1E14audio_format_t20audio_channel_mask_tj,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android12AudioProfileC1E14audio_format_tRKNSt3__13setI20audio_channel_mask_tNS2_4lessIS4_EENS2_9allocatorIS4_EEEERKNS3_IjNS5_IjEENS7_IjEEEE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android13TypeConverterINS_13DefaultTraitsI12audio_mode_tEEE6mTableE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter10keyRoutingE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter13keyMonoOutputE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter15keyReconfigA2dpE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter16keyDeviceConnectE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter18valueListSeparatorE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter19keyDeviceDisconnectE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter24keyReconfigA2dpSupportedE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter25keyStreamSupportedFormatsE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter26keyStreamSupportedChannelsE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter31keyStreamSupportedSamplingRatesE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter3addERKNS_7String8ES3_,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter6addIntERKNS_7String8Ei,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter6addKeyERKNS_7String8E,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameter9keyFormatE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameterC1ERKNS_7String8E,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14AudioParameterD1Ev,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android14sp_report_raceEv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android15AudioPortConfig14readFromParcelEPKNS_6ParcelE,libaudiofoundation.so,False,False,android::AudioPortConfig::readFromParcel(android::Parcel const*)
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android15AudioPortConfig20applyAudioPortConfigEPK17audio_port_configPS1_,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android15dumpDeviceTypesERKNSt3__13setI15audio_devices_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android16SortedVectorImpl3addEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android16SortedVectorImpl5mergeERKS0_,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android16SortedVectorImpl6removeEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android16SortedVectorImplC2Emj,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android16SortedVectorImplD2Ev,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android16SortedVectorImplaSERKS0_,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android16formatFromStringERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEE14audio_format_t,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android17formatsFromStringERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEEPKc,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android18AudioProfileVector13clearProfilesEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android18AudioProfileVector3addERKNS_2spINS_12AudioProfileEEE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android19AudioDeviceTypeAddrC1E15audio_devices_tRKNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android20DeviceDescriptorBase10setAddressERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android20DeviceDescriptorBase14readFromParcelEPKNS_6ParcelE,libaudiofoundation.so,False,False,android::DeviceDescriptorBase::readFromParcel(android::Parcel const*)
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android20DeviceDescriptorBase21setEncapsulationModesEj,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android20DeviceDescriptorBase29setEncapsulationMetadataTypesEj,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android20DeviceDescriptorBaseC2ERKNS_19AudioDeviceTypeAddrE,libaudiofoundation.so,False,False,android::DeviceDescriptorBase::DeviceDescriptorBase(android::AudioDeviceTypeAddr const&)
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android21channelMaskFromStringERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android22channelMasksFromStringERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEEPKc,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android22getAudioDeviceInAllSetEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android22intersectAudioProfilesERKNS_18AudioProfileVectorES2_,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android23samplingRatesFromStringERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEEPKc,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android23sp_report_stack_pointerEv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android25aidl2legacy_int32_t_uid_tEi,libaudioclient_aidl_conversion.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android26getAudioDeviceOutAllScoSetEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android27getAudioDeviceOutAllA2dpSetEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android29dumpAudioDeviceTypeAddrVectorERKNSt3__16vectorINS_19AudioDeviceTypeAddrENS0_9allocatorIS2_EEEEb,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBase10onFirstRefEv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBase10renameRefsEmRKNS_16ReferenceRenamerE,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBase11renameRefIdEPS0_PKvS3_,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBase12weakref_type16attemptIncStrongEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBase12weakref_type7decWeakEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBase12weakref_type7incWeakEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBase13onLastWeakRefEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBase15onLastStrongRefEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBase20onIncStrongAttemptedEjPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBaseC2Ev,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7RefBaseD2Ev,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7String812appendFormatEPKcz,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7String85setToERKS0_,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7String86appendEPKc,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7String8C1EPKc,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7String8C1ERKS0_,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7String8C1Ev,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android7String8D1Ev,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android9AudioGain11checkConfigEPK17audio_gain_config,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android9AudioGain16getDefaultConfigEP17audio_gain_config,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android9AudioGainC1Eib,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android9AudioPort14readFromParcelEPKNS_6ParcelE,libaudiofoundation.so,False,False,android::AudioPort::readFromParcel(android::Parcel const*)
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android9AudioPort15importAudioPortERK13audio_port_v7,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZN7android9AudioPort15importAudioPortERKNS_2spIS0_EEb,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android14AudioParameter12toStringImplEb,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android14AudioParameter3getERKNS_7String8ERS1_,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android14AudioParameter6getIntERKNS_7String8ERi,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android15AudioPortConfig13writeToParcelEPNS_6ParcelE,libaudiofoundation.so,False,False,android::AudioPortConfig::writeToParcel(android::Parcel*) const
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android15AudioPortConfig17hasGainControllerEb,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android15AudioPortConfig17toAudioPortConfigEP17audio_port_configPKS1_,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android16SortedVectorImpl7indexOfEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android18AudioProfileVector16hasDynamicFormatEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android18AudioProfileVector17hasDynamicProfileEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android18AudioProfileVector17hasDynamicRateForE14audio_format_t,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android18AudioProfileVector19getSupportedFormatsEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android18AudioProfileVector20getFirstValidProfileEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android18AudioProfileVector21hasDynamicChannelsForE14audio_format_t,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android18AudioProfileVector23getFirstValidProfileForE14audio_format_t,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android19AudioDeviceTypeAddr10getAddressEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android19AudioDeviceTypeAddr6equalsERKS0_,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android19AudioDeviceTypeAddr7addressEv,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android20DeviceDescriptorBase11toAudioPortEP10audio_port,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android20DeviceDescriptorBase11toAudioPortEP13audio_port_v7,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android20DeviceDescriptorBase13writeToParcelEPNS_6ParcelE,libaudiofoundation.so,False,False,android::DeviceDescriptorBase::writeToParcel(android::Parcel*) const
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android20DeviceDescriptorBase17toAudioPortConfigEP17audio_port_configPKS1_,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android20DeviceDescriptorBase4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiiPKcb,libaudiofoundation.so,False,False,"android::DeviceDescriptorBase::dump(std::__1::basic_string<char, std::__1::char_traits<char>, std::__1::allocator<char>>*, int, int, char const*, bool) const"
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android20DeviceDescriptorBase8toStringEb,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android7RefBase10createWeakEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android7RefBase11getWeakRefsEv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android7RefBase9decStrongEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android7RefBase9incStrongEPKv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android7String84findEPKcm,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android7String86lengthEv,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android8AudioMix10hasUidRuleEbj,libaudiopolicy.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android8AudioMix13hasUserIdRuleEbi,libaudiopolicy.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android8AudioMix13setExcludeUidEj,libaudiopolicy.so,False,False,android::AudioMix::setExcludeUid(unsigned int) const
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android8AudioMix15hasMatchUidRuleEv,libaudiopolicy.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android8AudioMix16setExcludeUserIdEi,libaudiopolicy.so,False,False,android::AudioMix::setExcludeUserId(int) const
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android8AudioMix18hasMatchUserIdRuleEv,libaudiopolicy.so,False,False,android::AudioMix::hasMatchUserIdRule() const
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android8AudioMix26isDeviceAffinityCompatibleEv,libaudiopolicy.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android9AudioPort11toAudioPortEP10audio_port,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android9AudioPort11toAudioPortEP13audio_port_v7,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android9AudioPort13writeToParcelEPNS_6ParcelE,libaudiofoundation.so,False,False,android::AudioPort::writeToParcel(android::Parcel*) const
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNK7android9AudioPort4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEib,libaudiofoundation.so,False,False,"android::AudioPort::dump(std::__1::basic_string<char, std::__1::char_traits<char>, std::__1::allocator<char>>*, int, bool) const"
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNKSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE4findEcm,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNKSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE7compareEPKc,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNKSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE7compareEmmPKcm,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNKSt3__119__shared_weak_count13__get_deleterERKSt9type_info,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNKSt3__120__vector_base_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNKSt3__120__vector_base_commonILb1EE20__throw_out_of_rangeEv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNKSt3__121__basic_string_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNKSt3__16locale9use_facetERNS0_2idE,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNKSt3__18ios_base6getlocEv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112__next_primeEm,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKc,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKcm,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6assignEPKc,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6assignEPKcm,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6resizeEmc,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE9push_backEc,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEC1ERKS5_,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEC1ERKS5_mmRKS4_,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEaSERKS5_,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_istreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_istreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_istreamIcNS_11char_traitsIcEEErsERi,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_istreamIcNS_11char_traitsIcEEErsERj,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEE6sentryC1ERS3_,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEE6sentryD1Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEi,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__113basic_ostreamIcNS_11char_traitsIcEEElsEj,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__114basic_iostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__114basic_iostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__114basic_iostreamIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE4syncEv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE5imbueERKNS_6localeE,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE5uflowEv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6setbufEPcl,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6xsgetnEPcl,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE6xsputnEPKcl,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEE9showmanycEv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEEC2Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__115basic_streambufIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__119__shared_weak_count14__release_weakEv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__119__shared_weak_count4lockEv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__119__shared_weak_countD2Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__15ctypeIcE2idE,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__16localeD1Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__18ios_base4initEPv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__18ios_base5clearEj,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__19basic_iosIcNS_11char_traitsIcEEED2Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__19to_stringEi,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__19to_stringEj,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZNSt3__1plIcNS_11char_traitsIcEENS_9allocatorIcEEEENS_12basic_stringIT_T0_T1_EEPKS6_RKS9_,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTTN7android20DeviceDescriptorBaseE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTTN7android9AudioPortE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTVN7android10AudioGainsE,libaudiofoundation.so,False,False,vtable for android::AudioGains
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTVN7android14AudioParameterE,libmedia_helper.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTVN7android18AudioProfileVectorE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTVN7android19AudioDeviceTypeAddrE,libaudiofoundation.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZThn128_N7android20DeviceDescriptorBase14readFromParcelEPKNS_6ParcelE,libaudiofoundation.so,False,False,non-virtual thunk to android::DeviceDescriptorBase::readFromParcel(android::Parcel const*)
system/lib64/libaudiopolicymanagerdefault.so,64,_ZThn128_NK7android20DeviceDescriptorBase13writeToParcelEPNS_6ParcelE,libaudiofoundation.so,False,False,non-virtual thunk to android::DeviceDescriptorBase::writeToParcel(android::Parcel*) const
system/lib64/libaudiopolicymanagerdefault.so,64,_ZThn128_NK7android20DeviceDescriptorBase17toAudioPortConfigEP17audio_port_configPKS1_,libaudiofoundation.so,False,False,"non-virtual thunk to android::DeviceDescriptorBase::toAudioPortConfig(audio_port_config*, audio_port_config const*) const"
system/lib64/libaudiopolicymanagerdefault.so,64,_ZThn16_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZThn16_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTv0_n24_NSt3__113basic_istreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTv0_n24_NSt3__113basic_istreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTv0_n24_NSt3__113basic_ostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTv0_n24_NSt3__113basic_ostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTv0_n24_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED0Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTv0_n24_NSt3__114basic_iostreamIcNS_11char_traitsIcEEED1Ev,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTv0_n32_NK7android15AudioPortConfig13writeToParcelEPNS_6ParcelE,libaudiofoundation.so,False,False,virtual thunk to android::AudioPortConfig::writeToParcel(android::Parcel*) const
system/lib64/libaudiopolicymanagerdefault.so,64,_ZTv0_n40_N7android15AudioPortConfig14readFromParcelEPKNS_6ParcelE,libaudiofoundation.so,False,False,virtual thunk to android::AudioPortConfig::readFromParcel(android::Parcel const*)
system/lib64/libaudiopolicymanagerdefault.so,64,_ZdlPv,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,_Znwm,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__android_log_assert,liblog.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__android_log_print,liblog.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__cfi_slowpath,libdl.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__cxa_atexit,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__cxa_finalize,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__cxa_guard_acquire,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__cxa_guard_release,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__cxa_pure_virtual,libc++.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__stack_chk_fail,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__vsnprintf_chk,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,__write_chk,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,abort,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,access,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,dlclose,libdl.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,dlerror,libdl.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,dlopen,libdl.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,dlsym,libdl.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,expf,libm.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,free,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,memcmp,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,memcpy,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,memmove,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,memset,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,multiuser_get_user_id,libcutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,property_get,libcutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,property_get_bool,libcutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,property_get_int32,libcutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,property_set,libcutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,sscanf,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,strcmp,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,strdup,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,strlen,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,strncmp,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,strndup,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,strnlen,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,strtok,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,systemTime,libutils.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,usleep,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,vsnprintf,libc.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,xmlDocGetRootElement,libxml2.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,xmlFree,libxml2.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,xmlFreeDoc,libxml2.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,xmlGetProp,libxml2.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,xmlNodeListGetString,libxml2.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,xmlParseFile,libxml2.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,xmlStrcmp,libxml2.so,True,True,
system/lib64/libaudiopolicymanagerdefault.so,64,xmlXIncludeProcess,libxml2.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android10VectorImpl13finish_vectorEv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter10keyRoutingE,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter12keyProgramIdE,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter17keyPresentationIdE,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter26keyStreamSupportedChannelsE,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter30keyAdditionalOutputDeviceDelayE,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter31keyStreamSupportedSamplingRatesE,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter33keyMaxAdditionalOutputDeviceDelayE,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter3addERKNS_7String8ES3_,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter6addIntERKNS_7String8Ei,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameter9keyFormatE,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameterC1ERKNS_7String8E,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14AudioParameterD1Ev,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android14sp_report_raceEv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android15HalDeathHandler11getInstanceEv,libaudiohal_deathhandler.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android15requestPriorityEiiibb,libmediautils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android16SortedVectorImplC2Emj,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android16SortedVectorImplD2Ev,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android23sp_report_stack_pointerEv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_015IServiceManager10getServiceERKNSt3__112basic_stringIcNS4_11char_traitsIcEENS4_9allocatorIcEEEEb,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification11linkToDeathERKNS_2spINS_8hardware20hidl_death_recipientEEEm,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification12getDebugInfoENSt3__18functionIFvRKNS0_4base4V1_09DebugInfoEEEE,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification12getHashChainENSt3__18functionIFvRKNS_8hardware8hidl_vecINS6_10hidl_arrayIhLm32EJEEEEEEEE,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification13unlinkToDeathERKNS_2spINS_8hardware20hidl_death_recipientEEE,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification14interfaceChainENSt3__18functionIFvRKNS_8hardware8hidl_vecINS6_11hidl_stringEEEEEE,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification19interfaceDescriptorENSt3__18functionIFvRKNS_8hardware11hidl_stringEEEE,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification21notifySyspropsChangedEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification21setHALInstrumentationEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification4pingEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl7manager4V1_020IServiceNotification5debugERKNS_8hardware11hidl_handleERKNS4_8hidl_vecINS4_11hidl_stringEEE,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android4hidl9allocator4V1_010IAllocator10getServiceERKNSt3__112basic_stringIcNS4_11char_traitsIcEENS4_9allocatorIcEEEEb,android.hidl.allocator@1.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,av-types-aidl-cpp.so,False,False,android::media::MicrophoneInfoData::readFromParcel(android::Parcel const*)
system/lib64/libaudiohal@6.0.so,64,_ZN7android7RefBase10onFirstRefEv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7RefBase12weakref_type16attemptIncStrongEPKv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7RefBase12weakref_type7decWeakEPKv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7RefBase12weakref_type7incWeakEPKv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7RefBase13onLastWeakRefEPKv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7RefBase15onLastStrongRefEPKv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7RefBase20onIncStrongAttemptedEjPKv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7RefBaseC2Ev,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7RefBaseD2Ev,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7String85clearEv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7String85setToEPKc,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7String85setToERKS0_,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7String8C1EPKc,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7String8C1ERKS0_,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7String8C1Ev,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android7String8D1Ev,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware11hidl_handleC1EPK13native_handle,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware11hidl_handleD1Ev,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware11hidl_handleaSERKS1_,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware11hidl_stringC1EPKc,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware11hidl_stringC1Ev,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware11hidl_stringD1Ev,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware11hidl_stringaSEOS1_,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware11hidl_stringaSEPKc,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware11hidl_stringaSERKS1_,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware14IPCThreadState13flushCommandsEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware14IPCThreadState4selfEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_014IPrimaryDevice8castFromERKNS_2spINS2_7IDeviceEEEb,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_014implementation9CoreUtils19microphoneInfoToHalERKNS2_14MicrophoneInfoEP33audio_microphone_characteristic_t,android.hardware.audio@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_014implementation9CoreUtils20deviceAddressFromHalE15audio_devices_tPKcPNS1_6common4V6_013DeviceAddressE,android.hardware.audio@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_014implementation9CoreUtils21sinkMetadataFromHalV7ERKNSt3__16vectorI24record_track_metadata_v7NS5_9allocatorIS7_EEEEbPNS1_6common4V6_012SinkMetadataE,android.hardware.audio@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_014implementation9CoreUtils23sourceMetadataFromHalV7ERKNSt3__16vectorI26playback_track_metadata_v7NS5_9allocatorIS7_EEEEbPNS1_6common4V6_014SourceMetadataE,android.hardware.audio@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_015IDevicesFactory10descriptorE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_015IDevicesFactory10getServiceERKNSt3__112basic_stringIcNS4_11char_traitsIcEENS4_9allocatorIcEEEEb,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEm,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLm32EJEEEEEEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback21notifySyspropsChangedEv,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback21setHALInstrumentationEv,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback4pingEv,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_018IStreamOutCallback5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback11linkToDeathERKNS_2spINS0_20hidl_death_recipientEEEm,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback12getDebugInfoENSt3__18functionIFvRKNS_4hidl4base4V1_09DebugInfoEEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback12getHashChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_10hidl_arrayIhLm32EJEEEEEEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback13unlinkToDeathERKNS_2spINS0_20hidl_death_recipientEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback14interfaceChainENSt3__18functionIFvRKNS0_8hidl_vecINS0_11hidl_stringEEEEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback19interfaceDescriptorENSt3__18functionIFvRKNS0_11hidl_stringEEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback21notifySyspropsChangedEv,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback21setHALInstrumentationEv,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback4pingEv,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio4V6_023IStreamOutEventCallback5debugERKNS0_11hidl_handleERKNS0_8hidl_vecINS0_11hidl_stringEEE,android.hardware.audio@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils14audioPortToHalERKNS3_9AudioPortEP10audio_port,android.hardware.audio.common@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils16audioConfigToHalERKNS3_11AudioConfigEP12audio_config,android.hardware.audio.common@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils16audioPortFromHalERK10audio_portPNS3_9AudioPortE,android.hardware.audio.common@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils18audioConfigFromHalERK12audio_configbPNS3_11AudioConfigE,android.hardware.audio.common@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils22audioPortConfigFromHalERK17audio_port_configPNS3_15AudioPortConfigE,android.hardware.audio.common@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_014implementation9HidlUtils23audioPortConfigsFromHalEjPK17audio_port_configPNS0_8hidl_vecINS3_15AudioPortConfigEEE,android.hardware.audio.common@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_014implementation9UuidUtils11uuidFromHalERK12audio_uuid_sPNS3_4UuidE,android.hardware.audio.common@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_019RecordTrackMetadata11Destination6deviceEONS3_13DeviceAddressE,android.hardware.audio.common@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_019RecordTrackMetadata11DestinationC1Ev,android.hardware.audio.common@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_019RecordTrackMetadata11DestinationD1Ev,android.hardware.audio.common@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6common4V6_019RecordTrackMetadata11DestinationaSERKS5_,android.hardware.audio.common@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6effect4V6_014implementation11EffectUtils17effectConfigToHalERKNS3_12EffectConfigEP15effect_config_s,android.hardware.audio.effect@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6effect4V6_014implementation11EffectUtils19effectConfigFromHalERK15effect_config_sbPNS3_12EffectConfigE,android.hardware.audio.effect@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6effect4V6_014implementation11EffectUtils21effectDescriptorToHalERKNS3_16EffectDescriptorEP19effect_descriptor_s,android.hardware.audio.effect@6.0-util.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware5audio6effect4V6_015IEffectsFactory10getServiceERKNSt3__112basic_stringIcNS5_11char_traitsIcEENS5_9allocatorIcEEEEb,android.hardware.audio.effect@6.0.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware7details13errorWriteLogEiPKc,libfmq.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware7details13return_statusD2Ev,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware7details13return_statusaSEOS2_,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware7details14logAlwaysFatalEPKc,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware7details8logErrorERKNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEE,libfmq.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware9EventFlag15createEventFlagEPNSt3__16atomicIjEEPPS1_,libfmq.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware9EventFlag15deleteEventFlagEPPS1_,libfmq.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware9EventFlag4waitEjPjlb,libfmq.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware9EventFlag4wakeEj,libfmq.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZN7android8hardware9mapMemoryERKNS0_11hidl_memoryE,libhidlmemory.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android14AudioParameter12toStringImplEb,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android14AudioParameter3getERKNS_7String8ERS1_,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android14AudioParameter5getAtEmRNS_7String8E,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android14AudioParameter5getAtEmRNS_7String8ES2_,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,av-types-aidl-cpp.so,False,False,android::media::MicrophoneInfoData::writeToParcel(android::Parcel*) const
system/lib64/libaudiohal@6.0.so,64,_ZNK7android7RefBase10createWeakEPKv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android7RefBase9decStrongEPKv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android7RefBase9incStrongEPKv,libutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android8hardware11hidl_handlecvPK13native_handleEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android8hardware11hidl_string5c_strEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android8hardware11hidl_stringcvNSt3__112basic_stringIcNS2_11char_traitsIcEENS2_9allocatorIcEEEEEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android8hardware6Status11descriptionEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNK7android8hardware7details13return_status16onValueRetrievalEv,libhidlbase.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNKSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE7compareEmmPKcm,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNKSt3__120__vector_base_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNKSt3__121__basic_string_commonILb1EE20__throw_length_errorEv,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6appendEPKcm,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEE6assignEPKc,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEC1ERKS5_,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEaSERKS5_,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNSt3__15mutex4lockEv,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNSt3__15mutex6unlockEv,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNSt3__15mutexD1Ev,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNSt3__19to_stringEi,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZNSt3__19to_stringEm,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZSt7nothrow,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZTVN7android14AudioParameterE,libmedia_helper.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZTVN7android5media18MicrophoneInfoDataE,av-types-aidl-cpp.so,False,False,vtable for android::media::MicrophoneInfoData
system/lib64/libaudiohal@6.0.so,64,_ZdaPv,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZdlPv,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_Znam,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_Znwm,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,_ZnwmRKSt9nothrow_t,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__android_log_assert,liblog.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__android_log_print,liblog.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__assert,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__cfi_slowpath,libdl.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__cxa_finalize,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__cxa_pure_virtual,libc++.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__errno,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__memcpy_chk,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__stack_chk_fail,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,__strncpy_chk2,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,abort,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,clock_gettime,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,dup,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,free,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,gettid,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,hw_get_module_by_class,libhardware.so,True,True,
system/lib64/libaudiohal@6.0.so,64,memcpy,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,memmove,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,memset,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,mmap,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,munmap,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,native_handle_close,libcutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,native_handle_create,libcutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,native_handle_delete,libcutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,power_log_create,libaudioutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,power_log_destroy,libaudioutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,power_log_dump,libaudioutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,power_log_log,libaudioutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,property_get,libcutils.so,True,True,
system/lib64/libaudiohal@6.0.so,64,strcmp,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,strerror,libc.so,True,True,
system/lib64/libaudiohal@6.0.so,64,strlen,libc.so,True,True,
```

</details>

<details>
<summary>Expanded 32-bit vendor checks · 31 rows</summary>

`r9-vendor-closure.csv`

```csv
R9 32-bit component,Direct libraries,Required imports,Unmatched Android 12,Unmatched Android 14 plus retained vendor
android.hardware.audio.service,11,20,0,0
android.hardware.audio.effect@6.0-impl.so,18,253,0,0
android.hardware.audio@6.0-impl.so,17,220,0,0
audio.bluetooth_qti.default.so,12,43,0,0
audio.primary.sdm660.so,19,263,0,0
audio.usb.default.so,9,55,0,0
libfiioaqm.so,5,19,0,0
android.hardware.audio.common-util.so,7,20,0,0
android.hardware.audio.common@6.0-util.so,9,18,0,0
android.hardware.audio.common@6.0.so,9,18,0,0
android.hardware.audio.effect@6.0-util.so,11,3,0,0
android.hardware.audio.effect@6.0.so,10,170,0,0
android.hardware.audio@6.0-util.so,11,28,0,0
android.hardware.audio@6.0.so,11,179,0,0
android.hardware.power@1.2.so,10,180,0,0
libalsautils.so,8,25,0,0
libaudio_log_utils.so,8,36,0,0
libaudioroute.so,9,39,0,0
libaudioutils.so,7,89,0,0
libbluetooth_audio_session_qti.so,12,118,0,0
libbluetooth_audio_session_qti_2_1.so,14,118,0,0
libeffects.so,7,43,0,0
libhwbinder.so,4,1,0,0
libtinyalsa.so,3,40,0,0
libtinycompress.so,6,28,0,0
android.hardware.power@1.0.so,8,156,0,0
android.hardware.power@1.1.so,9,173,0,0
libeffectsconfig.so,9,35,0,0
libhidltransport.so,4,1,0,0
vendor.qti.hardware.bluetooth_audio@2.0.so,8,160,0,0
vendor.qti.hardware.bluetooth_audio@2.1.so,9,213,0,0
```

</details>

<details>
<summary>Framework combinations · 11 rows</summary>

`r9-framework-scenarios.csv`

```csv
Scenario,Reachable selected Android 12 files,Android 12 unmatched imports,Android 14 unmatched imports,Absent libraries,Android 12 files used
Native Android 14,0,0,0,,
Only audioserver,1,1,0,,audioserver
Only libaudioclient.so,1,56,21,,libaudioclient.so
Only libaudioflinger.so,1,21,0,,libaudioflinger.so
Only libaudiohal@6.0.so,1,3,0,,libaudiohal@6.0.so
Only libaudiopolicymanagerdefault.so,1,18,3,,libaudiopolicymanagerdefault.so
Three customized libraries,3,92,22,,"libaudioclient.so, libaudioflinger.so, libaudiopolicymanagerdefault.so"
Keep 5,5,96,21,,"audioserver, libaudioclient.so, libaudioflinger.so, libaudiohal@6.0.so, libaudiopolicymanagerdefault.so"
Keep 13,13,1,100,audio_common-aidl-cpp.so,"audioclient-types-aidl-cpp.so, audioflinger-aidl-cpp.so, audiopolicy-aidl-cpp.so, audioserver, av-types-aidl-cpp.so, libaudioclient.so, libaudioclient_aidl_conversion.so, libaudioflinger.so, libaudiofoundation.so, libaudiohal@6.0.so, libaudiopolicy.so, libaudiopolicymanagerdefault.so, libmediautils.so"
Keep 14 without old Binder,14,1,100,,"audio_common-aidl-cpp.so, audioclient-types-aidl-cpp.so, audioflinger-aidl-cpp.so, audiopolicy-aidl-cpp.so, audioserver, av-types-aidl-cpp.so, libaudioclient.so, libaudioclient_aidl_conversion.so, libaudioflinger.so, libaudiofoundation.so, libaudiohal@6.0.so, libaudiopolicy.so, libaudiopolicymanagerdefault.so, libmediautils.so"
Keep 15,15,0,172,,"audio_common-aidl-cpp.so, audioclient-types-aidl-cpp.so, audioflinger-aidl-cpp.so, audiopolicy-aidl-cpp.so, audioserver, av-types-aidl-cpp.so, libaudioclient.so, libaudioclient_aidl_conversion.so, libaudioflinger.so, libaudiofoundation.so, libaudiohal@6.0.so, libaudiopolicy.so, libaudiopolicymanagerdefault.so, libbinder.so, libmediautils.so"
```

</details>

<details>
<summary>Unmatched references by scenario · 728 rows</summary>

`r9-framework-gaps.csv`

```csv
Scenario,Consumer build,Consumer,Unmatched strong symbol,Required version
Only audioserver,12,audioserver,_ZN7android9TimeCheck23setSystemReadyTimeoutMsEj,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android20AudioProductStrategy17attributesMatchesE18audio_attributes_tS1_,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media11AudioDeviceE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioMode_audio_mode_tENS_5media9AudioModeE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioPatch_audio_patchERKNS_5media10AudioPatchE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioUuid_audio_uuid_tERKNS_5media9AudioUuidE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android34legacy2aidl_audio_patch_AudioPatchERK11audio_patch,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android35aidl2legacy_AudioPort_audio_port_v7ERKNS_5media9AudioPortE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android35aidl2legacy_int32_t_audio_devices_tEi,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android35legacy2aidl_audio_devices_t_int32_tE15audio_devices_t,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android35legacy2aidl_audio_port_v7_AudioPortERK13audio_port_v7,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media11AudioConfigE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android38aidl2legacy_AudioFormat_audio_format_tENS_5media5audio6common11AudioFormatE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_config,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android38legacy2aidl_audio_format_t_AudioFormatE14audio_format_t,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android40aidl2legacy_int32_t_audio_channel_mask_tEi,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android40legacy2aidl_audio_channel_mask_t_int32_tE20audio_channel_mask_t,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android42aidl2legacy_AudioSourceType_audio_source_tENS_5media15AudioSourceTypeE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android42legacy2aidl_audio_source_t_AudioSourceTypeE14audio_source_t,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android45aidl2legacy_AudioPortConfig_audio_port_configERKNS_5media15AudioPortConfigE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android45legacy2aidl_AudioAttributes_AudioAttributesExERKNS_15AudioAttributesE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android45legacy2aidl_audio_port_config_AudioPortConfigERK17audio_port_config,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android47aidl2legacy_AudioConfigBase_audio_config_base_tERKNS_5media15AudioConfigBaseE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android47aidl2legacy_AudioStreamType_audio_stream_type_tENS_5media15AudioStreamTypeE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android47legacy2aidl_audio_config_base_t_AudioConfigBaseERK17audio_config_base,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android51aidl2legacy_AudioPlaybackRate_audio_playback_rate_tERKNS_5media17AudioPlaybackRateE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android52aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_tENS_5media17AudioDualMonoModeE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android52aidl2legacy_AudioIoConfigEvent_audio_io_config_eventENS_5media18AudioIoConfigEventE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android54aidl2legacy_AudioAttributesInternal_audio_attributes_tERKNS_5media23AudioAttributesInternalE,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android54legacy2aidl_audio_attributes_t_AudioAttributesInternalERK18audio_attributes_t,
Only libaudioclient.so,12,libaudioclient.so,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,
Only libaudioclient.so,12,libaudioclient.so,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android15AudioAttributesE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media10AudioPatchE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media10CodecParamE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media11AudioConfigE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media11AudioDeviceE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media12AudioIoFlagsE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media12AudioPortExtE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media15AudioConfigBaseE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media15AudioGainConfigE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media15AudioPortConfigE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media15AudioPortMixExtE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media16AudioOffloadInfoE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media17AudioPlaybackRateE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media18AudioPortConfigExtE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media18AudioPortDeviceExtE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media18MicrophoneInfoDataE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media19AudioPortSessionExtE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media21AudioPortConfigMixExtE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media23AudioAttributesInternalE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media24AudioPortConfigDeviceExtE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media25AudioPortConfigSessionExtE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media28AudioPortConfigMixExtUseCaseE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media3IntE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media9AudioPortE,
Only libaudioclient.so,12,libaudioclient.so,_ZTVN7android5media9AudioUuidE,
Only libaudioclient.so,14,audioserver,_ZN7android11AudioSystem20setLocalAudioFlingerERKNS_2spINS_13IAudioFlingerEEE,
Only libaudioclient.so,14,libaaudio_internal.so,_ZN7android10AudioTrack3setE19audio_stream_type_tj14audio_format_t20audio_channel_mask_tm20audio_output_flags_tRKNS_2wpINS0_19IAudioTrackCallbackEEEiRKNS_2spINS_7IMemoryEEEb15audio_session_tNS0_13transfer_typeEPK20audio_offload_info_tRKNS_7content22AttributionSourceStateEPK18audio_attributes_tbfi,
Only libaudioclient.so,14,libaaudio_internal.so,_ZN7android11AudioRecord3setE14audio_source_tj14audio_format_t20audio_channel_mask_tmRKNS_2wpINS0_20IAudioRecordCallbackEEEjb15audio_session_tNS0_13transfer_typeE19audio_input_flags_tjiPK18audio_attributes_ti28audio_microphone_direction_tfi,
Only libaudioclient.so,14,libaaudio_internal.so,_ZN7android11AudioSystem17getMmapPolicyInfoENS_5media5audio6common19AudioMMapPolicyTypeEPNSt3__16vectorINS3_19AudioMMapPolicyInfoENS5_9allocatorIS7_EEEE,
Only libaudioclient.so,14,libaaudio_internal.so,_ZN7android11AudioSystem29getAAudioHardwareBurstMinUsecEv,
Only libaudioclient.so,14,libaaudio_internal.so,_ZNK7android10AudioTrack12getHalFormatEv,
Only libaudioclient.so,14,libaaudio_internal.so,_ZNK7android10AudioTrack16getHalSampleRateEv,
Only libaudioclient.so,14,libaaudio_internal.so,_ZNK7android10AudioTrack18getHalChannelCountEv,
Only libaudioclient.so,14,libaaudio_internal.so,_ZNK7android10PlayerBase19triggerPortIdUpdateEi,
Only libaudioclient.so,14,libaaudio_internal.so,_ZNK7android11AudioRecord12getHalFormatEv,
Only libaudioclient.so,14,libaaudio_internal.so,_ZNK7android11AudioRecord16getHalSampleRateEv,
Only libaudioclient.so,14,libaaudio_internal.so,_ZNK7android11AudioRecord18getHalChannelCountEv,
Only libaudioclient.so,14,libaaudioservice.so,_ZN7android11AudioSystem24getAAudioMixerBurstCountEv,
Only libaudioclient.so,14,libaudioflinger.so,_ZN7android11AudioSystem15getInputForAttrEPK18audio_attributes_tPii15audio_session_tRKNS_7content22AttributionSourceStateEP17audio_config_base19audio_input_flags_tS4_S4_,
Only libaudioclient.so,14,libaudioflinger.so,_ZN7android11AudioSystem16getOutputForAttrEP18audio_attributes_tPi15audio_session_tP19audio_stream_type_tRKNS_7content22AttributionSourceStateEP12audio_config20audio_output_flags_tS3_S3_PNSt3__16vectorIiNSE_9allocatorIiEEEEPbSK_,
Only libaudioclient.so,14,libaudiopolicyservice.so,_ZN7android11AudioEffect3setEPK12audio_uuid_sS3_iRKNS_2wpINS0_20IAudioEffectCallbackEEE15audio_session_tiRKNS_19AudioDeviceTypeAddrEbb,
Only libaudioclient.so,14,libaudiopolicyservice.so,_ZN7android11AudioSystem16audioPolicyReadyEv,
Only libaudioclient.so,14,libaudiopolicyservice.so,_ZN7android11AudioSystem23setRequestedLatencyModeEi20audio_latency_mode_t,
Only libaudioclient.so,14,libaudiopolicyservice.so,_ZN7android11AudioSystem24getSupportedLatencyModesEiPNSt3__16vectorI20audio_latency_mode_tNS1_9allocatorIS3_EEEE,
Only libaudioclient.so,14,libaudiopolicyservice.so,_ZN7android11AudioSystem32addSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Only libaudioclient.so,14,libaudiopolicyservice.so,_ZN7android11AudioSystem35removeSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android11AudioSystem13setCodecParamEjjjj,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android11AudioSystem15getInputForAttrEPK18audio_attributes_tPii15audio_session_tRKNS_7content22AttributionSourceStateEPK17audio_config_base19audio_input_flags_tS4_S4_,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android11AudioSystem16getOutputForAttrEP18audio_attributes_tPi15audio_session_tP19audio_stream_type_tRKNS_7content22AttributionSourceStateEPK12audio_config20audio_output_flags_tS3_S3_PNSt3__16vectorIiNSF_9allocatorIiEEEE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android32aidl2legacy_DeviceDescriptorBaseERKNS_5media9AudioPortE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media11AudioDeviceE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media11AudioConfigE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_config,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android42aidl2legacy_AudioSourceType_audio_source_tENS_5media15AudioSourceTypeE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android51aidl2legacy_AudioPlaybackRate_audio_playback_rate_tERKNS_5media17AudioPlaybackRateE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android52aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_tENS_5media17AudioDualMonoModeE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android52legacy2aidl_audio_io_config_event_AudioIoConfigEventENS_21audio_io_config_eventE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android8toStringERKNSt3__13setI15audio_devices_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android9TimeCheck15setAudioHalPidsERKNSt3__16vectorIiNS1_9allocatorIiEEEE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android9TimeCheck23setSystemReadyTimeoutMsEj,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android9TimeCheckC1EPKc,
Only libaudioflinger.so,12,libaudioflinger.so,_ZN7android9TimeCheckD1Ev,
Only libaudioflinger.so,12,libaudioflinger.so,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZTVN7android5media10AudioPatchE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZTVN7android5media18MicrophoneInfoDataE,
Only libaudioflinger.so,12,libaudioflinger.so,_ZTVN7android5media9AudioUuidE,
Only libaudiohal@6.0.so,12,libaudiohal@6.0.so,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,
Only libaudiohal@6.0.so,12,libaudiohal@6.0.so,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,
Only libaudiohal@6.0.so,12,libaudiohal@6.0.so,_ZTVN7android5media18MicrophoneInfoDataE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZN7android15AudioPortConfig14readFromParcelEPKNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZN7android20DeviceDescriptorBase14readFromParcelEPKNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZN7android20DeviceDescriptorBaseC2ERKNS_19AudioDeviceTypeAddrE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZN7android9AudioPort14readFromParcelEPKNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZNK7android15AudioPortConfig13writeToParcelEPNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZNK7android20DeviceDescriptorBase13writeToParcelEPNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZNK7android20DeviceDescriptorBase4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiiPKcb,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZNK7android8AudioMix13setExcludeUidEj,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZNK7android8AudioMix16setExcludeUserIdEi,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZNK7android8AudioMix18hasMatchUserIdRuleEv,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZNK7android9AudioPort13writeToParcelEPNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZNK7android9AudioPort4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEib,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZTVN7android10AudioGainsE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZThn128_N7android20DeviceDescriptorBase14readFromParcelEPKNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZThn128_NK7android20DeviceDescriptorBase13writeToParcelEPNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZThn128_NK7android20DeviceDescriptorBase17toAudioPortConfigEP17audio_port_configPKS1_,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZTv0_n32_NK7android15AudioPortConfig13writeToParcelEPNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,12,libaudiopolicymanagerdefault.so,_ZTv0_n40_N7android15AudioPortConfig14readFromParcelEPKNS_6ParcelE,
Only libaudiopolicymanagerdefault.so,14,libaudiopolicyservice.so,_ZN7android18AudioPolicyManagerC1ERKNS_2spIKNS_17AudioPolicyConfigEEEONSt3__110unique_ptrINS_15EngineInterfaceENS7_8functionIFvPS9_EEEEEPNS_26AudioPolicyClientInterfaceE,
Only libaudiopolicymanagerdefault.so,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEERKNS_5media5audio6common20AudioHalEngineConfigE,
Only libaudiopolicymanagerdefault.so,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEES8_,
Three customized libraries,12,libaudioclient.so,_ZN7android20AudioProductStrategy17attributesMatchesE18audio_attributes_tS1_,
Three customized libraries,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media11AudioDeviceE,
Three customized libraries,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioMode_audio_mode_tENS_5media9AudioModeE,
Three customized libraries,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioPatch_audio_patchERKNS_5media10AudioPatchE,
Three customized libraries,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioUuid_audio_uuid_tERKNS_5media9AudioUuidE,
Three customized libraries,12,libaudioclient.so,_ZN7android34legacy2aidl_audio_patch_AudioPatchERK11audio_patch,
Three customized libraries,12,libaudioclient.so,_ZN7android35aidl2legacy_AudioPort_audio_port_v7ERKNS_5media9AudioPortE,
Three customized libraries,12,libaudioclient.so,_ZN7android35aidl2legacy_int32_t_audio_devices_tEi,
Three customized libraries,12,libaudioclient.so,_ZN7android35legacy2aidl_audio_devices_t_int32_tE15audio_devices_t,
Three customized libraries,12,libaudioclient.so,_ZN7android35legacy2aidl_audio_port_v7_AudioPortERK13audio_port_v7,
Three customized libraries,12,libaudioclient.so,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media11AudioConfigE,
Three customized libraries,12,libaudioclient.so,_ZN7android38aidl2legacy_AudioFormat_audio_format_tENS_5media5audio6common11AudioFormatE,
Three customized libraries,12,libaudioclient.so,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_config,
Three customized libraries,12,libaudioclient.so,_ZN7android38legacy2aidl_audio_format_t_AudioFormatE14audio_format_t,
Three customized libraries,12,libaudioclient.so,_ZN7android40aidl2legacy_int32_t_audio_channel_mask_tEi,
Three customized libraries,12,libaudioclient.so,_ZN7android40legacy2aidl_audio_channel_mask_t_int32_tE20audio_channel_mask_t,
Three customized libraries,12,libaudioclient.so,_ZN7android42aidl2legacy_AudioSourceType_audio_source_tENS_5media15AudioSourceTypeE,
Three customized libraries,12,libaudioclient.so,_ZN7android42legacy2aidl_audio_source_t_AudioSourceTypeE14audio_source_t,
Three customized libraries,12,libaudioclient.so,_ZN7android45aidl2legacy_AudioPortConfig_audio_port_configERKNS_5media15AudioPortConfigE,
Three customized libraries,12,libaudioclient.so,_ZN7android45legacy2aidl_AudioAttributes_AudioAttributesExERKNS_15AudioAttributesE,
Three customized libraries,12,libaudioclient.so,_ZN7android45legacy2aidl_audio_port_config_AudioPortConfigERK17audio_port_config,
Three customized libraries,12,libaudioclient.so,_ZN7android47aidl2legacy_AudioConfigBase_audio_config_base_tERKNS_5media15AudioConfigBaseE,
Three customized libraries,12,libaudioclient.so,_ZN7android47aidl2legacy_AudioStreamType_audio_stream_type_tENS_5media15AudioStreamTypeE,
Three customized libraries,12,libaudioclient.so,_ZN7android47legacy2aidl_audio_config_base_t_AudioConfigBaseERK17audio_config_base,
Three customized libraries,12,libaudioclient.so,_ZN7android51aidl2legacy_AudioPlaybackRate_audio_playback_rate_tERKNS_5media17AudioPlaybackRateE,
Three customized libraries,12,libaudioclient.so,_ZN7android52aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_tENS_5media17AudioDualMonoModeE,
Three customized libraries,12,libaudioclient.so,_ZN7android52aidl2legacy_AudioIoConfigEvent_audio_io_config_eventENS_5media18AudioIoConfigEventE,
Three customized libraries,12,libaudioclient.so,_ZN7android54aidl2legacy_AudioAttributesInternal_audio_attributes_tERKNS_5media23AudioAttributesInternalE,
Three customized libraries,12,libaudioclient.so,_ZN7android54legacy2aidl_audio_attributes_t_AudioAttributesInternalERK18audio_attributes_t,
Three customized libraries,12,libaudioclient.so,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,
Three customized libraries,12,libaudioclient.so,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android15AudioAttributesE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media10AudioPatchE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media10CodecParamE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media11AudioConfigE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media11AudioDeviceE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media12AudioIoFlagsE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media12AudioPortExtE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media15AudioConfigBaseE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media15AudioGainConfigE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media15AudioPortConfigE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media15AudioPortMixExtE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media16AudioOffloadInfoE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media17AudioPlaybackRateE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media18AudioPortConfigExtE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media18AudioPortDeviceExtE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media18MicrophoneInfoDataE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media19AudioPortSessionExtE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media21AudioPortConfigMixExtE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media23AudioAttributesInternalE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media24AudioPortConfigDeviceExtE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media25AudioPortConfigSessionExtE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media28AudioPortConfigMixExtUseCaseE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media3IntE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media9AudioPortE,
Three customized libraries,12,libaudioclient.so,_ZTVN7android5media9AudioUuidE,
Three customized libraries,12,libaudioflinger.so,_ZN7android32aidl2legacy_DeviceDescriptorBaseERKNS_5media9AudioPortE,
Three customized libraries,12,libaudioflinger.so,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media11AudioDeviceE,
Three customized libraries,12,libaudioflinger.so,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media11AudioConfigE,
Three customized libraries,12,libaudioflinger.so,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_config,
Three customized libraries,12,libaudioflinger.so,_ZN7android42aidl2legacy_AudioSourceType_audio_source_tENS_5media15AudioSourceTypeE,
Three customized libraries,12,libaudioflinger.so,_ZN7android51aidl2legacy_AudioPlaybackRate_audio_playback_rate_tERKNS_5media17AudioPlaybackRateE,
Three customized libraries,12,libaudioflinger.so,_ZN7android52aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_tENS_5media17AudioDualMonoModeE,
Three customized libraries,12,libaudioflinger.so,_ZN7android52legacy2aidl_audio_io_config_event_AudioIoConfigEventENS_21audio_io_config_eventE,
Three customized libraries,12,libaudioflinger.so,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,
Three customized libraries,12,libaudioflinger.so,_ZN7android8toStringERKNSt3__13setI15audio_devices_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,
Three customized libraries,12,libaudioflinger.so,_ZN7android9TimeCheck15setAudioHalPidsERKNSt3__16vectorIiNS1_9allocatorIiEEEE,
Three customized libraries,12,libaudioflinger.so,_ZN7android9TimeCheck23setSystemReadyTimeoutMsEj,
Three customized libraries,12,libaudioflinger.so,_ZN7android9TimeCheckC1EPKc,
Three customized libraries,12,libaudioflinger.so,_ZN7android9TimeCheckD1Ev,
Three customized libraries,12,libaudioflinger.so,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,
Three customized libraries,12,libaudioflinger.so,_ZTVN7android5media10AudioPatchE,
Three customized libraries,12,libaudioflinger.so,_ZTVN7android5media18MicrophoneInfoDataE,
Three customized libraries,12,libaudioflinger.so,_ZTVN7android5media9AudioUuidE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZN7android15AudioPortConfig14readFromParcelEPKNS_6ParcelE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZN7android20DeviceDescriptorBase14readFromParcelEPKNS_6ParcelE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZN7android20DeviceDescriptorBaseC2ERKNS_19AudioDeviceTypeAddrE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZN7android9AudioPort14readFromParcelEPKNS_6ParcelE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZNK7android15AudioPortConfig13writeToParcelEPNS_6ParcelE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZNK7android20DeviceDescriptorBase13writeToParcelEPNS_6ParcelE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZNK7android20DeviceDescriptorBase4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiiPKcb,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZNK7android8AudioMix13setExcludeUidEj,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZNK7android8AudioMix16setExcludeUserIdEi,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZNK7android8AudioMix18hasMatchUserIdRuleEv,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZNK7android9AudioPort13writeToParcelEPNS_6ParcelE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZNK7android9AudioPort4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEib,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZTVN7android10AudioGainsE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZThn128_N7android20DeviceDescriptorBase14readFromParcelEPKNS_6ParcelE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZThn128_NK7android20DeviceDescriptorBase13writeToParcelEPNS_6ParcelE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZThn128_NK7android20DeviceDescriptorBase17toAudioPortConfigEP17audio_port_configPKS1_,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZTv0_n32_NK7android15AudioPortConfig13writeToParcelEPNS_6ParcelE,
Three customized libraries,12,libaudiopolicymanagerdefault.so,_ZTv0_n40_N7android15AudioPortConfig14readFromParcelEPKNS_6ParcelE,
Three customized libraries,14,audioserver,_ZN7android11AudioSystem20setLocalAudioFlingerERKNS_2spINS_13IAudioFlingerEEE,
Three customized libraries,14,libaaudio_internal.so,_ZN7android10AudioTrack3setE19audio_stream_type_tj14audio_format_t20audio_channel_mask_tm20audio_output_flags_tRKNS_2wpINS0_19IAudioTrackCallbackEEEiRKNS_2spINS_7IMemoryEEEb15audio_session_tNS0_13transfer_typeEPK20audio_offload_info_tRKNS_7content22AttributionSourceStateEPK18audio_attributes_tbfi,
Three customized libraries,14,libaaudio_internal.so,_ZN7android11AudioRecord3setE14audio_source_tj14audio_format_t20audio_channel_mask_tmRKNS_2wpINS0_20IAudioRecordCallbackEEEjb15audio_session_tNS0_13transfer_typeE19audio_input_flags_tjiPK18audio_attributes_ti28audio_microphone_direction_tfi,
Three customized libraries,14,libaaudio_internal.so,_ZN7android11AudioSystem17getMmapPolicyInfoENS_5media5audio6common19AudioMMapPolicyTypeEPNSt3__16vectorINS3_19AudioMMapPolicyInfoENS5_9allocatorIS7_EEEE,
Three customized libraries,14,libaaudio_internal.so,_ZN7android11AudioSystem29getAAudioHardwareBurstMinUsecEv,
Three customized libraries,14,libaaudio_internal.so,_ZNK7android10AudioTrack12getHalFormatEv,
Three customized libraries,14,libaaudio_internal.so,_ZNK7android10AudioTrack16getHalSampleRateEv,
Three customized libraries,14,libaaudio_internal.so,_ZNK7android10AudioTrack18getHalChannelCountEv,
Three customized libraries,14,libaaudio_internal.so,_ZNK7android10PlayerBase19triggerPortIdUpdateEi,
Three customized libraries,14,libaaudio_internal.so,_ZNK7android11AudioRecord12getHalFormatEv,
Three customized libraries,14,libaaudio_internal.so,_ZNK7android11AudioRecord16getHalSampleRateEv,
Three customized libraries,14,libaaudio_internal.so,_ZNK7android11AudioRecord18getHalChannelCountEv,
Three customized libraries,14,libaaudioservice.so,_ZN7android11AudioSystem24getAAudioMixerBurstCountEv,
Three customized libraries,14,libaudiopolicyservice.so,_ZN7android11AudioEffect3setEPK12audio_uuid_sS3_iRKNS_2wpINS0_20IAudioEffectCallbackEEE15audio_session_tiRKNS_19AudioDeviceTypeAddrEbb,
Three customized libraries,14,libaudiopolicyservice.so,_ZN7android11AudioSystem16audioPolicyReadyEv,
Three customized libraries,14,libaudiopolicyservice.so,_ZN7android11AudioSystem23setRequestedLatencyModeEi20audio_latency_mode_t,
Three customized libraries,14,libaudiopolicyservice.so,_ZN7android11AudioSystem24getSupportedLatencyModesEiPNSt3__16vectorI20audio_latency_mode_tNS1_9allocatorIS3_EEEE,
Three customized libraries,14,libaudiopolicyservice.so,_ZN7android11AudioSystem32addSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Three customized libraries,14,libaudiopolicyservice.so,_ZN7android11AudioSystem35removeSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Three customized libraries,14,libaudiopolicyservice.so,_ZN7android18AudioPolicyManagerC1ERKNS_2spIKNS_17AudioPolicyConfigEEEONSt3__110unique_ptrINS_15EngineInterfaceENS7_8functionIFvPS9_EEEEEPNS_26AudioPolicyClientInterfaceE,
Three customized libraries,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEERKNS_5media5audio6common20AudioHalEngineConfigE,
Three customized libraries,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEES8_,
Keep 5,12,audioserver,_ZN7android9TimeCheck23setSystemReadyTimeoutMsEj,
Keep 5,12,libaudioclient.so,_ZN7android20AudioProductStrategy17attributesMatchesE18audio_attributes_tS1_,
Keep 5,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media11AudioDeviceE,
Keep 5,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioMode_audio_mode_tENS_5media9AudioModeE,
Keep 5,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioPatch_audio_patchERKNS_5media10AudioPatchE,
Keep 5,12,libaudioclient.so,_ZN7android34aidl2legacy_AudioUuid_audio_uuid_tERKNS_5media9AudioUuidE,
Keep 5,12,libaudioclient.so,_ZN7android34legacy2aidl_audio_patch_AudioPatchERK11audio_patch,
Keep 5,12,libaudioclient.so,_ZN7android35aidl2legacy_AudioPort_audio_port_v7ERKNS_5media9AudioPortE,
Keep 5,12,libaudioclient.so,_ZN7android35aidl2legacy_int32_t_audio_devices_tEi,
Keep 5,12,libaudioclient.so,_ZN7android35legacy2aidl_audio_devices_t_int32_tE15audio_devices_t,
Keep 5,12,libaudioclient.so,_ZN7android35legacy2aidl_audio_port_v7_AudioPortERK13audio_port_v7,
Keep 5,12,libaudioclient.so,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media11AudioConfigE,
Keep 5,12,libaudioclient.so,_ZN7android38aidl2legacy_AudioFormat_audio_format_tENS_5media5audio6common11AudioFormatE,
Keep 5,12,libaudioclient.so,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_config,
Keep 5,12,libaudioclient.so,_ZN7android38legacy2aidl_audio_format_t_AudioFormatE14audio_format_t,
Keep 5,12,libaudioclient.so,_ZN7android40aidl2legacy_int32_t_audio_channel_mask_tEi,
Keep 5,12,libaudioclient.so,_ZN7android40legacy2aidl_audio_channel_mask_t_int32_tE20audio_channel_mask_t,
Keep 5,12,libaudioclient.so,_ZN7android42aidl2legacy_AudioSourceType_audio_source_tENS_5media15AudioSourceTypeE,
Keep 5,12,libaudioclient.so,_ZN7android42legacy2aidl_audio_source_t_AudioSourceTypeE14audio_source_t,
Keep 5,12,libaudioclient.so,_ZN7android45aidl2legacy_AudioPortConfig_audio_port_configERKNS_5media15AudioPortConfigE,
Keep 5,12,libaudioclient.so,_ZN7android45legacy2aidl_AudioAttributes_AudioAttributesExERKNS_15AudioAttributesE,
Keep 5,12,libaudioclient.so,_ZN7android45legacy2aidl_audio_port_config_AudioPortConfigERK17audio_port_config,
Keep 5,12,libaudioclient.so,_ZN7android47aidl2legacy_AudioConfigBase_audio_config_base_tERKNS_5media15AudioConfigBaseE,
Keep 5,12,libaudioclient.so,_ZN7android47aidl2legacy_AudioStreamType_audio_stream_type_tENS_5media15AudioStreamTypeE,
Keep 5,12,libaudioclient.so,_ZN7android47legacy2aidl_audio_config_base_t_AudioConfigBaseERK17audio_config_base,
Keep 5,12,libaudioclient.so,_ZN7android51aidl2legacy_AudioPlaybackRate_audio_playback_rate_tERKNS_5media17AudioPlaybackRateE,
Keep 5,12,libaudioclient.so,_ZN7android52aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_tENS_5media17AudioDualMonoModeE,
Keep 5,12,libaudioclient.so,_ZN7android52aidl2legacy_AudioIoConfigEvent_audio_io_config_eventENS_5media18AudioIoConfigEventE,
Keep 5,12,libaudioclient.so,_ZN7android54aidl2legacy_AudioAttributesInternal_audio_attributes_tERKNS_5media23AudioAttributesInternalE,
Keep 5,12,libaudioclient.so,_ZN7android54legacy2aidl_audio_attributes_t_AudioAttributesInternalERK18audio_attributes_t,
Keep 5,12,libaudioclient.so,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,
Keep 5,12,libaudioclient.so,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,
Keep 5,12,libaudioclient.so,_ZTVN7android15AudioAttributesE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media10AudioPatchE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media10CodecParamE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media11AudioConfigE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media11AudioDeviceE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media12AudioIoFlagsE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media12AudioPortExtE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media15AudioConfigBaseE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media15AudioGainConfigE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media15AudioPortConfigE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media15AudioPortMixExtE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media16AudioOffloadInfoE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media17AudioPlaybackRateE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media18AudioPortConfigExtE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media18AudioPortDeviceExtE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media18MicrophoneInfoDataE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media19AudioPortSessionExtE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media21AudioPortConfigMixExtE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media23AudioAttributesInternalE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media24AudioPortConfigDeviceExtE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media25AudioPortConfigSessionExtE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media28AudioPortConfigMixExtUseCaseE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media3IntE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media9AudioPortE,
Keep 5,12,libaudioclient.so,_ZTVN7android5media9AudioUuidE,
Keep 5,12,libaudioflinger.so,_ZN7android32aidl2legacy_DeviceDescriptorBaseERKNS_5media9AudioPortE,
Keep 5,12,libaudioflinger.so,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media11AudioDeviceE,
Keep 5,12,libaudioflinger.so,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media11AudioConfigE,
Keep 5,12,libaudioflinger.so,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_config,
Keep 5,12,libaudioflinger.so,_ZN7android42aidl2legacy_AudioSourceType_audio_source_tENS_5media15AudioSourceTypeE,
Keep 5,12,libaudioflinger.so,_ZN7android51aidl2legacy_AudioPlaybackRate_audio_playback_rate_tERKNS_5media17AudioPlaybackRateE,
Keep 5,12,libaudioflinger.so,_ZN7android52aidl2legacy_AudioDualMonoMode_audio_dual_mono_mode_tENS_5media17AudioDualMonoModeE,
Keep 5,12,libaudioflinger.so,_ZN7android52legacy2aidl_audio_io_config_event_AudioIoConfigEventENS_21audio_io_config_eventE,
Keep 5,12,libaudioflinger.so,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,
Keep 5,12,libaudioflinger.so,_ZN7android8toStringERKNSt3__13setI15audio_devices_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,
Keep 5,12,libaudioflinger.so,_ZN7android9TimeCheck15setAudioHalPidsERKNSt3__16vectorIiNS1_9allocatorIiEEEE,
Keep 5,12,libaudioflinger.so,_ZN7android9TimeCheck23setSystemReadyTimeoutMsEj,
Keep 5,12,libaudioflinger.so,_ZN7android9TimeCheckC1EPKc,
Keep 5,12,libaudioflinger.so,_ZN7android9TimeCheckD1Ev,
Keep 5,12,libaudioflinger.so,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,
Keep 5,12,libaudioflinger.so,_ZTVN7android5media10AudioPatchE,
Keep 5,12,libaudioflinger.so,_ZTVN7android5media18MicrophoneInfoDataE,
Keep 5,12,libaudioflinger.so,_ZTVN7android5media9AudioUuidE,
Keep 5,12,libaudiohal@6.0.so,_ZN7android5media18MicrophoneInfoData14readFromParcelEPKNS_6ParcelE,
Keep 5,12,libaudiohal@6.0.so,_ZNK7android5media18MicrophoneInfoData13writeToParcelEPNS_6ParcelE,
Keep 5,12,libaudiohal@6.0.so,_ZTVN7android5media18MicrophoneInfoDataE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZN7android15AudioPortConfig14readFromParcelEPKNS_6ParcelE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZN7android20DeviceDescriptorBase14readFromParcelEPKNS_6ParcelE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZN7android20DeviceDescriptorBaseC2ERKNS_19AudioDeviceTypeAddrE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZN7android9AudioPort14readFromParcelEPKNS_6ParcelE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZNK7android15AudioPortConfig13writeToParcelEPNS_6ParcelE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZNK7android20DeviceDescriptorBase13writeToParcelEPNS_6ParcelE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZNK7android20DeviceDescriptorBase4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiiPKcb,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZNK7android8AudioMix13setExcludeUidEj,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZNK7android8AudioMix16setExcludeUserIdEi,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZNK7android8AudioMix18hasMatchUserIdRuleEv,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZNK7android9AudioPort13writeToParcelEPNS_6ParcelE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZNK7android9AudioPort4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEib,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZTVN7android10AudioGainsE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZThn128_N7android20DeviceDescriptorBase14readFromParcelEPKNS_6ParcelE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZThn128_NK7android20DeviceDescriptorBase13writeToParcelEPNS_6ParcelE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZThn128_NK7android20DeviceDescriptorBase17toAudioPortConfigEP17audio_port_configPKS1_,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZTv0_n32_NK7android15AudioPortConfig13writeToParcelEPNS_6ParcelE,
Keep 5,12,libaudiopolicymanagerdefault.so,_ZTv0_n40_N7android15AudioPortConfig14readFromParcelEPKNS_6ParcelE,
Keep 5,14,libaaudio_internal.so,_ZN7android10AudioTrack3setE19audio_stream_type_tj14audio_format_t20audio_channel_mask_tm20audio_output_flags_tRKNS_2wpINS0_19IAudioTrackCallbackEEEiRKNS_2spINS_7IMemoryEEEb15audio_session_tNS0_13transfer_typeEPK20audio_offload_info_tRKNS_7content22AttributionSourceStateEPK18audio_attributes_tbfi,
Keep 5,14,libaaudio_internal.so,_ZN7android11AudioRecord3setE14audio_source_tj14audio_format_t20audio_channel_mask_tmRKNS_2wpINS0_20IAudioRecordCallbackEEEjb15audio_session_tNS0_13transfer_typeE19audio_input_flags_tjiPK18audio_attributes_ti28audio_microphone_direction_tfi,
Keep 5,14,libaaudio_internal.so,_ZN7android11AudioSystem17getMmapPolicyInfoENS_5media5audio6common19AudioMMapPolicyTypeEPNSt3__16vectorINS3_19AudioMMapPolicyInfoENS5_9allocatorIS7_EEEE,
Keep 5,14,libaaudio_internal.so,_ZN7android11AudioSystem29getAAudioHardwareBurstMinUsecEv,
Keep 5,14,libaaudio_internal.so,_ZNK7android10AudioTrack12getHalFormatEv,
Keep 5,14,libaaudio_internal.so,_ZNK7android10AudioTrack16getHalSampleRateEv,
Keep 5,14,libaaudio_internal.so,_ZNK7android10AudioTrack18getHalChannelCountEv,
Keep 5,14,libaaudio_internal.so,_ZNK7android10PlayerBase19triggerPortIdUpdateEi,
Keep 5,14,libaaudio_internal.so,_ZNK7android11AudioRecord12getHalFormatEv,
Keep 5,14,libaaudio_internal.so,_ZNK7android11AudioRecord16getHalSampleRateEv,
Keep 5,14,libaaudio_internal.so,_ZNK7android11AudioRecord18getHalChannelCountEv,
Keep 5,14,libaaudioservice.so,_ZN7android11AudioSystem24getAAudioMixerBurstCountEv,
Keep 5,14,libaudiopolicyservice.so,_ZN7android11AudioEffect3setEPK12audio_uuid_sS3_iRKNS_2wpINS0_20IAudioEffectCallbackEEE15audio_session_tiRKNS_19AudioDeviceTypeAddrEbb,
Keep 5,14,libaudiopolicyservice.so,_ZN7android11AudioSystem16audioPolicyReadyEv,
Keep 5,14,libaudiopolicyservice.so,_ZN7android11AudioSystem23setRequestedLatencyModeEi20audio_latency_mode_t,
Keep 5,14,libaudiopolicyservice.so,_ZN7android11AudioSystem24getSupportedLatencyModesEiPNSt3__16vectorI20audio_latency_mode_tNS1_9allocatorIS3_EEEE,
Keep 5,14,libaudiopolicyservice.so,_ZN7android11AudioSystem32addSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Keep 5,14,libaudiopolicyservice.so,_ZN7android11AudioSystem35removeSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Keep 5,14,libaudiopolicyservice.so,_ZN7android18AudioPolicyManagerC1ERKNS_2spIKNS_17AudioPolicyConfigEEEONSt3__110unique_ptrINS_15EngineInterfaceENS7_8functionIFvPS9_EEEEEPNS_26AudioPolicyClientInterfaceE,
Keep 5,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEERKNS_5media5audio6common20AudioHalEngineConfigE,
Keep 5,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEES8_,
Keep 13,12,libmediautils.so,_ZN7android7content2pm21IPackageManagerNative11asInterfaceERKNS_2spINS_7IBinderEEE,LIBBINDER
Keep 13,14,libaaudio_internal.so,_ZN7android10AudioTrack3setE19audio_stream_type_tj14audio_format_t20audio_channel_mask_tm20audio_output_flags_tRKNS_2wpINS0_19IAudioTrackCallbackEEEiRKNS_2spINS_7IMemoryEEEb15audio_session_tNS0_13transfer_typeEPK20audio_offload_info_tRKNS_7content22AttributionSourceStateEPK18audio_attributes_tbfi,
Keep 13,14,libaaudio_internal.so,_ZN7android11AudioRecord3setE14audio_source_tj14audio_format_t20audio_channel_mask_tmRKNS_2wpINS0_20IAudioRecordCallbackEEEjb15audio_session_tNS0_13transfer_typeE19audio_input_flags_tjiPK18audio_attributes_ti28audio_microphone_direction_tfi,
Keep 13,14,libaaudio_internal.so,_ZN7android11AudioSystem17getMmapPolicyInfoENS_5media5audio6common19AudioMMapPolicyTypeEPNSt3__16vectorINS3_19AudioMMapPolicyInfoENS5_9allocatorIS7_EEEE,
Keep 13,14,libaaudio_internal.so,_ZN7android11AudioSystem29getAAudioHardwareBurstMinUsecEv,
Keep 13,14,libaaudio_internal.so,_ZN7android49aidl2legacy_AudioFormatDescription_audio_format_tERKNS_5media5audio6common22AudioFormatDescriptionE,
Keep 13,14,libaaudio_internal.so,_ZN7android49legacy2aidl_audio_format_t_AudioFormatDescriptionE14audio_format_t,
Keep 13,14,libaaudio_internal.so,_ZNK7android10AudioTrack12getHalFormatEv,
Keep 13,14,libaaudio_internal.so,_ZNK7android10AudioTrack16getHalSampleRateEv,
Keep 13,14,libaaudio_internal.so,_ZNK7android10AudioTrack18getHalChannelCountEv,
Keep 13,14,libaaudio_internal.so,_ZNK7android10PlayerBase19triggerPortIdUpdateEi,
Keep 13,14,libaaudio_internal.so,_ZNK7android11AudioRecord12getHalFormatEv,
Keep 13,14,libaaudio_internal.so,_ZNK7android11AudioRecord16getHalSampleRateEv,
Keep 13,14,libaaudio_internal.so,_ZNK7android11AudioRecord18getHalChannelCountEv,
Keep 13,14,libaaudioservice.so,_ZN7android11AudioSystem24getAAudioMixerBurstCountEv,
Keep 13,14,libaudiohal.so,_ZN7android5media15AudioHalVersion14readFromParcelEPKNS_6ParcelE,
Keep 13,14,libaudiohal.so,_ZNK7android5media15AudioHalVersion13writeToParcelEPNS_6ParcelE,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android18dumpMixerBehaviorsERKNSt3__13setI22audio_mixer_behavior_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android20DeviceDescriptorBase14supportsFormatE14audio_format_t,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android20DeviceDescriptorBase18readFromParcelableERKNS_5media11AudioPortFwE,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android20DeviceDescriptorBaseC2ERKNS_19AudioDeviceTypeAddrERKNSt3__16vectorI14audio_format_tNS4_9allocatorIS6_EEEE,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android35aidl2legacy_AudioPort_audio_port_v7ERKNS_5media5audio6common9AudioPortEb,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android37legacy2aidl_audio_port_v7_AudioPortFwERK13audio_port_v7,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android49aidl2legacy_AudioFormatDescription_audio_format_tERKNS_5media5audio6common22AudioFormatDescriptionE,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android8AudioMix13setExcludeUidEj,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android8AudioMix16setExcludeUserIdEi,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android9AudioPort18readFromParcelableERKNS_5media11AudioPortFwE,
Keep 13,14,libaudiopolicycomponents.so,_ZN7android9AudioPort8setFlagsEj,
Keep 13,14,libaudiopolicycomponents.so,_ZNK7android12AudioProfile6equalsERKNS_2spIS0_EEb,
Keep 13,14,libaudiopolicycomponents.so,_ZNK7android20DeviceDescriptorBase4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiPKcb,
Keep 13,14,libaudiopolicycomponents.so,_ZNK7android22AudioMixMatchCriterion18isExcludeCriterionEv,
Keep 13,14,libaudiopolicycomponents.so,_ZNK7android8AudioMix13hasUserIdRuleEb,
Keep 13,14,libaudiopolicycomponents.so,_ZNK7android9AudioPort4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiPKcb,
Keep 13,14,libaudiopolicycomponents.so,_ZTVN7android5media11AudioPortFwE,
Keep 13,14,libaudiopolicycomponents.so,_ZTVN7android5media12AudioPortSysE,
Keep 13,14,libaudiopolicycomponents.so,_ZTVN7android5media15AudioPortExtSysE,
Keep 13,14,libaudiopolicycomponents.so,_ZTVN7android5media17AudioPortConfigFwE,
Keep 13,14,libaudiopolicycomponents.so,_ZTVN7android5media18AudioPortConfigSysE,
Keep 13,14,libaudiopolicycomponents.so,_ZTVN7android5media18AudioPortMixExtSysE,
Keep 13,14,libaudiopolicycomponents.so,_ZTVN7android5media21AudioPortDeviceExtSysE,
Keep 13,14,libaudiopolicycomponents.so,_ZThn144_NK7android20DeviceDescriptorBase17toAudioPortConfigEP17audio_port_configPKS1_,
Keep 13,14,libaudiopolicyenginedefault.so,_ZN7android19deviceTypesToStringERKNSt3__13setI15audio_devices_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,
Keep 13,14,libaudiopolicyenginedefault.so,_ZN7android19joinDeviceTypeAddrsERKNSt3__16vectorINS_19AudioDeviceTypeAddrENS0_9allocatorIS2_EEEES7_,
Keep 13,14,libaudiopolicyenginedefault.so,_ZN7android20AudioProductStrategy22attributesMatchesScoreE18audio_attributes_tS1_,
Keep 13,14,libaudiopolicyenginedefault.so,_ZN7android34getAudioDeviceOutLeAudioUnicastSetEv,
Keep 13,14,libaudiopolicyenginedefault.so,_ZNK7android21VolumeGroupAttributes12matchesScoreERK18audio_attributes_t,
Keep 13,14,libaudiopolicyenginedefault.so,_ZTVN7android21VolumeGroupAttributesE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android10mediautils9TimeCheckC1ENSt3__117basic_string_viewIcNS2_11char_traitsIcEEEEONS2_8functionIFvbfEEENS2_6chrono8durationIxNS2_5ratioILl1ELl1000000000EEEEESF_b,
Keep 13,14,libaudiopolicyservice.so,_ZN7android10mediautils9TimeCheckD1Ev,
Keep 13,14,libaudiopolicyservice.so,_ZN7android11AudioEffect3setEPK12audio_uuid_sS3_iRKNS_2wpINS0_20IAudioEffectCallbackEEE15audio_session_tiRKNS_19AudioDeviceTypeAddrEbb,
Keep 13,14,libaudiopolicyservice.so,_ZN7android11AudioSystem16audioPolicyReadyEv,
Keep 13,14,libaudiopolicyservice.so,_ZN7android11AudioSystem23setRequestedLatencyModeEi20audio_latency_mode_t,
Keep 13,14,libaudiopolicyservice.so,_ZN7android11AudioSystem24getSupportedLatencyModesEiPNSt3__16vectorI20audio_latency_mode_tNS1_9allocatorIS3_EEEE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android11AudioSystem32addSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android11AudioSystem35removeSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android18AudioPolicyManagerC1ERKNS_2spIKNS_17AudioPolicyConfigEEEONSt3__110unique_ptrINS_15EngineInterfaceENS7_8functionIFvPS9_EEEEEPNS_26AudioPolicyClientInterfaceE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android23accessUltrasoundAllowedERKNS_7content22AttributionSourceStateE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android26requestSpatializerPriorityEii,
Keep 13,14,libaudiopolicyservice.so,_ZN7android28callAudioInterceptionAllowedERKNS_7content22AttributionSourceStateE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android31legacy2aidl_AudioProfile_commonERKNS_2spINS_12AudioProfileEEEb,
Keep 13,14,libaudiopolicyservice.so,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media5audio6common11AudioDeviceE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android34aidl2legacy_AudioMode_audio_mode_tENS_5media5audio6common9AudioModeE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android34aidl2legacy_AudioUuid_audio_uuid_tERKNS_5media5audio6common9AudioUuidE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEERKNS_5media5audio6common20AudioHalEngineConfigE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEES8_,
Keep 13,14,libaudiopolicyservice.so,_ZN7android36aidl2legacy_AudioDevice_audio_deviceERKNS_5media5audio6common11AudioDeviceEP15audio_devices_tPNSt3__112basic_stringIcNS8_11char_traitsIcEENS8_9allocatorIcEEEE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android36aidl2legacy_AudioPatchFw_audio_patchERKNS_5media12AudioPatchFwE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android36aidl2legacy_AudioUsage_audio_usage_tENS_5media5audio6common10AudioUsageE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android36legacy2aidl_audio_patch_AudioPatchFwERK11audio_patch,
Keep 13,14,libaudiopolicyservice.so,_ZN7android37legacy2aidl_audio_port_v7_AudioPortFwERK13audio_port_v7,
Keep 13,14,libaudiopolicyservice.so,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media5audio6common11AudioConfigEb,
Keep 13,14,libaudiopolicyservice.so,_ZN7android38aidl2legacy_AudioSource_audio_source_tENS_5media5audio6common11AudioSourceE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_configb,
Keep 13,14,libaudiopolicyservice.so,_ZN7android38legacy2aidl_audio_source_t_AudioSourceE14audio_source_t,
Keep 13,14,libaudiopolicyservice.so,_ZN7android44legacy2aidl_audio_direct_mode_t_int32_t_maskE19audio_direct_mode_t,
Keep 13,14,libaudiopolicyservice.so,_ZN7android46aidl2legacy_AudioAttributes_audio_attributes_tERKNS_5media5audio6common15AudioAttributesE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android46legacy2aidl_audio_attributes_t_AudioAttributesERK18audio_attributes_t,
Keep 13,14,libaudiopolicyservice.so,_ZN7android47aidl2legacy_AudioConfigBase_audio_config_base_tERKNS_5media5audio6common15AudioConfigBaseEb,
Keep 13,14,libaudiopolicyservice.so,_ZN7android47aidl2legacy_AudioPortConfigFw_audio_port_configERKNS_5media17AudioPortConfigFwEPi,
Keep 13,14,libaudiopolicyservice.so,_ZN7android47aidl2legacy_AudioStreamType_audio_stream_type_tENS_5media5audio6common15AudioStreamTypeE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android47legacy2aidl_audio_config_base_t_AudioConfigBaseERK17audio_config_baseb,
Keep 13,14,libaudiopolicyservice.so,_ZN7android49aidl2legacy_AudioFormatDescription_audio_format_tERKNS_5media5audio6common22AudioFormatDescriptionE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android49aidl2legacy_AudioOffloadInfo_audio_offload_info_tERKNS_5media5audio6common16AudioOffloadInfoE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android49legacy2aidl_audio_format_t_AudioFormatDescriptionE14audio_format_t,
Keep 13,14,libaudiopolicyservice.so,_ZN7android49legacy2aidl_audio_latency_mode_t_AudioLatencyModeE20audio_latency_mode_t,
Keep 13,14,libaudiopolicyservice.so,_ZN7android50aidl2legacy_AudioDeviceDescription_audio_devices_tERKNS_5media5audio6common22AudioDeviceDescriptionE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android50legacy2aidl_audio_devices_t_AudioDeviceDescriptionE15audio_devices_t,
Keep 13,14,libaudiopolicyservice.so,_ZN7android51legacy2aidl_audio_channel_mask_t_AudioChannelLayoutE20audio_channel_mask_tb,
Keep 13,14,libaudiopolicyservice.so,_ZN7android65aidl2legacy_AudioMixerAttributesInternal_audio_mixer_attributes_tERKNS_5media28AudioMixerAttributesInternalE,
Keep 13,14,libaudiopolicyservice.so,_ZN7android65legacy2aidl_audio_mixer_attributes_t_AudioMixerAttributesInternalERK22audio_mixer_attributes,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media11AudioPortFwE,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media12AudioPatchFwE,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media12AudioPortSysE,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media15AudioPortExtSysE,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media17AudioPolicyConfigE,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media17AudioPortConfigFwE,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media18AudioPortConfigSysE,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media18AudioPortMixExtSysE,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media19SurroundSoundConfigE,
Keep 13,14,libaudiopolicyservice.so,_ZTVN7android5media21AudioPortDeviceExtSysE,
Keep 13,14,libmedia.so,_ZTVN7android5media16MicrophoneInfoFwE,
Keep 14 without old Binder,12,libmediautils.so,_ZN7android7content2pm21IPackageManagerNative11asInterfaceERKNS_2spINS_7IBinderEEE,LIBBINDER
Keep 14 without old Binder,14,libaaudio_internal.so,_ZN7android10AudioTrack3setE19audio_stream_type_tj14audio_format_t20audio_channel_mask_tm20audio_output_flags_tRKNS_2wpINS0_19IAudioTrackCallbackEEEiRKNS_2spINS_7IMemoryEEEb15audio_session_tNS0_13transfer_typeEPK20audio_offload_info_tRKNS_7content22AttributionSourceStateEPK18audio_attributes_tbfi,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZN7android11AudioRecord3setE14audio_source_tj14audio_format_t20audio_channel_mask_tmRKNS_2wpINS0_20IAudioRecordCallbackEEEjb15audio_session_tNS0_13transfer_typeE19audio_input_flags_tjiPK18audio_attributes_ti28audio_microphone_direction_tfi,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZN7android11AudioSystem17getMmapPolicyInfoENS_5media5audio6common19AudioMMapPolicyTypeEPNSt3__16vectorINS3_19AudioMMapPolicyInfoENS5_9allocatorIS7_EEEE,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZN7android11AudioSystem29getAAudioHardwareBurstMinUsecEv,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZN7android49aidl2legacy_AudioFormatDescription_audio_format_tERKNS_5media5audio6common22AudioFormatDescriptionE,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZN7android49legacy2aidl_audio_format_t_AudioFormatDescriptionE14audio_format_t,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZNK7android10AudioTrack12getHalFormatEv,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZNK7android10AudioTrack16getHalSampleRateEv,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZNK7android10AudioTrack18getHalChannelCountEv,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZNK7android10PlayerBase19triggerPortIdUpdateEi,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZNK7android11AudioRecord12getHalFormatEv,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZNK7android11AudioRecord16getHalSampleRateEv,
Keep 14 without old Binder,14,libaaudio_internal.so,_ZNK7android11AudioRecord18getHalChannelCountEv,
Keep 14 without old Binder,14,libaaudioservice.so,_ZN7android11AudioSystem24getAAudioMixerBurstCountEv,
Keep 14 without old Binder,14,libaudiohal.so,_ZN7android5media15AudioHalVersion14readFromParcelEPKNS_6ParcelE,
Keep 14 without old Binder,14,libaudiohal.so,_ZNK7android5media15AudioHalVersion13writeToParcelEPNS_6ParcelE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android18dumpMixerBehaviorsERKNSt3__13setI22audio_mixer_behavior_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android20DeviceDescriptorBase14supportsFormatE14audio_format_t,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android20DeviceDescriptorBase18readFromParcelableERKNS_5media11AudioPortFwE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android20DeviceDescriptorBaseC2ERKNS_19AudioDeviceTypeAddrERKNSt3__16vectorI14audio_format_tNS4_9allocatorIS6_EEEE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android35aidl2legacy_AudioPort_audio_port_v7ERKNS_5media5audio6common9AudioPortEb,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android37legacy2aidl_audio_port_v7_AudioPortFwERK13audio_port_v7,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android49aidl2legacy_AudioFormatDescription_audio_format_tERKNS_5media5audio6common22AudioFormatDescriptionE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android8AudioMix13setExcludeUidEj,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android8AudioMix16setExcludeUserIdEi,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android9AudioPort18readFromParcelableERKNS_5media11AudioPortFwE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZN7android9AudioPort8setFlagsEj,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZNK7android12AudioProfile6equalsERKNS_2spIS0_EEb,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZNK7android20DeviceDescriptorBase4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiPKcb,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZNK7android22AudioMixMatchCriterion18isExcludeCriterionEv,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZNK7android8AudioMix13hasUserIdRuleEb,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZNK7android9AudioPort4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiPKcb,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZTVN7android5media11AudioPortFwE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZTVN7android5media12AudioPortSysE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZTVN7android5media15AudioPortExtSysE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZTVN7android5media17AudioPortConfigFwE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZTVN7android5media18AudioPortConfigSysE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZTVN7android5media18AudioPortMixExtSysE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZTVN7android5media21AudioPortDeviceExtSysE,
Keep 14 without old Binder,14,libaudiopolicycomponents.so,_ZThn144_NK7android20DeviceDescriptorBase17toAudioPortConfigEP17audio_port_configPKS1_,
Keep 14 without old Binder,14,libaudiopolicyenginedefault.so,_ZN7android19deviceTypesToStringERKNSt3__13setI15audio_devices_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,
Keep 14 without old Binder,14,libaudiopolicyenginedefault.so,_ZN7android19joinDeviceTypeAddrsERKNSt3__16vectorINS_19AudioDeviceTypeAddrENS0_9allocatorIS2_EEEES7_,
Keep 14 without old Binder,14,libaudiopolicyenginedefault.so,_ZN7android20AudioProductStrategy22attributesMatchesScoreE18audio_attributes_tS1_,
Keep 14 without old Binder,14,libaudiopolicyenginedefault.so,_ZN7android34getAudioDeviceOutLeAudioUnicastSetEv,
Keep 14 without old Binder,14,libaudiopolicyenginedefault.so,_ZNK7android21VolumeGroupAttributes12matchesScoreERK18audio_attributes_t,
Keep 14 without old Binder,14,libaudiopolicyenginedefault.so,_ZTVN7android21VolumeGroupAttributesE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android10mediautils9TimeCheckC1ENSt3__117basic_string_viewIcNS2_11char_traitsIcEEEEONS2_8functionIFvbfEEENS2_6chrono8durationIxNS2_5ratioILl1ELl1000000000EEEEESF_b,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android10mediautils9TimeCheckD1Ev,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android11AudioEffect3setEPK12audio_uuid_sS3_iRKNS_2wpINS0_20IAudioEffectCallbackEEE15audio_session_tiRKNS_19AudioDeviceTypeAddrEbb,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android11AudioSystem16audioPolicyReadyEv,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android11AudioSystem23setRequestedLatencyModeEi20audio_latency_mode_t,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android11AudioSystem24getSupportedLatencyModesEiPNSt3__16vectorI20audio_latency_mode_tNS1_9allocatorIS3_EEEE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android11AudioSystem32addSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android11AudioSystem35removeSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android18AudioPolicyManagerC1ERKNS_2spIKNS_17AudioPolicyConfigEEEONSt3__110unique_ptrINS_15EngineInterfaceENS7_8functionIFvPS9_EEEEEPNS_26AudioPolicyClientInterfaceE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android23accessUltrasoundAllowedERKNS_7content22AttributionSourceStateE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android26requestSpatializerPriorityEii,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android28callAudioInterceptionAllowedERKNS_7content22AttributionSourceStateE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android31legacy2aidl_AudioProfile_commonERKNS_2spINS_12AudioProfileEEEb,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media5audio6common11AudioDeviceE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android34aidl2legacy_AudioMode_audio_mode_tENS_5media5audio6common9AudioModeE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android34aidl2legacy_AudioUuid_audio_uuid_tERKNS_5media5audio6common9AudioUuidE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEERKNS_5media5audio6common20AudioHalEngineConfigE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEES8_,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android36aidl2legacy_AudioDevice_audio_deviceERKNS_5media5audio6common11AudioDeviceEP15audio_devices_tPNSt3__112basic_stringIcNS8_11char_traitsIcEENS8_9allocatorIcEEEE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android36aidl2legacy_AudioPatchFw_audio_patchERKNS_5media12AudioPatchFwE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android36aidl2legacy_AudioUsage_audio_usage_tENS_5media5audio6common10AudioUsageE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android36legacy2aidl_audio_patch_AudioPatchFwERK11audio_patch,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android37legacy2aidl_audio_port_v7_AudioPortFwERK13audio_port_v7,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media5audio6common11AudioConfigEb,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android38aidl2legacy_AudioSource_audio_source_tENS_5media5audio6common11AudioSourceE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_configb,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android38legacy2aidl_audio_source_t_AudioSourceE14audio_source_t,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android44legacy2aidl_audio_direct_mode_t_int32_t_maskE19audio_direct_mode_t,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android46aidl2legacy_AudioAttributes_audio_attributes_tERKNS_5media5audio6common15AudioAttributesE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android46legacy2aidl_audio_attributes_t_AudioAttributesERK18audio_attributes_t,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android47aidl2legacy_AudioConfigBase_audio_config_base_tERKNS_5media5audio6common15AudioConfigBaseEb,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android47aidl2legacy_AudioPortConfigFw_audio_port_configERKNS_5media17AudioPortConfigFwEPi,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android47aidl2legacy_AudioStreamType_audio_stream_type_tENS_5media5audio6common15AudioStreamTypeE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android47legacy2aidl_audio_config_base_t_AudioConfigBaseERK17audio_config_baseb,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android49aidl2legacy_AudioFormatDescription_audio_format_tERKNS_5media5audio6common22AudioFormatDescriptionE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android49aidl2legacy_AudioOffloadInfo_audio_offload_info_tERKNS_5media5audio6common16AudioOffloadInfoE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android49legacy2aidl_audio_format_t_AudioFormatDescriptionE14audio_format_t,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android49legacy2aidl_audio_latency_mode_t_AudioLatencyModeE20audio_latency_mode_t,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android50aidl2legacy_AudioDeviceDescription_audio_devices_tERKNS_5media5audio6common22AudioDeviceDescriptionE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android50legacy2aidl_audio_devices_t_AudioDeviceDescriptionE15audio_devices_t,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android51legacy2aidl_audio_channel_mask_t_AudioChannelLayoutE20audio_channel_mask_tb,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android65aidl2legacy_AudioMixerAttributesInternal_audio_mixer_attributes_tERKNS_5media28AudioMixerAttributesInternalE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZN7android65legacy2aidl_audio_mixer_attributes_t_AudioMixerAttributesInternalERK22audio_mixer_attributes,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media11AudioPortFwE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media12AudioPatchFwE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media12AudioPortSysE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media15AudioPortExtSysE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media17AudioPolicyConfigE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media17AudioPortConfigFwE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media18AudioPortConfigSysE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media18AudioPortMixExtSysE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media19SurroundSoundConfigE,
Keep 14 without old Binder,14,libaudiopolicyservice.so,_ZTVN7android5media21AudioPortDeviceExtSysE,
Keep 14 without old Binder,14,libmedia.so,_ZTVN7android5media16MicrophoneInfoFwE,
Keep 15,14,aaudio-aidl-cpp.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,aaudio-aidl-cpp.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,aaudio-aidl-cpp.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,aaudio-aidl-cpp.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,android.hardware.power-V4-cpp.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,android.hardware.power-V4-cpp.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,android.hardware.power-V4-cpp.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,android.hardware.power-V4-cpp.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,capture_state_listener-aidl-cpp.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,capture_state_listener-aidl-cpp.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,capture_state_listener-aidl-cpp.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,capture_state_listener-aidl-cpp.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,effect-aidl-cpp.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,effect-aidl-cpp.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,effect-aidl-cpp.so,_ZNK7android6Parcel26readOutVectorSizeWithCheckEmPi,LIBBINDER
Keep 15,14,effect-aidl-cpp.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,framework-permission-aidl-cpp.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,framework-permission-aidl-cpp.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,framework-permission-aidl-cpp.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,framework-permission-aidl-cpp.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,lib-platform-compat-native-api.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,lib-platform-compat-native-api.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,lib-platform-compat-native-api.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,lib-platform-compat-native-api.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,libaaudio_internal.so,_ZN7android10AudioTrack3setE19audio_stream_type_tj14audio_format_t20audio_channel_mask_tm20audio_output_flags_tRKNS_2wpINS0_19IAudioTrackCallbackEEEiRKNS_2spINS_7IMemoryEEEb15audio_session_tNS0_13transfer_typeEPK20audio_offload_info_tRKNS_7content22AttributionSourceStateEPK18audio_attributes_tbfi,
Keep 15,14,libaaudio_internal.so,_ZN7android11AudioRecord3setE14audio_source_tj14audio_format_t20audio_channel_mask_tmRKNS_2wpINS0_20IAudioRecordCallbackEEEjb15audio_session_tNS0_13transfer_typeE19audio_input_flags_tjiPK18audio_attributes_ti28audio_microphone_direction_tfi,
Keep 15,14,libaaudio_internal.so,_ZN7android11AudioSystem17getMmapPolicyInfoENS_5media5audio6common19AudioMMapPolicyTypeEPNSt3__16vectorINS3_19AudioMMapPolicyInfoENS5_9allocatorIS7_EEEE,
Keep 15,14,libaaudio_internal.so,_ZN7android11AudioSystem29getAAudioHardwareBurstMinUsecEv,
Keep 15,14,libaaudio_internal.so,_ZN7android49aidl2legacy_AudioFormatDescription_audio_format_tERKNS_5media5audio6common22AudioFormatDescriptionE,
Keep 15,14,libaaudio_internal.so,_ZN7android49legacy2aidl_audio_format_t_AudioFormatDescriptionE14audio_format_t,
Keep 15,14,libaaudio_internal.so,_ZNK7android10AudioTrack12getHalFormatEv,
Keep 15,14,libaaudio_internal.so,_ZNK7android10AudioTrack16getHalSampleRateEv,
Keep 15,14,libaaudio_internal.so,_ZNK7android10AudioTrack18getHalChannelCountEv,
Keep 15,14,libaaudio_internal.so,_ZNK7android10PlayerBase19triggerPortIdUpdateEi,
Keep 15,14,libaaudio_internal.so,_ZNK7android11AudioRecord12getHalFormatEv,
Keep 15,14,libaaudio_internal.so,_ZNK7android11AudioRecord16getHalSampleRateEv,
Keep 15,14,libaaudio_internal.so,_ZNK7android11AudioRecord18getHalChannelCountEv,
Keep 15,14,libaaudioservice.so,_ZN7android11AudioSystem24getAAudioMixerBurstCountEv,
Keep 15,14,libaudiohal.so,_ZN7android5media15AudioHalVersion14readFromParcelEPKNS_6ParcelE,
Keep 15,14,libaudiohal.so,_ZNK7android5media15AudioHalVersion13writeToParcelEPNS_6ParcelE,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android18dumpMixerBehaviorsERKNSt3__13setI22audio_mixer_behavior_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android20DeviceDescriptorBase14supportsFormatE14audio_format_t,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android20DeviceDescriptorBase18readFromParcelableERKNS_5media11AudioPortFwE,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android20DeviceDescriptorBaseC2ERKNS_19AudioDeviceTypeAddrERKNSt3__16vectorI14audio_format_tNS4_9allocatorIS6_EEEE,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android35aidl2legacy_AudioPort_audio_port_v7ERKNS_5media5audio6common9AudioPortEb,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android37legacy2aidl_audio_port_v7_AudioPortFwERK13audio_port_v7,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android49aidl2legacy_AudioFormatDescription_audio_format_tERKNS_5media5audio6common22AudioFormatDescriptionE,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android8AudioMix13setExcludeUidEj,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android8AudioMix16setExcludeUserIdEi,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android9AudioPort18readFromParcelableERKNS_5media11AudioPortFwE,
Keep 15,14,libaudiopolicycomponents.so,_ZN7android9AudioPort8setFlagsEj,
Keep 15,14,libaudiopolicycomponents.so,_ZNK7android12AudioProfile6equalsERKNS_2spIS0_EEb,
Keep 15,14,libaudiopolicycomponents.so,_ZNK7android20DeviceDescriptorBase4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiPKcb,
Keep 15,14,libaudiopolicycomponents.so,_ZNK7android22AudioMixMatchCriterion18isExcludeCriterionEv,
Keep 15,14,libaudiopolicycomponents.so,_ZNK7android8AudioMix13hasUserIdRuleEb,
Keep 15,14,libaudiopolicycomponents.so,_ZNK7android9AudioPort4dumpEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEiPKcb,
Keep 15,14,libaudiopolicycomponents.so,_ZTVN7android5media11AudioPortFwE,
Keep 15,14,libaudiopolicycomponents.so,_ZTVN7android5media12AudioPortSysE,
Keep 15,14,libaudiopolicycomponents.so,_ZTVN7android5media15AudioPortExtSysE,
Keep 15,14,libaudiopolicycomponents.so,_ZTVN7android5media17AudioPortConfigFwE,
Keep 15,14,libaudiopolicycomponents.so,_ZTVN7android5media18AudioPortConfigSysE,
Keep 15,14,libaudiopolicycomponents.so,_ZTVN7android5media18AudioPortMixExtSysE,
Keep 15,14,libaudiopolicycomponents.so,_ZTVN7android5media21AudioPortDeviceExtSysE,
Keep 15,14,libaudiopolicycomponents.so,_ZThn144_NK7android20DeviceDescriptorBase17toAudioPortConfigEP17audio_port_configPKS1_,
Keep 15,14,libaudiopolicyenginedefault.so,_ZN7android19deviceTypesToStringERKNSt3__13setI15audio_devices_tNS0_4lessIS2_EENS0_9allocatorIS2_EEEE,
Keep 15,14,libaudiopolicyenginedefault.so,_ZN7android19joinDeviceTypeAddrsERKNSt3__16vectorINS_19AudioDeviceTypeAddrENS0_9allocatorIS2_EEEES7_,
Keep 15,14,libaudiopolicyenginedefault.so,_ZN7android20AudioProductStrategy22attributesMatchesScoreE18audio_attributes_tS1_,
Keep 15,14,libaudiopolicyenginedefault.so,_ZN7android34getAudioDeviceOutLeAudioUnicastSetEv,
Keep 15,14,libaudiopolicyenginedefault.so,_ZNK7android21VolumeGroupAttributes12matchesScoreERK18audio_attributes_t,
Keep 15,14,libaudiopolicyenginedefault.so,_ZTVN7android21VolumeGroupAttributesE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android10mediautils9TimeCheckC1ENSt3__117basic_string_viewIcNS2_11char_traitsIcEEEEONS2_8functionIFvbfEEENS2_6chrono8durationIxNS2_5ratioILl1ELl1000000000EEEEESF_b,
Keep 15,14,libaudiopolicyservice.so,_ZN7android10mediautils9TimeCheckD1Ev,
Keep 15,14,libaudiopolicyservice.so,_ZN7android11AudioEffect3setEPK12audio_uuid_sS3_iRKNS_2wpINS0_20IAudioEffectCallbackEEE15audio_session_tiRKNS_19AudioDeviceTypeAddrEbb,
Keep 15,14,libaudiopolicyservice.so,_ZN7android11AudioSystem16audioPolicyReadyEv,
Keep 15,14,libaudiopolicyservice.so,_ZN7android11AudioSystem23setRequestedLatencyModeEi20audio_latency_mode_t,
Keep 15,14,libaudiopolicyservice.so,_ZN7android11AudioSystem24getSupportedLatencyModesEiPNSt3__16vectorI20audio_latency_mode_tNS1_9allocatorIS3_EEEE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android11AudioSystem32addSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android11AudioSystem35removeSupportedLatencyModesCallbackERKNS_2spINS0_29SupportedLatencyModesCallbackEEE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android18AudioPolicyManagerC1ERKNS_2spIKNS_17AudioPolicyConfigEEEONSt3__110unique_ptrINS_15EngineInterfaceENS7_8functionIFvPS9_EEEEEPNS_26AudioPolicyClientInterfaceE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android23accessUltrasoundAllowedERKNS_7content22AttributionSourceStateE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android26requestSpatializerPriorityEii,
Keep 15,14,libaudiopolicyservice.so,_ZN7android28callAudioInterceptionAllowedERKNS_7content22AttributionSourceStateE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android31legacy2aidl_AudioProfile_commonERKNS_2spINS_12AudioProfileEEEb,
Keep 15,14,libaudiopolicyservice.so,_ZN7android34aidl2legacy_AudioDeviceTypeAddressERKNS_5media5audio6common11AudioDeviceE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android34aidl2legacy_AudioMode_audio_mode_tENS_5media5audio6common9AudioModeE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android34aidl2legacy_AudioUuid_audio_uuid_tERKNS_5media5audio6common9AudioUuidE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEERKNS_5media5audio6common20AudioHalEngineConfigE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android35loadApmEngineLibraryAndCreateEngineERKNSt3__112basic_stringIcNS0_11char_traitsIcEENS0_9allocatorIcEEEES8_,
Keep 15,14,libaudiopolicyservice.so,_ZN7android36aidl2legacy_AudioDevice_audio_deviceERKNS_5media5audio6common11AudioDeviceEP15audio_devices_tPNSt3__112basic_stringIcNS8_11char_traitsIcEENS8_9allocatorIcEEEE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android36aidl2legacy_AudioPatchFw_audio_patchERKNS_5media12AudioPatchFwE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android36aidl2legacy_AudioUsage_audio_usage_tENS_5media5audio6common10AudioUsageE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android36legacy2aidl_audio_patch_AudioPatchFwERK11audio_patch,
Keep 15,14,libaudiopolicyservice.so,_ZN7android37legacy2aidl_audio_port_v7_AudioPortFwERK13audio_port_v7,
Keep 15,14,libaudiopolicyservice.so,_ZN7android38aidl2legacy_AudioConfig_audio_config_tERKNS_5media5audio6common11AudioConfigEb,
Keep 15,14,libaudiopolicyservice.so,_ZN7android38aidl2legacy_AudioSource_audio_source_tENS_5media5audio6common11AudioSourceE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android38legacy2aidl_audio_config_t_AudioConfigERK12audio_configb,
Keep 15,14,libaudiopolicyservice.so,_ZN7android38legacy2aidl_audio_source_t_AudioSourceE14audio_source_t,
Keep 15,14,libaudiopolicyservice.so,_ZN7android44legacy2aidl_audio_direct_mode_t_int32_t_maskE19audio_direct_mode_t,
Keep 15,14,libaudiopolicyservice.so,_ZN7android46aidl2legacy_AudioAttributes_audio_attributes_tERKNS_5media5audio6common15AudioAttributesE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android46legacy2aidl_audio_attributes_t_AudioAttributesERK18audio_attributes_t,
Keep 15,14,libaudiopolicyservice.so,_ZN7android47aidl2legacy_AudioConfigBase_audio_config_base_tERKNS_5media5audio6common15AudioConfigBaseEb,
Keep 15,14,libaudiopolicyservice.so,_ZN7android47aidl2legacy_AudioPortConfigFw_audio_port_configERKNS_5media17AudioPortConfigFwEPi,
Keep 15,14,libaudiopolicyservice.so,_ZN7android47aidl2legacy_AudioStreamType_audio_stream_type_tENS_5media5audio6common15AudioStreamTypeE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android47legacy2aidl_audio_config_base_t_AudioConfigBaseERK17audio_config_baseb,
Keep 15,14,libaudiopolicyservice.so,_ZN7android49aidl2legacy_AudioFormatDescription_audio_format_tERKNS_5media5audio6common22AudioFormatDescriptionE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android49aidl2legacy_AudioOffloadInfo_audio_offload_info_tERKNS_5media5audio6common16AudioOffloadInfoE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android49legacy2aidl_audio_format_t_AudioFormatDescriptionE14audio_format_t,
Keep 15,14,libaudiopolicyservice.so,_ZN7android49legacy2aidl_audio_latency_mode_t_AudioLatencyModeE20audio_latency_mode_t,
Keep 15,14,libaudiopolicyservice.so,_ZN7android4base13StringAppendFEPNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEEPKcz,
Keep 15,14,libaudiopolicyservice.so,_ZN7android50aidl2legacy_AudioDeviceDescription_audio_devices_tERKNS_5media5audio6common22AudioDeviceDescriptionE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android50legacy2aidl_audio_devices_t_AudioDeviceDescriptionE15audio_devices_t,
Keep 15,14,libaudiopolicyservice.so,_ZN7android51legacy2aidl_audio_channel_mask_t_AudioChannelLayoutE20audio_channel_mask_tb,
Keep 15,14,libaudiopolicyservice.so,_ZN7android65aidl2legacy_AudioMixerAttributesInternal_audio_mixer_attributes_tERKNS_5media28AudioMixerAttributesInternalE,
Keep 15,14,libaudiopolicyservice.so,_ZN7android65legacy2aidl_audio_mixer_attributes_t_AudioMixerAttributesInternalERK22audio_mixer_attributes,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media11AudioPortFwE,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media12AudioPatchFwE,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media12AudioPortSysE,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media15AudioPortExtSysE,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media17AudioPolicyConfigE,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media17AudioPortConfigFwE,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media18AudioPortConfigSysE,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media18AudioPortMixExtSysE,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media19SurroundSoundConfigE,
Keep 15,14,libaudiopolicyservice.so,_ZTVN7android5media21AudioPortDeviceExtSysE,
Keep 15,14,libbinder_ndk.so,_ZN7android7IBinder8withLockERKNSt3__18functionIFvvEEE,LIBBINDER
Keep 15,14,libbinder_ndk.so,_ZNK7android12ProcessState19isThreadPoolStartedEv,LIBBINDER
Keep 15,14,libbinder_ndk.so,_ZNK7android6Parcel14dataBufferSizeEv,LIBBINDER
Keep 15,14,libcamera_client.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,libcamera_client.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,libcamera_client.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,libcamera_client.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,libgui.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,libgui.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,libgui.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,libgui.so,_ZNK7android6Parcel26readOutVectorSizeWithCheckEmPi,LIBBINDER
Keep 15,14,libgui.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,libmedia.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,libmedia.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,libmedia.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,libmedia.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,libmedia.so,_ZTVN7android5media16MicrophoneInfoFwE,
Keep 15,14,libmedia_omx.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,libmedia_omx.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,libmedia_omx.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,libmedia_omx.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,libpermission.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,libpermission.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,libpermission.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,libpermission.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,libpowermanager.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,libpowermanager.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,libpowermanager.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,libpowermanager.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,libsensorprivacy.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,libsensorprivacy.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,libsensorprivacy.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,libsensorprivacy.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,libvibrator.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,libvibrator.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,libvibrator.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,libvibrator.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,mediametricsservice-aidl-cpp.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,mediametricsservice-aidl-cpp.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,mediametricsservice-aidl-cpp.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,mediametricsservice-aidl-cpp.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,packagemanager_aidl-cpp.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,packagemanager_aidl-cpp.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,packagemanager_aidl-cpp.so,_ZNK7android6Parcel18enforceNoDataAvailEv,LIBBINDER
Keep 15,14,packagemanager_aidl-cpp.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
Keep 15,14,spatializer-aidl-cpp.so,_ZN7android6binder10atrace_endEm,LIBBINDER
Keep 15,14,spatializer-aidl-cpp.so,_ZN7android6binder12atrace_beginEmPKc,LIBBINDER
Keep 15,14,spatializer-aidl-cpp.so,_ZNK7android6binder6Status15writeOverParcelEPNS_6ParcelE,LIBBINDER
```

</details>
