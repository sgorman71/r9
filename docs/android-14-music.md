# M5.1 · FiiO Music and ROM property decisions

**[M5.2](#m52-app-trial) launched the signed M/R/S release 3.3.6. Playback remains open.** The native dependency check found no missing direct imports. The integrated M4 image lacks both the package and the stock USB event path identified below. Copying the guest property overlay would also make an app-facing property unreadable to the ordinary target-33 app domain.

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

The ten external names appear on the public list. The separate legacy armeabi fallback was outside this check. GNU readelf warned about local symbol ordering in the ARM64 libsacd.so and libeqLib.so dynamic symbol tables. Retain those diagnostics. This check does not run the linker, JNI initialization, late library loads, graphics, decoder or audio hardware. These static findings apply only to 3.2.3.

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

**Android 14 installed FiiO Music 3.3.6 and displayed SplashActivity. App playback and app volume remain unverified.** This was an ordinary user installation in a disposable guest. The ROM still contains no player.

### Input and identity

The stock 3.2.3 APK above failed with `INSTALL_PARSE_FAILED_NO_CERTIFICATES`. Its CERT.SF declares v2 signing, but the signing block footer is absent. Stock, staging and guest bytes matched. Preserve that input for the offline audit only.

For playback testing use the M/R/S release in [FiiO's download post](https://forum.fiio.com/note/showNoteContent.do?id=202105071626425774349). Save the [vendor APK](https://fiio-file.fiio.net/FiiOMusicAndroidM3.3.6.apk) privately. Keep package verification enabled.

| Check | Result |
|---|---|
| File | 126,969,016 bytes, ZIP CRC and signing block footer checks passed |
| APK SHA-256 | `3145981e40181a32e4a5377bb4dd8465d329c474514f7286a95dc47ecbb031e3` |
| CERT.RSA certificate SHA-256 | `12fb5c45c5d5ed5dd4e8c91f8ff8eb9f3da3714d80d25c9a536966b31937c85a`, matches the stock certificate |
| Package | com.fiio.music 3.3.6 (120), min SDK 21, target 36, arm64-v8a |
| Guest | UID 10107, `u:r:untrusted_app:s0:c107,c256,c512,c768` |

Android launched PID 16217 and retained the installation across a framework restart. PID 22398 brought SplashActivity back to the foreground. The shell grant of READ_MEDIA_AUDIO returned zero, but AppOps reported `ignore` after restart. Neither publication attempt returned a usable MediaStore row. The second direct file VIEW returned zero and displayed the splash activity again. There was no verified player session or matching WAV at the sink.

### Independent speaker volume

The old media_session setter returned success but left the speaker at 5. The [guest shell](../scripts/framework-guest/music.sh) now uses the pinned Android 14 IAudioService.setStreamVolume transaction 12 with stream 3, flags 0 and caller com.android.shell. Recheck the transaction against framework.jar if the GSI changes. Read back each index independently with media_session before playing the [native reference](android-14-audio.md).

| Request | Readback | Measured linear gain |
|---|---|---|
| 5 | 5 of 15 | 0.023646 |
| 10 | 10 of 15 | 0.189453 |

Both reference tracks wrote 48,000 frames. Two 32-frame excerpts at each level matched the stereo pattern in the same 24-bit software sink process. The measured ratio was 8.01×. This establishes a gain change for the reference stream only. The app trial lost the framework before the second readback.

### Stability and next decision

- The music profile replaces the unavailable QTI HAL in the guest manifest and init overlay with a [test endpoint](../scripts/framework-guest/gatekeeper.c). It registers and returns unsupported for every request. Android's gatekeeperd and LockSettingsService remain in use. The earlier null GateKeeper setup crash did not recur. This provides no authentication, secure storage or hardware validation. Never ship this endpoint.
- A prior AudioFlinger createTrack timeout waited on PackageManagerNative's playback capture query. The guest now waits after unlock and checks package and audio service readiness. Neither reference track timed out. This limited result leaves concurrent install and playback untested.
- The first system server reached phase 1000. ART verification of the APK timed out after 570 seconds. The watchdog later reported a blocked PackageManager handler for 630 seconds and killed PID 1772. The stack was already polling when captured, so the link between these events is uncertain.
- The next system server reached phase 1000 and unlocked user 0. PID 18463 then crashed in MediaPlayer.prepare during charging feedback. MediaPlayerService reported extractor loss. Three media.extractor tombstones (587, 14838, 14943) show minijail's SIGSYS handler during the libcutils memfd probe in ashmem_create_region. The matching ARM64 libcutils build (ID b119f3ec018d1aa904c49ef644fb4d52) loads syscall 279 (memfd_create) at 0x13c44 before the call at 0x13c4c. The guest forces sys.use_memfd=true. Neither the top-level system nor vendor mediaextractor.policy lists this syscall. Two crashes predate the first player launch. The software codec also logged denied memfd writes. These are separate from the earlier AudioFlinger timeout.

Prioritize the guest shared-memory compatibility issue with a short MediaPlayer WAV test under enforcement. Confirm extractor survival and sample delivery before another full install. Then verify MediaStore size and content, the app's effective read access, a FiiO-owned playing session and WAV gain at both indices. Keep the watchdog and signature checks active. No physical testing.

### Replay and evidence

Use the [M4 controls](android-14-m1-mac.md) and a fresh output directory. The music profile uses the virtual display, software Canvas, software KeyMint and software audio sink with SELinux enforcing and VNDK 31. The guest has no network adapter. Allow up to 8,100 seconds. Keep the APK, 264 MiB lab disk and logs private. Omit the last argument for a 96 MiB reference-only lab disk.

```bash
out=inbox/music-replay
bash scripts/framework-guest/run.sh inbox/m4 inbox/lab/tools "$out" music \
    inbox/m4-controls/android inbox/m52b/336.apk
python3 -B tests/test-r9-startup.py "$out/log"
```

After `R9MUSIC menu`, send one diagnostic at a time from a second terminal and wait for its completion marker.

```bash
printf 'appops\n' >inbox/music-replay/controls
printf 'media\n' >inbox/music-replay/controls
printf 'state\n' >inbox/music-replay/controls
```

Review `music` in report.json. The startup tests require reference gain, GateKeeper registration and, when supplied, package installation and splash display. Check `extractor_memfd_sigsys_pids`, system server terminations and `wav_gain_step` separately. A passing startup suite cannot certify playback.

The 8,100-second run ended at its configured limit. All four M4 image hashes matched and the 1 MiB backing file remained zero. Private log SHA-256 was `2b5dc0b2c46c4e6c14bd6469f1845fc7f711e7b88de1845d69adf921d59e9c3e`.
