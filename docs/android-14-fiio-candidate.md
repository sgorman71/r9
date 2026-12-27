# M5.1 · Selective ROM changes and Music staging

**Status.** The [integrated offline candidate work](#integrated-offline-candidate) adds a boot image configured for enforcing SELinux and signer-scoped RGB Lab. Full hardware readiness remains open. The earlier opt-in ROM builder generates a filtered USB optical event source, ordered factory presence checks and narrow property contexts. The small ARM64 guest passed the recorder test. M5.1 remains open pending integrated Android init, service and app evidence. No device or USB passthrough was used.

## Candidate scope

The [builder](../scripts/r9-image.py) accepts an optional `--fiio-libc` path to the pinned ARM64 Android runtime. Without this option the M4 path stays intact. The [stager](../scripts/fiio/rom.py) applies the same changes to the verified M4 file set. The original four images remain read-only. The private stage contains ten changed or added files under rom/, their Android ownership, modes, labels and hashes in stage.json, and an unmodified APK alongside that directory. It is a review and test input, never a flash package.

| Path or behavior | Decision |
|---|---|
| Diagnostics | Keep the existing log start and stop actions. Label only fiio.output.logs as an exact 0 or 1 switch. Vendor init may observe it. No new app writer, logging request or persistent logging grant was added. |
| Inventory | After its existing pending-marker check, the vendor probe publishes four boolean presence values then a completion marker. numservice is disabled for automatic class startup. The ready trigger starts it after the probe. It validates all four values before writing any pensir result. No serial contents, metadata writes, ADB enablement or USB configuration changes are carried over from the old script. |
| CD insert and eject | A dedicated vendor process publishes a three-bit optical presence mask. Both CD scripts read the mask and check the matching character device. Insertion rechecks after the existing delay. The old shared performance selector is no longer an event channel. |
| Unverified controls | Omit the other 19 original clauses from the 21 rejected FiiO clauses. This leaves vehicle mode, USB DAC mode, radio restart, performance, factory commands, gesture and headset control paths without those triggers. The existing conditional factory-pending gate remains separate. Both the shutdown-charger action and the independent boot-time chmod of the raw block device are removed. This is not a complete review of stock boot permissions. |

No blanket guest trigger type, simulated display, KeyMint, AC state, audio substitution or timeout override is part of the candidate changes. Vehicle mode retains its existing property mapping. CD state remains private. Verify Music's real app identity, hidden API behavior and need for aggregate state before exposing any new reader. The [Music investigation](android-14-music.md) identifies separate stock producers for CD handling and USB DAC mode.

## USB trust boundary

The [ARM64 event service](../scripts/fiio/events.c) replaces the role of the missing stock UsbHostManager property writes for CD detection. Android init starts it as system in a separate vendor domain after boot completion. It subscribes to directory events before scanning the three supported slots. It rescans on sg0–sg2 creation, removal or rename, and on notification overflow. It reads fixed kernel sysfs links and SCSI type files. Only a USB path with type 5 qualifies. It never opens an sg device, passes a path from a sender into a command or accepts app broadcasts. An unchanged mask produces no additional write during a service lifetime.

The only new property write for this process is vendor.fiio.cd.mask, an exact enum from 0 through 7. Unknown values stop the consumers. The [policy](../scripts/fiio/properties.cil) keeps private slot selection separate from the CD scripts' state and the inventory probe. The compiled candidate passed the original 299 service decisions and targeted checks including denial of raw device access, generic property writes and app writes to the new controls. The two original CD scripts retain separate service identities. Rapid changes while both services are active and the actual R9 sysfs topology still need evidence.

## What ran

- Verified the pinned inputs and compared the candidate against the system and vendor population callbacks before ext4 serialization. All ten files matched byte for byte, including the ARM64 binary from the guest test. Product, system_ext and VNDK packaging remain unchanged.
- Compiled the staged policy against the resolved inputs with neverallow checks. Policy SHA-256 was `2b9fbef5300f2a59c8545a5a9586503a25a602ae6f867c2164a646c02805a5b4`.
- The isolated service guest mounted all four M4 partitions read-only and checked 134 VNDK 31 libraries for each ABI. A symlink failed the factory presence check. The synthetic USB disk and internal optical device produced mask 0. Attaching a USB optical fixture changed it to 2. The recorder saw Initializing, insert state and one insert. Repeating the script produced no duplicate. Removal restored 0 and delivered one eject. Image hashes passed before and after.
- The small guest uses Linux init, Bionic, the Android shell and a Binder recorder. It runs the event binary, invokes the changed scripts directly and uses a temporary sysfs tree with null character devices. It reports missing generated linker configuration and uses the existing test library path. It does not demonstrate enforcing Android init dispatch, production linker namespaces, real device labels, app receipt or audio playback.

Only about 1.2 GiB remained in the 32 GiB workspace. The [full two-pass image build](android-14-image.md#replay) needs 5.5 GiB free. No new partition set or full framework boot was attempted. M4 remains the pinned control. The M4-only regression runner checks its original hashes and must not be pointed at a modified candidate.

## Replay

Use the [private Linux lab](android-14-m1-mac.md) from the repository root and fresh output paths. The example compiler path matches the Mac guide. The original workspace uses inbox/m2-tools/usr/bin/secilc. Never run guest init or guest.sh on the host.

```bash
set -euo pipefail
umask 077
tools=inbox/lab/tools
libc=inbox/m4-controls/android/apex/com.android.runtime/lib64/bionic/libc.so
out=inbox/m52-music
guest=inbox/fiio-events
python3 -B scripts/fiio/rom.py inbox/run1 inbox/m4 "$tools" "$libc" "$out"
gcc -std=c11 -Wall -Wextra -Werror -O1 -fsanitize=undefined -fno-sanitize-recover=all \
  tests/test-r9-fiio-events.c -o "$out/test-events"
"$out/test-events"
bash scripts/service-guest/run.sh inbox/run1 inbox/final-a inbox/m4 "$tools" "$guest" fiio "$libc"
python3 -B tests/test-r9-fiio-rom.py inbox/run1 inbox/final-a "$out" "$tools/usr/bin/secilc" "$guest"
```

When a full candidate is justified and sufficient space is available, use the original M4 builder arguments with a fresh output directory and append `--fiio-libc "$libc"`. Keep the Music APK outside the partition build. Repeat image verification and update the candidate-specific hash checks separately.

## M5.2 handoff

The private input is `inbox/m52-music/FiiOMusic.apk`, version 3.2.3, package com.fiio.music, SHA-256 `2704b852a68bb081c9d9ded77a8167a6097c125ed6e35e7ece1962337a70d9f4`. The staging check verified the file hash. The [M5.2 trial](android-14-music.md#m52-app-trial) found that ordinary installation fails because the declared v2 signing block is missing. Keep this APK private and unchanged. The follow-up guest installed the official M/R/S release 3.3.6 as an ordinary user app and displayed its splash activity. Playback remains open. Keep physical testing on hold.

## Integrated offline candidate

**[M6 offline review](android-14-handoff.md#m6-offline-review) · NO-GO.** Candidate.2 passes the compiled LED checks for both modeled app identities. Hardware access is unverified. The [signed development chain and A-only plan](android-14-handoff.md#signed-chain-and-a-only-plan) use provisional recovery and DTBO inputs. Device trust, safe metadata publication and clean Android 12 RGB recovery remain unproven.

The builder selects `r9-a14-candidate.2` through an explicit `--integration` option. The default M4 path and earlier `--fiio-libc` option retain their existing behavior. This is private offline development, not an installation release. No device command or Android guest was run during this work.

### Candidate.2 identity and LED access

The [candidate.1 review](android-14-boot-review.md) established that ordinary Android app categories prevented writes to the uncategorized LED targets. Only the guarded `r9_rgb_led` type now receives `mlstrustedobject`, restoring the original sysfs object behavior. The app retains `levelFrom=all` with no trusted subject exemption. Each modeled user must be able to search the directory and open, inspect, write and set attributes on both color nodes. Generic sysfs writes remain denied. Nine path checks distinguish the two targets from related controls. The candidate.1 MLS test remains a pinned negative control.

Global and system build properties agree on `fiio/r9/r9:14/R9A14.2/r9-a14-candidate.2:user/dev-keys`. Display ID, description, flavor, product, device, model and app marker identify the development build. The base keeps SDK 34, `ro.debuggable=0` and the 2023-12-05 platform patch date. The development tag makes no claim of AVB signing. Product, system_ext and FiiO vendor retain their own partition provenance. The app still requires the exact model, incremental ID and marker. Keep candidate.1 and candidate.2 APKs with their respective systems.

### Included changes and evidence

- `scripts/r9-boot.py` accepts only the pinned stock Android 12 boot and reviewed RGB boot images. It replaces the one reviewed permissive boot argument with enforcing, preserves the reviewed RGB kernel, ramdisk, DTB and unrelated bytes, and recalculates the embedded boot digest. Repeated builds match. Candidate boot SHA-256 is `0b43bf572058e66a8efec1b3aedfa52979864316c73965e16bbcfcdeb0087968`. AVB footer/hash verification passes. Separate development metadata covers this boot image. Boot configuration is not proof of runtime enforcement.
- The reviewed FiiO inventory, optical-event and diagnostic changes are applied during filesystem population. The fixed `fiio.stop.uac.user=0` action is restored with its own exact enum 0/1 property context and vendor-init observation permission. No app receives write permission to that property. The ModeSelection replacement, ssusb mode/speed writers and other omitted hardware controls remain open; the candidate is not a complete USB DAC integration.
- RGB Lab is packaged as an ordinary system app, with no shared UID, platform signature, Internet permission or root helper. An exact package-and-public-certificate mapping selects `r9_rgb_app`; genfs labels select only `led_color` and `led_2_color`. No generic app-domain sysfs write grant is added. The light HAL retains access to those two color nodes. Stock audio HAL references to `led_music_rhythm_db` use a different node whose label is unchanged. Stock Settings lighting UI and other excluded FiiO apps are not restored by this change; their interactions still need review.
- App compatibility requires model FiiO R9, the exact candidate build ID and the exact read-only `/system/etc/r9-candidate-id` marker. Generic Android 14 builds remain unsupported. Existing Android 10 and Android 12 checks and verification behavior remain. The marker cannot prove the running kernel; physical pink verification remains required after a kernel change.
- Only `--candidate` generates the specialUse foreground-service type, explanation and type-specific permission for the existing optional monitoring service. Android 10/12 use the existing foreground call. The production manifest and its two permissions remain unchanged. Candidate APK ZIP timestamps are normalized before alignment and signing. Two builds with the same private key and pinned tools matched byte for byte: `e716787cfef7e7f045a1909f503d949d097cbf47e34261cf0026c29dbc8dcb75`.
- The owner approved a new private candidate app key. Its public certificate SHA-256 is `81f92ed087ade6ba40f8290af13c5c08c2f95289a172afa54a3954bdb9f4ef2f`; the Android 12 release signer is `01761d3bb922f5e3170684a13f9eb8817736e160765c0d30f65a443a8c4ad5ea`. This APK cannot update the installed release in place. Existing data/app APK precedence, signature mismatch and preference migration require a separately approved installation/data plan. No installed app or userdata was changed.
- The compiled intended policy has SHA-256 `be8e27c22e7ab028dba5cb4c36baba37213ef1541aced45f992b6190428b7cd1`. Neverallow checks passed. All 299 existing FiiO service decisions still match, and 36 candidate decisions pass, including both categorized app subjects. The checks cover RGB writes allowed only for the intended app among tested app domains, generic sysfs/raw-block/property writes denied, and bounded HAL/vendor-init access retained. Nine compiled genfs lookups also pass: the two color nodes receive the RGB type, while alternate, unexpected underscore-suffixed, brightness and rhythm nodes retain sysfs. The 4.19 genfs matcher uses string prefixes; longer guard entries prevent the color rule from capturing alternate nodes. The exact reviewed kernel pin bounds the supported attribute set. These checks do not establish Android policy loading, seapp selection, DAC routing or physical LED behavior.

The [handoff](android-14-handoff.md#candidate2-offline-verification) records the rebuild and serialized readback. Actual image policy matches the intended compiled hash and all 299+36 access decisions plus nine label checks. All four AVB integrity checks pass; the filesystem vbmeta algorithm remains NONE. Keep `signed=false`, `flashable=false` and `boot_runtime_enforcement_verified=false` until their separate requirements are actually met. The signed APK does not make the firmware AVB-signed.

### Replay

Use the [local Mac/build VM guide](android-14-m1-mac.md#local-build-environment) and the pinned original input/staging recipes. Keep inputs, outputs, logs, public certificate files and proprietary apps in ignored inbox. Keep the private signing directory outside the repository. Supply absolute Java/SDK paths as in [the app guide](../app/README.md#build-on-macos).

```bash
# On the Mac. Use a separately approved candidate key, never the release key by accident.
export LAB_KEYS=/private/path/outside/the/repository/rgb-candidate
bash scripts/build-lab.sh --candidate
python3 -B scripts/r9-boot.py inbox/restore/a12-stock-boot.img inbox/restore/a12-rgb.img inbox/enforcing-boot
# Export only the public certificate; keep key/password contents private.
"$JAVA_HOME/bin/keytool" -exportcert -alias lab -keystore "$LAB_KEYS/lab.p12" \
  -storepass:file "$LAB_KEYS/password" -file inbox/rgb-candidate-cert.der
python3 -B scripts/r9-integrate.py inbox/enforcing-boot app/build/rgb-lab-candidate.apk \
  inbox/rgb-candidate-cert.der "$BUILD_TOOLS" inbox/candidate-bundle
```

Use fresh output paths. The bundle records schema version, candidate identity, boot/APK/public-certificate hashes and sizes, implementation hashes, ABI/VNDK/FCM requirements, signature status and explicit blockers. The preparer checks the actual APK signature, signer, package, requested permissions and candidate foreground declaration. The builder rechecks the bundle and rejects changed source implementation or artifact contents. No private key is copied into the bundle or image.

```bash
# In Debian amd64. Prepare run1, final-a and the pinned tools using the original recipes.
# libsepol-dev 3.8.1-1 supplies the static-only genfs lookup API.
gcc -std=c11 -Wall -Wextra -Werror -O2 scripts/r9-genfs.c \
  /usr/lib/x86_64-linux-gnu/libsepol.a -o inbox/tools/r9-genfs
export R9_GENFS_HELPER="$PWD/inbox/tools/r9-genfs"
python3 -B tests/test-r9-integrated-policy.py inbox/final-a /usr/bin/secilc inbox/integration-policy
python3 -B scripts/r9-image.py inbox/run1 inbox/final-a inbox/tools inbox/avbtool.py inbox/integrated-a \
  --fiio-libc inbox/fiio-libc.so --integration inbox/candidate-bundle
python3 -B tests/test-r9-integrated-image.py inbox/final-a inbox/integrated-a /usr/bin/secilc inbox/avbtool.py
```

`inbox/fiio-libc.so` is the pinned GSI ARM64 Bionic library, SHA-256 `711c6ebf1330f991d45eccd2c5b44b02eaa04ea5b2590bec08c7ed97c0ab3785`. The optional integration requires the FiiO service option. It adds no guest HALs, fake keys, display, audio sink or timing overrides. The output retains the APK and public certificate beside boot and the four partition images for review. It includes candidate.json, build.json, first-pass and AVB reports and SHA256SUMS. It has no flashing or slot-selection command.

Targeted local checks are `tests/test-r9-boot.py` with both pinned images, `tests/test-r9-app.py`, `tests/test-r9-host-tools.py`, `tests/test-r9-integrated.py`, and `tests/test-r9-integrate.py` with the boot/APK/certificate/tool paths. Run `bash scripts/build-lab.sh --test` and candidate builds with the documented Java/SDK environment. The serialized-image test reads the packaged app/marker/contexts, validates VNDK 31 ownership, checks footers, compares first/second builds and compiles the actual image CIL with assertions, access decisions and compiled label lookups. On success it writes verification.json, binds it to candidate.json and adds it to SHA256SUMS. This is an offline verification receipt, not a release signature.

### Limits before any first installation

Physical recovery, A-only placement, clean-data return, live AVB references, device trust/rollback and final independent review remain open. Full FiiO USB DAC/mode control, graphics, encryption, key services, Music playback and runtime service stability are not certified. Music 3.3.6 remains a separate verified guest input; it is not silently substituted for the defective 3.2.3 staged APK or added to this ROM. Security patch dates are preserved, not advanced. Current security rebasing and a reproducible safeguarded flashable ZIP remain release work. M5 Android emulator work stays paused.
