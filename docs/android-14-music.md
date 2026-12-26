# M5.1 · FiiO Music and ROM property decisions

**Keep M5.1 open.** Stock FiiO Music is a candidate for a private, unprivileged package trial. The native dependency check found no missing direct imports. The integrated M4 image lacks both the package and the stock USB event path identified below. Copying the guest property overlay would also make an app-facing property unreadable to the ordinary target-33 app domain.

This was an offline investigation using the [pinned inputs](../scripts/r9-inputs.json), the [resolved stage](android-14-resolution.md), M4 and archived M5 evidence. No APK was executed, installed, re-signed or published. The ROM, VNDK 31 and guest policy are unchanged.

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

Stop before another cold boot of unchanged M4. It contains no Music package. The [candidate handoff](android-14-fiio-candidate.md#m52-handoff) has staged the unmodified APK privately. For the next justified integrated run, record package acceptance, assigned domain, startup, media permission and read failures, and request playback of a known local test signal through the M5.2 software path. Capture a specific denial or successful stream before considering a policy change. Neither hardware output nor USB device operation is authorized.
