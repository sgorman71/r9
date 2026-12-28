# 07 · Google Play, connectivity and package decisions

[Coordinator](00-integration.md) · [FiiO Settings and services](06-fiio-experience.md) · [Trial record](../docs/android-14-handoff.md#google-services-on-a)

**One owner sign-in, catalog visit, player download and app launch succeeded on A.** The existing APKs on shared userdata took precedence as updated system apps with identical hashes. Four Play services startup crashes remained. Clean setup, certification, updates and long-term stability are open. The subsequent return to Android 12 B required a clean start. Never plan around trial accounts or preserved app data.

## Keep the cellular overlay

The earlier phone watchdog problem had a smaller remedy than removing `com.android.phone`. Preserve the signed, immutable, code-free product resource overlay at `/product/overlay/R9Cellular.apk`. [The builder](../scripts/r9-m6-telephony.py) targets `android` from `org.sgorman71.r9.cellularoverlay` on API 34. Only `config_voice_capable`, `config_sms_capable` and `config_mobile_data_capable` change to false. It checks the original values, IDs, lack of overlayable groups and exact APK structure. Recheck product overlay configuration on any new base.

- [Physical A](../docs/android-14-handoff.md#physical-cellular-overlay-trial) registered the phone service and finished boot animation at 23.754 s. On one boot, 32 checks from uptime 43.60 to 1010.62 s saw the same phone, system server, launcher, SystemUI and audio server processes. No slot1 waits, phone deaths or ANRs were observed, against 44 ANRs by 945 s previously. A separate native init abort recurred. Do not fold that into a phone fix.
- Preserve product's original 402 entries, including security attributes. The added APK was root-owned 0644, system_file. Check ext4, the changed product descriptor, both AVB levels and the effective values after boot. The isolated cellular trial digest was `cc46a364fba7e77c0b34a8513d65c5886fc94acf3499dce99ab53beef1524dc4`. Later Google images have different digests.
- Repeat the baseline for at least 16 minutes on the integrated build with user interaction, startup and wake. Record both process restarts and ANR counts. Confirm user unlock, Wi-Fi validation and normal media control.

The [package dependency audit](../docs/android-14-handoff.md#dependency-audit) covered 144 standalone APKs and 143 package IDs. Four other packages shared the phone UID. Telecom requested a phone-declared permission. Ten APK or framework DEX sources mentioned phone. Only Dialer, Messaging and Camera2 respectively declared DIAL, SMS_DELIVER and IMAGE_CAPTURE in that scan. Emulator multidisplay shared the system UID. Check secure element and NFC together. Recheck shared UIDs, providers, libraries, declared permissions, package visibility, intent resolution, APEX, native and dynamic callers before removal.

CameraService found zero cameras while the port exposed a camera app and flashlight tile. Compare feature XML, actual camera IDs, flash capability and default and persisted Quick Settings tiles. Hide unsupported affordances with a tested fallback for capture callers. Verify after setup, upgrade and reboot. Avoid sweeping package deletions based on names alone.

## Google integration

**Reproduce the final policy directly.** The older trials explain failure modes. Repeating their writes is unnecessary. The extracted stock Play Store failed standalone signature checks. Use the [pinned Android 14 ARM64 source archive](https://github.com/MindTheGapps/14.0.0-arm64/releases/tag/MindTheGapps-14.0.0-arm64-20250203_200051) only as an approved private input. SHA-256 is `6e1c3616862ce5b33e2b96074f86ae846eb1351a26a980e1ed140f8a7e7a4fd6`. No installer ran. Independently verify APK signatures for API 34 against the respective stock fingerprints and the [builder's exact APK hashes](../scripts/r9-m6-google.py). Do not substitute signatures. Packaging or redistribution needs separate review.

| APK and package | Version code | Partition and location | Matched privileged requests | Explicit grants |
|---|---:|---|---:|---:|
| GmsCore · com.google.android.gms | 232518044 | system · /system/priv-app/GmsCore | 98 | 9 |
| GoogleServicesFramework · com.google.android.gsf | 34 | system_ext · /priv-app/GoogleServicesFramework relative to partition root | 18 | 4 |
| Phonesky · com.android.vending | 83662520 | system_ext · /priv-app/Phonesky relative to partition root | 35 | 9 |

The removable-only trial failed because READ_DEVICE_CONFIG required signature or preinstallation. The three APKs totaled about 218 MiB against roughly 31 MiB free on product, 197 MiB on system and 129 MiB on system_ext at that point. Recompute margins on the merged build. Keep each `etc/permissions/privapp-permissions-r9-google.xml` on the partition owning its APKs. The final XML decisions were 22 grants and 129 explicit denials out of 151 matched requests, excluding automatic grants. This differs from the original archive's 153 listed requests.

| Trial | Decision and outcome |
|---|---|
| 1 | Sixteen grants. Preinstallation resolved READ_DEVICE_CONFIG. Store device-policy queries and a Play services permission listener failed. |
| 2 | Added MANAGE_USERS to Store and OBSERVE_GRANT_REVOKE_PERMISSIONS to Play services. Store reached its unauthenticated activity. Eight Play services crashes involved users, subscriptions and location hardware. |
| 3 | Added MANAGE_USERS, READ_PRIVILEGED_PHONE_STATE and LOCATION_HARDWARE to Play services. Five user-query crashes persisted. Its own XML allowed MANAGE_USERS while Services Framework denied it. The effective shared UID lacked it. |
| 4 | Changed only the Framework MANAGE_USERS denial to a grant. Reused trial-three system. Only the system_ext descriptor changed in the child. User-query failures cleared. Store reached its unauthenticated activity in 457 ms. Four other Play services crashes remained through 122.96 s. User later saw a spinner, then the catalog and installed a player. |

**Check effective shared-UID permissions.** A package XML entry alone misled trial three. Review the necessity and exposure of cross-user management, device identifiers, location hardware and package installation. Keep WRITE_SECURE_SETTINGS denied pending independent review. Classify the four remaining crashes separately, two Safety Center queries, one domain-verification query and an ActiveUnlockInitHandler secure-settings write. Check their stacks and actual feature dependencies before proposing any grant. Verify the authenticator, domain verification handling, absence of Store ANRs and account flows on a clean, separately approved test. The owner handles credentials. Never record tokens or include account state in a ZIP.

### Offline regression and reconstruction

From the repository root with private inputs matching the original Mac layout, run the tests without targeting a device.

```sh
tool=../java/sdk/android-15/aapt2
base=inbox/m6-telephony
python3 -B tests/test-r9-m6-telephony.py "$tool" "$base/framework-res.apk"
python3 -B tests/test-r9-m6-google.py "$base" inbox/m6-google/perm.json "$tool"
```

The [overlay tests](../tests/test-r9-m6-telephony.py) check deterministic builds and malformed inputs. The [Google tests](../tests/test-r9-m6-google.py) check partition placement, grants, denials, altered files and collisions. For reconstruction, choose fresh output paths. Never point these steps at the live device.

```sh
umask 077
python3 -B scripts/r9-m6-telephony.py "$tool" "$base/framework-res.apk" "$base/new-unsigned.apk"
python3 -B scripts/r9-m6-google.py stage "$base" inbox/m6-google/perm.json "$tool" inbox/m6-google/rebuild
```

These are **separate** tasks. The unsigned overlay output is not inserted by the Google command. The latter consumes the already integrated cellular base, its pinned `verified-inputs.json`, system and system_ext images, `play/release.zip`, three APKs and a sorted JSON map of privileged permission definitions from API 34. It copies 1184 MiB and 1344 MiB respectively into unsigned raw working images and stages debugfs commands. In the isolated builder, hash-check and unpack payload.tar into a fresh private directory. Check both filesystems read-only before and after applying the corresponding command file to each copy. Repeat the Google command with `verify` replacing `stage` to compare trees, ownership, modes and labels. The helper does not sign or flash. Hand the resulting trees and changes to the coordinator for signing and integration. A changed framework or baseline requires renewed comparisons and reviewed pins.

The fourth A trial combined vbmeta digest was `9d5913f1ad17ec2a13ed29df3f264b60cb50e8c4485e562060e1cf99b1428b90`. It identified the development chain. No raw readback, verified installer trust or current certification follows from it. Reconcile the selected package paths, versions and effective grants on every proposed release. Validate authorized owner sign-in, download, launch, Play services and app updates, reboot, network loss and recovery. Keep a documented path without proprietary payloads if distribution is unresolved.

## Ethernet

**A working cable was connected, EthernetService existed, and no eth0 was tracked.** Stock Settings had a hardware enable step and a UI. A had no equivalent page and the setting was unset. Do not treat a running service, a Wi-Fi validated network or a switch widget as evidence of wired connectivity.

1. Compare stock `config_fiio_show_ethernet`, `TopLevelEthernetPreferenceController`, `EthernetSettings`, `EthernetDialog` and boot restore. In the 12 Settings DEX `EthernetEnabler.onSwitchChanged` at `0x3bab88` saves Settings.Global `ethernet_on` as 2 enabled or 1 disabled. It invokes `CommonUtils.fiioConfigEthernet` at `0x3bc360`. The latter uses `Ethernet=enable` or `Ethernet=disable` on `/sys/devices/virtual/misc/fiio_control/misc_config`. These are stock observations. The trial did not issue hardware writes.
2. Identify controller enumeration, driver binding, power state, real interface name, framework interface matching, service permissions and SELinux labels before choosing a replacement. A missing kernel interface and a framework tracking failure require different fixes. Review a narrowly authorized service for the exact operation. Do not expose arbitrary commands to a shared misc control.
3. Require an owner-approved trial with wired carrier, DHCP address, gateway, DNS and validated traffic **on Ethernet**. Check cable removal and replug, switch off/on, preference persistence, cold start, wake, Wi-Fi fallback and recovery. Confirm route identity without exposing the owner's network details.

## Other integration checks

- **Wi-Fi, Bluetooth and USB.** A validated Wi-Fi once. Recheck discovery and reconnect after idle. Confirm Bluetooth HCI, A2DP source/sink, codec changes, USB host and USB DAC separately. Investigate [missing QCC and Sigma Miracast providers and the Quectel extension](research/18-vintf.md#183-other-services-and-feature-risks) against actual clients before adding or removing anything.
- **Locale and time.** English (United States) and America/New_York persisted across a reboot with automatic clock sync on and automatic time zone off. Verify the user can set language, region and zone through Settings, daylight-saving transitions and location preferences independently. Keep the owner's selections out of global image defaults.
- **Personal setup.** KDE Connect, Remote Media on the Mac, MacroDroid and Symfonium backups are owner acceptance tasks. Re-pair only with consent. Verify discovery, transfer, media metadata and reconnect after reboot. Never sweep hardware volume. Confirm MacroDroid folder permissions and the daily export with a protected restore and matching local/downloaded hash before claiming Drive backup success. Do not ship personal backups, pairing keys, background exemptions or notification grants. Android 12 setup work is separate from Android 14 validation.
