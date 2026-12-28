# Stock platform and image inputs

[Port index](../README.md) · Research record

This is the original Android 12 survey. Free space, SELinux state and slot contents describe that observation only. DSU service availability was queried without installing an image. The later experiment used a modified system on A. Use the [build chapter](../01-build.md) for the current path.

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

**Historical development input** · [Google’s Android 14 QPR1 ARM64 AOSP image without GMS](https://developer.android.com/topic/generic-system-image/releases). This older image is a compatibility probe, not a security upgrade or a distributable product.

- File — `aosp_arm64-exp-UQ1A.231205.015-11084887-e291b838.zip`
- Published SHA-256 — `e291b838f9e2786eb44c952ca25469745c8085cf91611397d7f620136b48c086`
- Downloaded from Google and verified against the published digest. Offline extraction yielded a 2,059,816,960-byte system image with extents, ARM32 and ARM64 support, VNDK 31 and the audio 6.0 adapter. Keep the archive and extracted files out of Git.
- **Checked for this Google fixture** — Archive hash, image size and format, both architectures, VNDK 31, audio 6.0 adapter and SELinux mapping are recorded in [section 7.1](07-audio-interface.md#71-input-and-baseline-checks). The [guest matrix tests](18-vintf.md#181-guest-matrix-tests) cover the pinned XML combinations.
- **Still open** — Recheck the final build, including partition fit, signing and rollback metadata, active product and system_ext contents, boot trust, policy, runtime compatibility and recovery. Treat missing support or an inconclusive result as a stop.

## 3. What a generic system image would change

| Layer | Direct evidence | Porting implication |
|---|---|---|
| Kernel | The test R9 runs the reviewed RGB boot image. | Treat this as the Android 12 baseline. Verify app permissions and LED behavior anew. RGB Lab 0.4 explicitly allowlists two build IDs and will reject a generic Android 14 build. Do not weaken the existing production check. |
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

### Framework dependencies

Android 12 AudioFlinger imports AudioSystem::setCodecParam and the R9 audio client exposes both setCodecParam and getCodecParam through its adapters. The Android 14 versions lack these names. The R9’s fiio.output.device.change and fiioOutputMode markers are also absent from their corresponding Android 14 components. Trace what calls these methods, which modes rely on them and how they affect hardware state before designing a compatibility layer. They are investigation leads, not proof of a particular playback failure.

A static match does not validate linker namespace access, dynamic loading, C++ object layout, Binder transactions, configuration files, SELinux, or DSP behavior. These are independent scenarios using candidate paths, not live boot tests. Do not infer safe volume, routing, bit-perfect output, DSD, MQA, USB DAC, Bluetooth or HDMI functionality. No image was flashed. A nonpersistent boot and reliable return path remain unverified.

## 6. Trial decision

The original DSU proposal was superseded. See [return and storage](../02-boot-storage.md) and [publication gates](../03-signing-release.md) before considering any experiment.
