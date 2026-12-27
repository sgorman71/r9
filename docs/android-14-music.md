# M5.1 · FiiO Music and ROM property decisions

**The [M5.2 app trial](#m52-app-trial) found a package signing blocker.** The native dependency check found no missing direct imports. The integrated M4 image lacks both the package and the stock USB event path identified below. Copying the guest property overlay would also make an app-facing property unreadable to the ordinary target-33 app domain.

The initial M5.1 audit was an offline investigation using the [pinned inputs](../scripts/r9-inputs.json), the [resolved stage](android-14-resolution.md), M4 and archived M5 evidence. The initial audit did not install or execute the APK. The ROM, VNDK 31 and guest policy are unchanged.

## Package findings

The [reader](../scripts/r9-music.py) verified the stock system image and inspected /system/app/FiiOMusic/FiiOMusic.apk. APK SHA-256 is `2704b852a68bb081c9d9ded77a8167a6097c125ed6e35e7ece1962337a70d9f4`.

- Package com.fiio.music 3.2.3, version code 94, minimum SDK 21 and target SDK 33. No shared UID or mandatory uses-library or uses-native-library declaration. That does not establish signing compatibility or privileged access.
- The manifest requests READ_MEDIA_AUDIO. Verify access to a disposable MediaStore track under Android 14 at runtime. The legacy storage flag and requests for broad storage or mount access do not establish permission grants.
- Both principal R9 ABIs carry native code. The check resolves each strong dynamic import by name and version against exports of its direct DT_NEEDED providers, including the flattened runtime in system_ext. It uses the M4 public library list for external providers. Counts are per-library unique imports summed across the ABI.

| ABI | Bundled libraries | External libraries | Strong imports | Unmatched |
|---|---:|---:|---:|---:|
| arm64-v8a | 19 | 10 | 1,692 | 0 |
| armeabi-v7a | 19 | 10 | 1,771 | 0 |

The ten external names appear on the public list. The separate legacy armeabi fallback was outside this check. GNU readelf warned about local symbol ordering in the ARM64 libsacd.so and libeqLib.so dynamic symbol tables. Retain those diagnostics. This check does not run the linker, JNI initialization, late library loads, graphics, decoder or audio hardware. Successful package launch and playback remain unverified.

## What connects the player to the ROM

The [pinned DEX checks](../tests/test-r9-music.py) inspect specific call sites in the original archives. They distinguish a literal reference from a call. They cannot establish that a branch runs or that Android accepts it.

1. Stock services.jar contains UsbHostManager calls to SystemProperties.set with fiio.sys.ctrl values 3 on attach and 2 on removal. The stock init clauses select usbin_ctrl and usbout_ctrl respectively. Values 0 and 1 select different performance branches. Do not grant an app general access to this selector.
2. The [replacement scripts](../scripts/r9-services.py) maintain CD state and send insert, eject and change_state actions. Music's MediaPlayerService.onCreate adds those three actions to an IntentFilter and calls registerReceiver. Its onReceive implementation compares the same actions. Delivery requires the receiver to be running.
3. Music references sys.fiio.cd.state during CD initialization and fiio.vehicle.mode in the media service. Both sites call a helper that uses reflection on android.os.Build.getString. Hidden API enforcement and the actual app domain are separate runtime questions. The static evidence cannot establish a successful read.
4. Stock Settings contains writers for vehicle mode, diagnostics and factory initialization. ModeSelection's UsbDacMode writes fiio.ssusb.mode, fiio.ssusb.speed and fiio.stop.uac.user. CD attach and USB DAC mode are separate flows.

The property scan covered 15 trigger keys, the aggregate CD key and four pensir presence keys. It found seven matching archive members in stock across AboutFiio, FiiOMusic, ModeSelection, services.jar, Settings and SystemUI. It found none in M4 under the [scanner's coverage limits](android-14-fiio-services.md#receiver-investigation). Literal scans exclude shell and init text, dynamically constructed keys and nested APEX payloads. No equivalent Android 14 producer has been demonstrated.

## ROM decision by property

The [earlier framework run](android-14-startup.md#fiio-property-compatibility) rejected 21 clauses across 15 names. The temporary overlay fixed parsing. A separate host compile added only framework.cil to the resolved vendor policy, with neverallow assertions enabled. Its binary SHA-256 was `6066b0e3103ce5f660aee4e35afffa2619c074d1be4967963b54112745db8e88`. All 299 existing service and probe decisions still matched. They do not cover Music.

For a normal target-33 install the M4 platform mapping points to untrusted_app_32 unless a more specific rule applies. The control log shows vendor_init denied reading fiio.vehicle.mode as default_prop. The app domain could read that type. Under the proposed guest label r9_trigger_prop, vendor_init could read and could not set it, but the app lost read access. The existing r9_cd_prop also denied the app read access. The same read gaps were observed for untrusted_app, platform_app, priv_app, system_app and system_server. These are SELinux decisions, independent of Android API checks.

| Keys | Candidate treatment |
|---|---|
| fiio.vehicle.mode | Retain the exact trigger only with a dedicated state interface, a verified Settings or system producer and a constrained reader path. Avoid sharing the generic trigger type with unrelated controls. |
| fiio.sys.ctrl and sys.fiio.cd.* | Preserve the CD service-owned state in M4. Restore a trusted, filtered USB event source for CD devices. Keep per-device state private. Evaluate exposing only aggregate status to Music after confirming runtime need. |
| fiio.stop.uac.user, fiio.ssusb.mode, fiio.ssusb.speed | Track with USB DAC integration. Verify a trusted mode controller and accepted values before enabling hardware writes. |
| fiio.output.logs | Keep logging off by default. Use a bounded diagnostic trigger only if a trusted caller is required. The guest stop injection is test instrumentation. |
| fiio.start.numservice, vendor.fiio.check.* and pensir.check.file.* | Preserve the vendor-side presence-only design if inventory is retained. Publish four boolean inputs before starting the consumer, validate all four before publishing results and test missing or late values. The current class-main start can race the probe. Do not ship the guest wrapper as factory provisioning. |
| fiio.init.service, fiio.do.master.clear, fiio.handle.files, fiio.factory.restart.wifi, fiio.factory.restart.bt | Keep separate from normal playback. Gate factory-only actions and their writers on a reviewed requirement. Never run cleanup as a compatibility test. |
| fiio.enable_shutdown_charger | Exclude the original action from automatic migration. The stock clause attempts to make a block device and a charging control world-writable. Review separately before enabling any equivalent function. |
| persist.gesture.wakeup and persist.fiio.headset.debug | Defer to input and headset validation. Keep debug behavior disabled. |

For each retained action carry forward exact contexts and narrow vendor_init observation, with a separate decision for the producer. Omit or gate unsupported RC clauses in the candidate. Do not ship all 15 keys as one writable group. Keep the existing vendor.fiio.factory.pending gate separate from inventory. Do not restore serial exports, metadata writes, automatic ADB, diagnostic USB changes or broad access to vendor persist. Exclude guest display, synthetic power, KeyMint, fake audio and timing overrides.

## Replay and stop condition

Run offline from the checkout root with [private inputs](android-14-m1-mac.md). Use the local pinned compiler path. The original workspace uses inbox/m2-tools/usr/bin/secilc. The test runs the native audit internally. Run the reader separately only when the JSON detail is needed.

```bash
set -euo pipefail
umask 077
python3 -B tests/test-r9-music.py inbox/run1 inbox/m4 inbox/final-a inbox/lab/tools/usr/bin/secilc
python3 -B scripts/r9-service-consumers.py inbox/run1 inbox/m4 --properties inbox/final-a >inbox/music-properties.json
```

## M5.2 app trial

**Installation blocked before launch.** Android 14 Package Manager rejected the unmodified FiiO Music 3.2.3 APK with `INSTALL_PARSE_FAILED_NO_CERTIFICATES`. Its `META-INF/CERT.SF` declares `X-Android-APK-Signed: 2`, but the APK signing block footer is absent before the ZIP central directory. The stock system image, private staging file and guest copy contained identical bytes. All ZIP entries passed their CRC checks. The [offline audit](../scripts/r9-music.py) now flags the missing block. This structural check cannot verify a signer.

The guest never assigned a FiiO Music app domain or started the player. Media permission, media access, app playback, app volume and CD event delivery remain unverified. The next app trial requires an intact vendor-signed standalone APK compatible with the R9. Keep signature verification enabled. Record its origin, version, signer and hash before updating the guest input pin and size. There is no value in another cold boot with the current package.

### Independent volume result

The [native reference client](android-14-audio.md) used the speaker route and the guest software sink. Android accepted the volume commands. The readback and measured amplitude did not change.

| STREAM_MUSIC request | Readback | Measured linear gain |
|---|---|---|
| 5 | 5 of 15 | 0.023646 |
| 10 | 5 of 15 | 0.023646 |

The paired reference test observed the same gain before and after unlock. A later run also reported 5 after a volume-up key and a relative increase. AudioService reported an unmuted speaker at index 5. Investigate the framework volume request and policy handling before attributing the failure to the adapter. No physical volume or DAC was exercised.

### Guest limitations

- The first installer command supplied an extra dash that Android rejected. The corrected guest waits for unlock and uses a private local installer file. The alternative stdin command supplies the size alone.
- During installation the first system server crashed in LockSettingsService when `IGateKeeperService.reportDeviceSetupComplete()` was called on a null interface. A running gatekeeperd process did not establish service availability. The guest started a second system server, reached phase 1000 again and returned the certificate error on retry.
- One reference attempt hit an AudioFlinger createTrack timeout and audioserver restarted. Later attempts delivered the reference pattern. Treat both service failures as stability issues.
- The final capture used SELinux enforcement and VNDK 31. The virtual machine exposed its power state file read-only to prevent kernel suspend without a wake source. This caused expected init ownership and mode errors for that file. All four M4 hashes and the zero backing file were unchanged after stopping QEMU. The private serial log SHA-256 is `b6c2bdd235c435f0d4f4c649efb4194911eed9b89d0e6917da8e2e4f8f4cd8db`.

### Replay and evidence

The following command reproduces the negative trial with the [M4 controls](android-14-m1-mac.md). The profile uses the virtual display, software rendering, software KeyMint, scoped audio adapter and a private 264 MiB guest disk. It allows up to 8,100 seconds. Keep the disk, APK, logs and reports private.

```bash
out=inbox/music/replay
bash scripts/framework-guest/run.sh inbox/m4 inbox/lab/tools "$out" music \
    inbox/m4-controls/android inbox/m52-music/FiiOMusic.apk
python3 -B tests/test-r9-startup.py "$out/log"
```

The [guest script](../scripts/framework-guest/music.sh) checks the package path before automatic launch, requests only READ_MEDIA_AUDIO and attempts a MediaStore WAV with distinct stereo counters. A direct file URI is a diagnostic fallback. The fixed serial menu is available at `R9MUSIC menu` while QEMU is running. For example, from another terminal in the same workspace use

```bash
printf 'package\n' >inbox/music/replay/controls
printf 'reference\n' >inbox/music/replay/controls
```

Wait for each completion marker. Inspect `music.install_failures`, `music.process_starts`, `music.app_domains`, `music.readbacks` and `music.samples` in report.json. A reference sample or a successful startup test does not establish app playback. Require an active FiiO process and its playback session, the WAV pattern at the sink and distinct verified volumes with corresponding gain changes.
