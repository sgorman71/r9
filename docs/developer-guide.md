# RGB Lab developer guide

[Owner overview](../README.md) · [Installation and rollback limits](installation-guide.md) · [Lighting interface](#lighting-interface) · [Hardware results](#what-worked-on-hardware)

The only release target is the FiiO R9 November 2024 Android 12 beta. Android 10 remains a historical reference for driver development and regression testing. Treat app installation, offline kernel builds and hardware flashing as separate operations.

## Build and install the apps

Use one authorized USB R9 with `adb` on your PATH and Bash. The installer also recognizes the earlier Android 10 test build. It installs apps only. A separate compatible kernel is required for custom lighting.

Run all commands from the repository root. From a source checkout, configure the [app build environment](../app/README.md) and run these commands first. Skip this block when using the prebuilt app bundle.

```sh
bash scripts/build-lab.sh --test
bash scripts/build-lab.sh
bash scripts/build-shortcut.sh
bash tests/test-install-apps.sh
```

From the repository or extracted app bundle, run `bash scripts/install-apps.sh`. To keep an existing RGB Lab installation unchanged, run `bash scripts/install-apps.sh --shortcut-only`. Android requires a matching signing key to update an installed app.

When Android has no native Settings launcher entry, the script installs a separate **Settings** gear that opens the system homepage. It requests no permissions. The script skips the shortcut when a native entry exists and stops on an unknown query result. It does not remove an existing shortcut. After a factory reset, rerun the installer. To remove just the gear, run `adb -d uninstall io.github.sgorman71.r9settings`.

## Build and test the kernel

Choose the guide matching your separately supplied stock boot image. Both builders run locally without connecting to the R9.

- [Android 10 firmware 1.0.6](../kernel/android-10/README.md) was tested on one device.
- [Android 12 November 2024 beta](../kernel/android-12/README.md) was tested on the same device.

For the release target, use the [installation guide appendix](advanced-installation.md#build-the-android-12-image-from-source) to extract the exact stock boot image. Use a fresh output path. These commands run offline.

```sh
python3 -B kernel/android-12/build.py inbox/a12-stock-boot.img inbox/a12-rgb-test.img
python3 -B tests/test-rgb-android-12.py inbox/a12-stock-boot.img inbox/a12-rgb-test.img
```

Expect five passing groups. Compare the output against the [Android 12 image hashes](../kernel/android-12/README.md#reproduce-the-build). The [driver review](../kernel/android-12/README.md#driver-review) documents the patch boundaries and simulation limits.

Each builder rejects the other version’s input. Firmware and APKs are excluded from this repository.

- [Architecture](architecture.md) explains the command format and driver changes.
- [Hardware findings](hardware-findings.md) distinguishes observations from open questions.
- [Firmware compatibility](firmware-compatibility.md) identifies the builds examined.
- [Recovery limits](recovery.md) records the tested fallback and its limits.

See the [backlog](../backlog.md) for next steps and [working agreements](../AGENTS.md) before contributing.

## What worked on hardware

### Android 12 beta

On one R9, RGB Lab 0.4 changed only the knob during the pink verification. With Auto enabled, both zones followed Symfonium artwork during normal audio playback. See the [slot B trial](hardware-findings.md#android-12-rgb-trial-on-slot-b) for the exact scope of the test.

### Historical Android 10 color tests

The test device ran firmware 1.0.6, build `eng.FiiO.20260625.025021`. Stock Android accepted preset numbers through two lighting controls. The experimental kernel added tagged RGB values to the same controls. We sent commands through ADB and observed the following results without rebooting between pairs.

| Knob requested | Knob observed | Strip requested | Strip observed |
| --- | --- | --- | --- |
| Hot pink `#FF69B4` | Pink / pink-purple | Turquoise `#40E0D0` | Turquoise |
| Lavender `#B57EDC` | Light purple | Coral `#FF7F50` | Coral |
| Lime `#BFFF00` | Yellow | Deep violet `#5800A8` | Deep violet |
| Warm white `#FFDFB5` | Neutral white | Cool white `#C9E2FF` | Cool white |
| Preset 0 | Red | Preset 7 | Gold / orange |

The strip stayed in Rhythm mode. These are visual observations, not measurements of effective bit depth, color accuracy or long-term stability. The difference between requested and observed colors motivates separate calibration tests for each zone.

## Lighting interface

FiiO's Settings app and RGB Lab share the existing kernel controls. The UM800x driver translates a factory preset into three color components. The experimental build also accepts a tagged value and sends its color components through the existing controller routine.

| Zone | Android sysfs path |
| --- | --- |
| Volume knob | `/sys/devices/platform/leds_common_module/led_color` |
| Light strip | `/sys/devices/platform/leds_common_module/led_2_color` |

The stock mapping observed on both zones is 0 red, 1 blue, 2 cyan, 3 purple, 4 yellow, 5 white, 6 green, 7 orange/gold and 8 Rainbow. The earlier pink-only trial temporarily replaced preset 7. The dynamic build restores it.

On the **dynamic build only**, encode channels from 0 to 255 as `0x01000000 | (R << 16) | (G << 8) | B` and send the resulting integer as decimal text. The high byte is a tag. For example, `#123456` becomes `17970262`. Tagged black is `16777216`. Plain zero still selects red. Do not assume stock firmware supports custom colors.

RGB Lab writes directly from its Android app account. After the knob-only confirmation test it writes to the selected zones on user input. The last accepted command wins, including commands from FiiO. With Auto enabled, a new playing track or changed cover can trigger another write.

## Compatibility and evidence

| Firmware | Evidence | Limit |
| --- | --- | --- |
| Android 10, 1.0.6, kernel 4.14.163-perf | Dynamic RGB booted on B. Stock A booted separately. Equalizer and Settings showed no recorded crashes in the test. | One device, ADB and standalone control |
| Android 10, 1.0.4 | Static pink experiment booted. Equalizer and Settings failed to open a newer shared database. | Historical experiment only |
| Android 12 beta, build `eng.FiiO.20241105.121144`, kernel 4.19.157-perf | Reproduced the port offline and passed five test groups, including the same 2,057 RGB cases. | RGB booted and both lights followed artwork. Rollback remains unverified. The beta predates 1.0.6. |

The 1.0.6 prototype and the migrated implementation passed four offline test groups, including 2,057 simulated color cases, legacy behavior, image integrity and rejection of the wrong input. An independent review found no blocking defects. The tests modeled controller calls and delay counts. They did not measure LED output.

### Historical Android 10 SHA-256 hashes

These identify extracted boot images, not complete update ZIPs. They are recorded for reproduction and do not establish vendor approval.

| Android 10 firmware 1.0.6 image | SHA-256 |
| --- | --- |
| Stock | `acfb0165873de7ccd66fca055aed90c247d8b12d68b48e14d58c727e38dc12f0` |
| Dynamic RGB test | `29130624f8d666de8632bc0a8bae2d4a97814dd1f24c9f9372f71e88f56c7a7f` |

## Recovery limits

The last hardware trial ran the Android 12 RGB kernel on B. A previously held stock Android 10 1.0.6 and has not been booted since migration. Recheck before relying on this layout. Recovery Fastboot (`fastbootd`) successfully switched slots. Bootloader Fastboot rejected temporary boot and slot selection on this unit. Returning from an unbootable kernel through physical recovery has not been demonstrated.

Both slots share user data. Switching slots cannot undo a database migration. A full FiiO update can replace the inactive boot image and other firmware components. The local updater accepted the older beta timestamp on the test device. No Android 12 rollback procedure has been verified.

## References

- [FiiO R9 lighting controls](https://www.fiio.com/newsinfo/891478.html)
- [FiiO R9 firmware releases](https://forum.fiio.com/phoneNote/showNoteContent.do?id=202401061433420269244)
- [Android A/B updates](https://source.android.com/docs/core/ota/ab)
- [Android userspace Fastboot](https://source.android.com/docs/core/architecture/bootloader/fastbootd)

## Guided kit

The current release is [kit 4](https://github.com/sgorman71/r9/releases/tag/v0.4-kit.4). Its standalone APK and kit must contain identical signed RGB Lab bytes matching the checksum in `scripts/install.sh`. Older releases are immutable historical downloads.

The three launchers share one Bash workflow. Run `bash tests/test-installer.sh` from the repository root for offline simulations. Run `bash tests/test-install-apps.sh` with the shortcut APK built. No connected device is required. The simulations use fake tools and hashes and do not establish hardware or Windows compatibility.

Stage a fresh kit outside Git with these relative paths. Preserve executable permissions on the Mac launcher.

- `scripts/install.sh`, `scripts/install-tools.sh`, `scripts/install.command`, `scripts/install.bat`, `scripts/install-apps.sh`
- `installation-guide.md`, `advanced-installation.md` and `recovery.md` from `docs/`
- `app/build/rgb-lab.apk` and `settings-shortcut/build/settings-shortcut.apk`
- `a12-stock-boot.img` and `a12-rgb.img` from the verified release
- `a12-metadata.bin` extracted as in [manual step 4](advanced-installation.md#4-install-fiios-stock-android-12-beta-from-a) from the verified FiiO ZIP

The metadata is the first 88,405 bytes of the signed payload. The Android 10 path checks both it and the user-supplied ZIP before use. Keep the original firmware ZIP, SDK tools and signing keys outside the kit. Recheck the pinned file hashes in `scripts/install.sh` against the actual signed release artifacts before packaging. Use a fresh folder to test extraction and check that all three launchers find the same files. Do not publish a kit until the applicable redistribution rights and hardware tests are reviewed.


Both launchers look for installed Android tools in their own platform-tools directory, on PATH and in standard SDK locations. Downloads require confirmation and use Google Platform Tools 35.0.2. When changing versions, verify each OS archive independently and update both scripts and the setup tests. Keep downloaded binaries out of Git. Run `python3 -B tests/test-platform-tools.py` and `python3 -B tests/test-app-updater.py` for the offline checks.
