# FiiO R9 Android 14 · Start here on the Mac

## Stock audio restoration · r17 build preparation

**The R9 is not ready for a listening test.** The active approach follows the [stock guide](../Android%2014%20port/README.md) §§7–10 and 15–17. The mute-only experiment and separate factory-open bridge below are historical lab work. Exclude both from the ZIP. The running fourth build has no stock controller. No hardware changes, signing or security changes in this step.

The [builder](../scripts/r9-m6-stock-audio.py) verifies the fourth boot, system and vendor images, the XMOS correction, five DAC tables and both policy files. Supply unmodified android-14.0.0_r17 files in one source directory, using their original basenames. Use frameworks/base/services/core/java/com/android/server/audio/AudioService.java, frameworks/av/services/audioflinger/AudioFlinger.cpp and frameworks/av/media/libaudiohal/impl/DeviceHalHidl.cpp. Use JDK 17, Clang and a fresh output directory.

```sh
python3 -B scripts/r9-m6-stock-audio.py inbox/m6-google/fourth inbox/m6-stock/r17 inbox/m6-stock/new
python3 -B tests/test-r9-m6-stock-audio.py inbox/m6-google/fourth inbox/m6-stock/r17
```

The [Google build table](https://source.android.com/docs/setup/reference/build-numbers) maps the original GSI build UQ1A.231205.015 to r17. All three r29 hashes differ. The old insertion anchors still match, but the r29 mutex and atomic pointer operations do not apply to r17. The current builder uses the r17 mutex pair and primary pointer. Discard earlier staged overlays for this build.

### Linux compilation

Use a dedicated x86-64 Linux checkout and transfer only the verified stage's frameworks directory and [build script](../scripts/build-r9-audio.sh). Keep the vendor XML separate. Run the following in an empty source directory with Repo and the AOSP host tools available. The wrapper edits only the six framework paths in that checkout, checks all destination preimages before writing and permits exact reruns. Do not run it on a shared development tree.

```sh
repo init -u https://android.googlesource.com/platform/manifest -b refs/tags/android-14.0.0_r17 --repo-rev=v2.54 --depth=1 --no-clone-bundle --no-use-superproject
repo sync -c -j3 --no-clone-bundle --no-tags --retry-fetches=3 --no-use-superproject --fail-fast
bash /path/to/scripts/build-r9-audio.sh "$PWD" /path/to/verified-stage
```

The wrapper selects aosp_arm64-user and requests services, libaudioflinger and libaudiohal@6.0. Default parallelism is two jobs. R9_STAGE_ONLY=1 tests insertion without compilation. Exit 3 after compilation means the scoped audio dependency still needs work. The probe checks the dependency name only. Recheck the actual translated client digest before any packaging.

### Scope and limitations

- Android handles the knob and slider. A queued, accepted music change carries a one-use token. The [controller](../scripts/framework-guest/volume/R9StockAudio.java) compares the requested tenths to the applied integer, uses 0–120 directly, reads the mode-specific gain and requests zero and Low at initialization. Fixed, full and absolute volume paths cannot request a raise. Mode 2, startup 4 and ambiguous routes are excluded. No stock display, gain picker or saved per-mode level restoration yet.
- AudioFlinger selects its existing primary. HIDL v6 checks the vendor fingerprint, remote primary, system UID and caller process domain before the [control sequence](../scripts/audio-guest/stock-control.h). The [wire codec](../scripts/audio-guest/stock-hidl.h) uses the stock vendor transactions. UID and domain identify a process, not an individual service.
- The policy retains the active fallback configuration and adds stock stereo PCM profiles and two wired sinks. Other routes retain their source lists. Shared mix port changes can affect speaker negotiation too. No direct DSD or compressed route was added.
- Independent review found fixed-volume promotion, stale authorizations, gain query failure and caller identity risks. Corrections include generation invalidation, message-specific tokens, invalidation on a newer request and a best-effort zero after a failed gain query. Java host doubles, policy comparison, 605 native combinations, failure injection and lost acknowledgement tests passed. The ARM64 primary guest passed the new codec against a simulated receiver on the translated binding. These checks do not execute full AudioService, AudioFlinger or DeviceHalHidl.

**Before a hardware proposal** build all matching services in an Android 14 platform tree. This workspace contains a prebuilt GSI and selected sources without Soong. Reapply the scoped dependency to the rebuilt libaudiohal@6.0.so and verify its DT_NEEDED uses /system/lib64/hw/r9.so with the pinned translated client. The previous fixed-offset patch applies only to the old binary. Reject mixed artifacts. Check primary construction, caller-domain and selector readability under enforcing policy, Android policy parsing, actual jack events, gain keys, software attenuation and simultaneous stream handling. A denied read must block raises. An in-flight HAL write can outlast a route change. No physical mute, startup loudness, sample rate or playback result follows from the offline checks. Keep B, ICE and enforcing mode unchanged.

## Mute-only driver experiment · offline

**Do not flash or listen.** This is a permanent inhibit in a private unsigned test image. It has no mechanism to enable playback. The running R9 was untouched. Keep the Android bridge disabled. The physical isolation and fault behavior required to authorize a bench trial remain unproven.

### Corrections and coverage

- The earlier offline controller multiplied the DAC index by ten in error. Guide §§8.2–8.4 convert Android tenths before dispatch. The vendor HAL and tinyalsa forward the integer unchanged. The kernel indexes 121 entries directly at 0xe03384 and 0xe033a0. A mixer ceiling of 255 cannot enforce the table bound. The C, Java, JNI and guest fixtures now use 0–120. This is a numeric limit, not a safe listening level. The old controller was never flashed.
- [Driver assembly](../kernel/android-12/mute.s) targets the two pinned device trees. The AW9523 low bank mask 0x4f keeps amplifier enable, gain, THX power switch, line unmute and headphone unmute requests low. It leaves PO_SEL and MCLK separate. The stock mode-dependent mute branch handles the selector. Do not infer polarity or isolation from the signal names alone.
- The GPIO callbacks use locked regmap masked updates, reject input direction on protected pins and request the latch value before switching to output. Probe and resume initialization check writes and low bank latch readback before direction programming. Error paths return status where the callback supports it.
- The [builder](../scripts/r9-m6-mute.py) starts from stock, retains RGB, enforcing boot arguments and XMOS corrections, forces the mute branch even for delayed requests, disables generic DAC register writes in the inspected debug path and holds soft mute through initialization. The gain offset, volume table index and ramp length are forced to zero. Both channel requests use raw attenuation code 255, including fixed LO. This changes normal audio behavior deliberately and must stay out of the release ZIP.

### Offline reproduction

Run on the ARM64 Mac with Apple Clang and the exact [stock Android 12 beta input](../kernel/android-12/README.md). Supply a new destination. No dependency install, signing or device operation is part of these commands.

```sh
python3 -B scripts/r9-m6-mute.py inbox/a12-stock-boot.img inbox/mute-only.img
python3 -B tests/test-r9-m6-mute.py inbox/a12-stock-boot.img
python3 -B tests/test-r9-m6-xmos.py inbox/a12-stock-boot.img
```

| Reviewed SHA-256 | Value |
|---|---|
| Decompressed kernel | `ed5a8d129ad2b116a88f4d8b711fd541bd925b22218a06886c6ce3329ed94dec` |
| Private unsigned image | `46e279fc98ed6239858eb9b0d147c78db277902250d9e739adf603e505781e02` |

Independent review reproduced both hashes and caught a separate variable-index fade path before the final build. Older intermediate images are superseded. The [ARM64 replay](../tests/test-r9-m6-mute.py) exercises actual patched instruction spans with [mocked regmap calls](../tests/r9-mute-bus.c). It passed 8,192 bank cases, direction and reset faults, readback mismatch and a ramp test that traps variable lookup. Image diff, header, embedded digest, RGB and XMOS regressions passed. The corrected controller passed 240 steps, bounds and fault tests, Java/JNI host checks and separate primary and volume Binder guest runs. The earlier stale-unmute and acknowledgement-loss reproductions still apply to a sampled userspace gate.

### Remaining evidence before hardware

The GPIO chip is registered before initialization. A void set callback cannot return a bus error. Regmap state can be cached. Partial dual-DAC failures, power sequencing, faulted reset lines, other writers and analog transients remain unresolved. Offline tests do not execute the entire kernel or guarantee electrical silence. First establish the board's independent isolation and fault behavior, plan an isolated balanced load with measured limits, review the actual trial and recovery path, then request separate approval. No automatic unmute or headphone test.

## Audio integration plan and stop conditions

**Keep the new volume bridge disabled. No headphone test.** The [guide](https://github.com/sgorman71/r9/blob/68e7516/Android%2014%20port/README.md) established the stock path. The port still needs a physical mute guarantee, one volume owner and a compatible high-rate policy. These are separate problems. No single finding explains the reported silence.

### What the running image established

Read-only checks identified FiiO R9, R9A14.2, Android 14, completed boot on A and the fourth-trial AVB digest below. SELinux was enforcing. Both active vendor fstab data rows specify ICE and ext4 reported inlinecrypt. The updater client and update_engine service were unavailable. Update state is unknown. No device writes, slot changes, reboot, volume events or playback were requested.

- **§§7–9.** sw_decoder at sw_decode/input0 advertised keys 0x72 and 0x73 (114 and 115). Verify direction and detents later. The three files output_mode, headset_type and dac_vol exist under /sys/devices/virtual/misc/fiio_control. Shell reads were denied. No new permission is justified. These are cached observations even if read by a permitted service.
- **§10.1.** Both installed XML hashes match the guide. The running media.audio_policy dump explicitly selected /vendor/etc/audio_policy_configuration.xml. Primary advertised stereo PCM16 at 48 kHz, deep_buffer packed PCM24 at 44.1/48. The idle deep_buffer handle 29 reported PCM32 at 48 kHz with zero active clients. An open handle does not identify a player's path.
- **§§10–14.** The other file, /vendor/etc/audio/audio_policy_configuration.xml, advertises primary through 192 kHz and four deep-buffer PCM formats through 768 kHz. Stock search order is static evidence. The Android 14 selection is observed. Neither establishes why the loader chose this file. A stock-only direct DSD format and an empty explicit compressed profile list make a blind XML swap risky. Preserve USB, Bluetooth, HDMI and offload routes.
- **§§15–17.** Keep scoped Binder translation and the existing generated guest tests. Java/JNI doubles exercised a separate simulated device. They do not prove physical ownership. The new tests reproduce a write applied before acknowledgement loss and a stale unmute during a write. In both cases the simulated level reaches 1 with the corrected scale before the session stops. The latter leaves the simulated gate open. These are counterexamples to relying on sampled state. No analog output was observed.

### Driver evidence from the pinned boot image

The following offsets refer only to the decompressed fourth-trial kernel. Confirm original instructions, DTB, addresses and all callers again before any modification. Electrical polarity and analog isolation remain unmeasured.

| Finding | Consequence |
|---|---|
| Both DTBs map ES9038 to AW9523. Probe 0xe038b8 and table 0x21071b0 map PO select, LO switch mute and PO mute to pins 5, 3 and 6. | Shared bank also controls gain and amplification. Treat concurrent updates as a single hardware resource. |
| PO mute branch 0xe059a8 changes PO select alone. mute_all 0xe04adc touches LO switch mute and PO select. Unmute 0xe05ae8 through 0xe05bd0 can sleep 5 or 500 ms. Workers 0xe04304 and 0xe04340 and path 0xe056b0 request unmute. | A function name or late uevent is insufficient. A delayed request must lose authority on any intervening transition. Unknown startup mode 4 and fixed LO 2 must stay excluded. |
| AW bank read/modify/write 0x4a97bc, GPIO get 0x4a968c and direction output ending 0x4a9600 can hide failures. Resume 0x4a98d0 resets state. DAC soft mute 0xe03220 ignores register errors. | A successful return alone cannot certify isolation. A failed bus can prevent corrective writes too. |
| Volume apply 0xe03514 and power check 0xe035e8 can skip programming. Dual writes at 0xe036a4 and 0xe036bc can diverge. | Read both powered DACs independently, including mute register 7 bit 0 and channel registers 0x10–0x17, and measure output separately. |

### Ordered implementation and acceptance

1. **Driver first, offline.** Inventory every writer and delayed worker, lock ordering and resume defaults against exact stock and the XMOS patch. Require a closed-by-default latch with one serialized bank owner, checked I/O and independent isolation on bus failure. Revoke before switching, disconnect, service death, suspend or power loss. Revalidate the route generation after every delay and immediately before enabling. No automatic restoration. If the board cannot remain isolated on failure, stop and document the hardware limit. Only the offline mute-only experiment above has been approved.
2. **One Android owner.** Use AudioFlinger's existing primary via its scoped adapter. Retire the proposed second factory open in R9Primary before enabling. Keep vendor transaction IDs private to the translated boundary. Serialize on a dedicated worker. Require a coherent selector, jack, power, local music owner and mute snapshot on startup and reconnect. Pair both key edges across invalidation, synchronize Android mute and displayed level, reject injected or stale input and restart at zero then Low. Never count a failed reply as a successful zero. Rebuild the actual platform services and test against the signed image before any trial.
3. **Policy work can proceed offline in parallel.** Trace Android 14 loader search and parse errors. Compare a minimal PCM-only profile change against current routes using the actual parser and HAL negotiation. Exercise both rate families, unknown duration, 29,999,999 and 30,000,000 microseconds, effects, cold and switched streams, concurrent clocks and failed opens. No broad XML replacement. Reject unsupported formats and stale status indicators.
4. **Independent review and isolated bench only after approval.** Verify build, update state, fallback, AVB, ICE and enforcing policy before writes. No B changes. With headphones and external amplification disconnected, use an instrumented isolated balanced load and define acceptable leakage and transients before energizing. Verify both channels through boot, LO/PO transitions, jack changes, delayed work, partial I/O failure, sleep, wake and crash. Any unexpected signal, uncertain measurement or lost control stops the trial. Only after those checks measure zero, Low, one step and return to mute. No listening authorization follows automatically.
5. **Playback and ZIP evidence.** Using known local PCM and the owner's player, correlate file, track, mixer, active I/O handle, HAL, PCM hw_params, DSP, MI2S clock and captured output for 44.1/48 then 96/192 kHz. Distinguish four-channel S16 transport from source precision. A conversion fails native playback. Missing evidence stays unknown. Show rate and depth only after successful routing. Archive exact hashes, reproducible build inputs, negative tests and rollback results before integrating into the ZIP.

### Repeat the new offline checks

Use the fourth-trial private inputs, JDK 17 and the staging instructions below. The optional --dump argument accepts a saved Config source line. No capture or device access is built into these scripts.

```sh
python3 -B scripts/r9-m6-audio-profiles.py inbox/m6-google/fourth/vendor.img
python3 -B tests/test-r9-m6-audio-profiles.py inbox/m6-google/fourth/vendor.img
python3 -B tests/test-r9-volume-service.py inbox/m6-volume/staged
```

## Android 14 port audit · fourth Google trial

**Hold hardware audio and ZIP distribution.** Three independent read-only reviews compared the [prior guide](https://github.com/sgorman71/r9/blob/60ff1fc690c2035eecc344d401fd6cb71c6014f2/Android%2014%20port/README.md) with the local fourth build and recorded trials. No fresh device read. Treat a reference finding, a staged change, a signed image and a hardware pass as separate milestones. The guide identified the missing DAC path before the hardware trial. It should have been an explicit prerequisite for listening.

| Guide | Evidence carried forward | Still required |
|---|---|---|
| §§1–4, 6 platform, GSI, DSU and trial | Direct A trial reached launcher with SELinux enforcing. B firmware spared. ICE in both vendor fstabs, checker compatibility fix and XMOS failed-open guard retained. DSU was an alternative. | Confirm repeat boots, wake, native abort cause, encrypted data persistence, update state and recovery. No tested return to stock with shared data. Earlier Android 10 recovery and Android 12 reference cannot be treated as interchangeable. |
| §§5, 7, 15–17 audio baseline and Binder | 173 of 174 selected vendor audio paths matched stock. Exception was fiio_system_ctrl.sh. Scoped translated dependency and generated stream tests retained. Primary interface loaded on A. | Android 14 lacks the stock DAC setter in the running framework. Verify owner, encoder, actual mute and levels before enabling. XMOS serial access remains open. The owner closed the playback-related relay clicks. |
| §§8–9 volume and selector | Stock transactions and gain tables reused. PO 3, balanced jack state and type 8. Owner heard silence even with a moving playback counter. | Prove mute through startup, service death and changes including fixed LO 2. Verify low gain and all output combinations, then stock knob display and five gain choices. |
| §§10–13 rate and routing | 48 kHz app type 69937 observed. Stock high-rate negotiation and clock requests documented. | Fallback policy confirmed above. Distinguish deep buffer 69936, measure final hardware format, channel count and clock including possible four-channel S16 override. Verify full-resolution files, rate and bit-depth indication, USB, Bluetooth and digital paths. |
| §14 startup and services | [Candidate decisions](android-14-fiio-candidate.md) supersede the early service inventory. 19 rejected triggers intentionally omitted. CD uses r9-cd-events. | Trace startup recipients, ready marker, output logs, factory restrictions and disabled Wi-Fi/Bluetooth helpers. Keep obsolete actions excluded. |
| §18 compatibility | Static vendor interface checks and lab boot cover different risks. QCC and Miracast clients remain without matching providers. | Determine required providers, Quectel dependency and actual feature impact before adding or removing services. |
| Stock UI and services | 198 of 267 selected markers present on both stock builds absent by name on A14. Marker counts cannot measure functional parity. US English and New York persisted. Play sign-in and player install worked once. | Restore Ethernet enable and Settings (no eth0 observed), address RGB Lab launch and verify both zones, remove unsupported camera and torch affordances after dependency checks. Verify time and region controls, clean Play install, updates, certification and service crashes. |
| ZIP and trust | Nine local image hashes checked. Combined AVB digest `9d5913f1ad17ec2a13ed29df3f264b60cb50e8c4485e562060e1cf99b1428b90`, flags zero at both levels. Stock and port system OTA certificate archives each contain one certificate with no overlap. | Verify actual installer trust separately from AVB. Check snapshot state, rollback floors, target slot in both directions, rejection and recovery tests. Remove lab ADB trust and diagnostic logging, address old system/vendor patches, Google redistribution rights and reproducible clean packaging. Earlier candidate reports do not certify this build. |

**Capacity.** [FiiO specifications](https://www.fiio.com/r9_parameters) list 64 GB internal and about 46 GB available. The saved userdata count of 93,145,055 sectors at 512 bytes gives 47.69 GB (44.42 GiB) before filesystem overhead. This is consistent with factory sizing. It does not measure free space or removable storage.

### Offline volume integration

The pinned services.jar routes keys through PhoneWindowManager, including MediaSessionLegacyHelper and a direct path. AudioService.handleVolumeKey alone misses dispatches. The [overlay builder](../scripts/r9-m6-volume.py) stages an early policy hook, AudioService startup and death handling, a [guarded session](../scripts/framework-guest/volume/R9VolumeSession.java) and an optional JNI library. The android-14.0.0_r29 sources are reference inputs. No complete platform build, library packaging, replacement JAR or signed image was produced here.

Use decoded AudioService.java and PhoneWindowManager.java from the audio and policy directories of AOSP frameworks/base/services/core/java/com/android/server at that tag. Place them with the pinned services.jar in the private service directory. Set JAVA_HOME to JDK 17. Use a new output directory for each run.

```sh
python3 -B scripts/r9-m6-volume.py inbox/m6-google/fourth --overlay inbox/m6-volume/service inbox/m6-volume/staged
python3 -B tests/test-r9-volume-service.py inbox/m6-volume/staged
```

Host JNI tests with Android doubles passed, including stale gestures and worker delays over 250 ms, ownership loss, disconnect and closed production access. The separate primary mode in the section 16 guest passed ARM64 to ARM32 generated primary DAC and gain transactions with a mock device. Neither test exercises the physical amp. The production bridge rejects all paths and encoders and leaves normal Android keys alone. Static SELinux lookup rules give no reason to broaden policy. Confirm that any future primary binding shares the existing owner before opening it.

**Driver evidence.** Confirmed names only for output_mode, headset_type and dac_vol under /sys/devices/virtual/misc/fiio_control/ on A. The earlier platform path missed these attributes. They report cached state, and headset type differs from the state mask. Shell reads denied. Verify event origin separately. The driver emits changes after switching. The asynchronous dac_ctrl path and HAL selectors 20 and 6 lack proof of a synchronous hardware mute. No exact DAC MUTE or Audio Headset Type control strings found in the pinned kernel or 34 modules. Never substitute selector 5 or the Android speaker label for physical route proof. Keep the bridge disabled until an independent barrier is verified.

## Headphone volume and gain, offline only

**No listening trial yet.** The fourth Google image on A still lacks the FiiO DAC volume path. The owner reported silence on 4.4 mm in PO even when raising the knob. Android had an active 48 kHz track and advancing frame counts. The driver logged mode 3, gain 2 and zero DAC indices. The software sample was taken after turning back down. Logs are consistent with the missing stock setter but do not prove the cause of silence. PCM setup is not evidence of analog output. The XMOS serial denial remains separate.

### What the offline control implements

The [controller](../scripts/audio-guest/volume.h) accepts serialized physical detents in a verified local PO session. Its caller must hold an independent mute gate closed before any command. Start a fresh epoch on boot, mute, reconnect, route change or service replacement. Discard queued events. New sessions set DAC index zero before selecting Low, read back both and ignore saved volume. No automatic unmute or gain increases. Every step checks gain and level before writing. A failure invalidates the session. A failed raise or other nonzero change attempts zero only while the same route remains valid. A blocked result requires continued external isolation, even if the last request was zero.

- Stock vendor IDevice transaction 2 takes one unsigned index. Use one table index per simulated detent, 0 through 120. Never send a tenths-scaled index. Standard Android floating master volume remains on translated transaction 8.
- Transaction 3 takes four unsigned words. Low is (2, 0, 0, 0). Transaction 4 reads selector 2 for DAC PO Gain or 4 for DAC Playback Volume. Readback reflects driver state, not independent confirmation of either DAC's analog level.
- The [selector map](https://github.com/sgorman71/r9/blob/main/Android%2014%20port/README.md#91-physical-selector-map) distinguishes PO 3 from startup 4 and fixed LO 2. LO can bypass index zero. Never rely on this code to mute LO. No commands to change routing or write a non-PO level.

### Repeat the offline checks

Run from the repository with the private fourth-trial inputs and Clang available.

```sh
python3 -B scripts/r9-m6-volume.py inbox/m6-google/fourth
python3 -B tests/test-r9-m6-audio.py
```

The [verifier](../scripts/r9-m6-volume.py) pins the manifest, three images, five kernel tables and the production library and selector identities. The [native tests](../tests/test-r9-m6-volume.c) exercised 240 steps, endpoints, ten route guards, 27 interrupted operations or invalid reads, and six reset cases. Four previous binding tests passed.

With the [section 16.2 guest runtime](https://github.com/sgorman71/r9/blob/main/Android%2014%20port/README.md#162-offline-replay) prepared, run `bash "$guest/run.sh" baseline` and `bash "$guest/run.sh" volume` in the guest workspace. This trial split compilation in the disposable Linux builder and execution on the Mac with the same pinned kernel, module, 36 runtime files and QEMU arguments. The minimal guest warns about missing linker configuration, then resolves the pinned libraries through explicit paths. Both runs passed. Two ARM64 client and ARM32 fixture rounds verified zero, Low, one detent up and down, rejection and zero fallback, bad status, short and trailing replies and service death on startup zero and on the first nonzero write. The test client invalidates the generation on death. Test-only transaction 100 selects the fault scenario. [Probe](../scripts/audio-guest/volume-probe.h) handle zero belongs exclusively to this mock service.

### Hardware integration still required

This controller has no live event source, production Binder handle or physical mute actuator. Do not install the probe. Before packaging, connect a trusted serialized event source, confirm physical selector and jack state independently of the Android speaker label, and prove a mute barrier across service failure and route transitions. Check software attenuation separately. Prevent simultaneous volume owners. Require independent review and separate approval before any device change. First measure startup, mute, one-step response and failure behavior on a suitable isolated balanced load with headphones disconnected. No analog level, safe maximum, higher gain, repeated boot or hotplug behavior has been established. No firmware, SELinux or encryption change in this offline step.

## Google services on A

### Trial history

The verified APKs from the [removable experiment](#removable-google-package-experiment) are now backed by system partitions. Existing copies on shared userdata were selected as updated system apps with identical hashes. Clean-user setup and fallback with that data remain untested. Avoid publishing proprietary inputs, credentials, device logs or development trust.

| Trial | Actual A writes | Outcome |
| --- | --- | --- |
| First | system, system_ext, vbmeta_system | All three privileged and READ_DEVICE_CONFIG granted. Store failed device-policy checks. A Play services permission listener failed. |
| Second | system, system_ext, vbmeta_system | Store reached UnauthenticatedMainActivity. Eight Play services startup crashes involved user queries, subscriptions or location hardware. |
| Third | system, vbmeta_system | Store reached UnauthenticatedMainActivity in 710 ms. Five Play services crashes through uptime 149 s, all involving user queries. Hold sign-in. |
| Fourth | system_ext, vbmeta_system | Aligned MANAGE_USERS for Framework. All three packages now have it. Store reached UnauthenticatedMainActivity in 457 ms. Owner later signed in, saw a spinner, reached the catalog and installed and ran a player. |

The first trial used 16 explicit grants. The second added MANAGE_USERS for Store and OBSERVE_GRANT_REVOKE_PERMISSIONS for Play services. The third added MANAGE_USERS, READ_PRIVILEGED_PHONE_STATE and LOCATION_HARDWARE for Play services. Trial three contained 21 grants and 130 explicit denials for matched privileged requests. This count excludes automatic system permissions. Play services and Services Framework share a UID, so grants can apply to both even where one package has a denial. No signature substitution or SELinux exception. Reassess these privileges before release.

On trial three, both the live XML and Package Manager allowed MANAGE_USERS for Play services and denied it for Services Framework. Their shared UID lacked it. READ_PRIVILEGED_PHONE_STATE and LOCATION_HARDWARE were granted. Trial four changed only this Framework denial to a grant (22 grants, 129 denials). The independent payload diff and tests confirmed that change. Reused trial three system.raw and signed system.img. Only the system_ext descriptor changed. Certification, clean setup and update stability remain open.

All trials passed independent review, filesystem checks and AVB verification. The combined vbmeta digests in trial order were

- bc34647d00b0493959ca8fb7ea7e46240826f7c9f80c388bfb0e05fb9b6410cd
- 9804c9027411673a50ce9aaa06c9e047001047ef01f5097c07c9437380c7d448
- 3b0be626525847c048d6ffa3a7271634b53e69c36e91ed2a5c982986049e15b7
- 9d5913f1ad17ec2a13ed29df3f264b60cb50e8c4485e562060e1cf99b1428b90

A booted with SELinux enforcing and Qualcomm ICE unchanged. B was bootable and marked successful at the write checks. No B firmware writes, slot switch or wipe. Shared app state and time settings can carry across slots. Update status was unavailable. No raw partition readback. These are development trials, not release images.

On the fourth boot, the signed digest matched, inlinecrypt was present and MANAGE_USERS exceptions cleared. Four Play services crashes occurred during startup. At uptime 122.96 s the count remained four, with zero Store crashes or ANRs recorded. Two queried Safety Center, one queried domain verification and one attempted to write secure settings from ActiveUnlockInitHandler and lacked WRITE_SECURE_SETTINGS. The Google authenticator was registered. The only DOMAINS_NEED_VERIFICATION receiver reported was Play services. Both Play services and Framework request WRITE_SECURE_SETTINGS. Keep the permissions denied pending separate review. A native init abort was also seen. Do not assume successful Store launch establishes account or installation readiness.

### Offline reconstruction and checks

The [staging helper](../scripts/r9-m6-google.py) expects the pinned private cellular trial directory with verified-inputs.json, play/release.zip and three verified APKs. The second input is a private JSON object mapping Android framework permission names to protection strings from the running API 34 build, filtered to privileged definitions, serialized with sorted keys. Match the pinned hash. Use the pinned Mac build tools and a fresh private directory.

```sh
umask 077
python3 -B tests/test-r9-m6-google.py inbox/m6-telephony inbox/m6-google/perm.json ../java/sdk/android-15/aapt2
python3 -B scripts/r9-m6-google.py stage inbox/m6-telephony inbox/m6-google/perm.json ../java/sdk/android-15/aapt2 inbox/m6-google/rebuild
```

In the isolated builder check the payload hash and unpack payload.tar in an empty temporary directory. Run read-only e2fsck before and after applying each part's debugfs command file to its corresponding staged raw file. Reuse the exact verified system_ext raw and signed image when unchanged. Run the same staging command with verify in place of stage before building hash trees or signing. This helper does not sign, flash or install anything. Use the existing [AVB logic](../scripts/r9-m6-avb.py) to sign and replay the child, check both levels against their respective keys, compare descriptors and confirm combined digest. Packaging that orchestration into the final build remains open.


### Owner acceptance checklist for the flashable ZIP

| Feature | Evidence and release check |
| --- | --- |
| Full-resolution audio | Pending. Verify known files and physical output rate, depth, routing and level on a suitable load. Keep external amplification muted until output safety is established. |
| Playback status | Restore a status-bar indicator during playback. Check sample rate, bit depth and bitrate against the stream and measured output. |
| Gain and routing | Confirm Low, Medium, High, Super High and Ultra High where supported. Check PO, PRE OUT, LO and PO + PRE OUT independently. |
| Volume indication | Restore the stock desktop-style level display for knob changes, including fixed line out behavior. |
| RGB Lab | Fix startup under enforcing policy, then verify independent strip and knob lighting, artwork and wake. |
| Google Play | Verify service stability and user-controlled sign-in, install and update on clean userdata. |
| Ethernet | Restore the hardware enable command and Settings page. Verify wired link, DHCP, persistence and Wi-Fi fallback. |
| Region and time | US English and America/New_York persisted after reboot, automatic time on and automatic zone off. Check region picker, daylight saving and location preferences separately. |
| Wallpaper | Owner reports being unable to change wallpaper. Reproduce picker launch, image selection, apply, launcher refresh and persistence across reboot. No diagnosis yet. |
| KDE Connect | Pair the R9 with the owner's Mac again. Verify discovery, a file transfer and automatic reconnection after reboot. |
| MacroDroid | Restore the app and available macro backups. Review required permissions with the owner before enabling triggers. Verify expected actions after reboot. |
| Daydream | Restore the owner-reported short power press that started the screensaver on Android 10 and 12. Stock 12 has FiiOCustomDream.apk and BasicDreams.apk. The fourth build has only BasicDreams.apk. Compare the configured dream, eligibility and config_shortPressOnPowerBehavior against stock. Android 14 r17 PhoneWindowManager defines DREAM_OR_SLEEP as 7. Verify wake and deliberate sleep separately. |
| Amplifier clicks | Closed by owner. Clicks coincide with audio activity. No mitigation requested. |
| Other cleanup | Check the unsupported camera and flashlight tile, native init abort and repeat boots. |

Compared Settings, SystemUI and framework-res from R9 Android 10 1.0.6, the 2024-11-05 Android 12 beta and the Android 14 port. Among 267 selected flags, resources and classes, 198 named classes or resources were found in both stock images and absent by name on the port. Both stock builds include GainPreferenceController, ShowSampleRatePreferenceController, SampleRateStatusControler, KnobVolControl, FiioDeskVolumeView and EthernetSettings. Both advertise dual LEDs and the desktop volume display. Presence does not establish behavior. See [the existing framework call inventory](https://github.com/sgorman71/r9/blob/main/Android%2014%20port/README.md#74-framework-control-paths) before restoring vendor controls.

## Physical cellular overlay trial

**Android 14 booted on A with all three cellular capabilities false.** A signed copy of the [offline overlay](#offline-cellular-capability-trial) is enabled and immutable at `/product/overlay/R9Cellular.apk`. The package targets android. The phone service registered, and the boot animation finished at 23.754 seconds. Over 32 checks from uptime 43.60 through 1010.62 seconds on one boot the same phone, system server, launcher, System UI and audio server processes remained. No radio slot1 waits, phone deaths or ANRs were observed, versus 44 ANRs by 945 seconds previously. This included owner interaction.

### Image and device checks

The existing lab signer produced a v3 APK which passed signature and alignment checks. The private build under inbox/m6-telephony added just that APK as root, mode 0644, system_file. The 402 existing entries matched by path, contents, mode, owner, group and security attributes. Read-only e2fsck passed. Product remained 338,198,528 bytes including its hashtree. Both AVB levels verified under the existing keys. The child rebuilt identically and only its product descriptor changed. The live combined digest matched `cc46a364fba7e77c0b34a8513d65c5886fc94acf3499dce99ab53beef1524dc4`. Keep the previous product and child together in inbox/m6-xmos for any separately approved reversal.

The owner approved only product_a, vbmeta_system_a and one normal start. Both writes returned OKAY. Fastboot issued an automatic resize at the unchanged product size. Both slots reported successful and bootable before and after each write. Android updater state was unavailable and fastbootd rejected snapshot-update-status as unknown. No raw readback, B write, slot switch, wipe, ICE change or SELinux change. User 0 unlocked, all 11 named framework services were present and Android reported validated Wi-Fi. No audible playback test.

### Other findings on this boot

- A separate init process aborted once again. RGB Lab also failed during boot. SELinux denied r9_rgb_app lookup of activity_service and a tmpfs write. ActivityThread could not attach and Activity Manager recorded a process start timeout. Preserve enforcement and reproduce app startup separately from the LED access tests.
- With the cable connected, EthernetService ran but tracked no eth0. Stock Settings includes EthernetSettings and restores the Ethernet switch through CommonUtils.fiioConfigEthernet when config_fiio_show_ethernet is true. Its ethernet_on value of 2 enables the hardware via fiio_control/misc_config. The port lacks this page and the setting was unset. No hardware control writes attempted.
- Camera service enumerated zero devices. The port advertises camera flash and includes the flashlight tile. The owner disabled touch and lock sounds. DAC cycling had occurred alongside system audio activity. No specific source for the physical clicks was proven.
- The port lacks the Google package set. Extracted stock Play Store and Music failed standalone APK signature verification. The two Google dependencies passed individually. No signatures were bypassed.

### Removable Google package experiment

After the baseline, the owner chose Play Store and declined Music. The [Android 14 ARM64 release](https://github.com/MindTheGapps/14.0.0-arm64/releases/tag/MindTheGapps-14.0.0-arm64-20250203_200051) matched its published SHA-256 `6e1c3616862ce5b33e2b96074f86ae846eb1351a26a980e1ed140f8a7e7a4fd6`. No archive installer ran. API 34 APK verification and comparison against the corresponding stock certificate fingerprints passed. ADB installed the three APKs atomically without automatic permission grants. No account or playback test.

| Package | Version code | APK SHA-256 |
|---|---:|---|
| com.google.android.gsf | 34 | e12c09b9af8e97397b68a464ea5613033c0404471d5c8259906f24c4aaed8783 |
| com.google.android.gms | 232518044 | dfca71b10a2d5c99a36fb7b15436f2e6b529a439caf500aa7ff855bfa1aaa0a8 |
| com.android.vending | 83662520 | a11f673c924a5900672793ec631408d0a8b0f50191cc22208da6bd5202e8bdf1 |

**Store startup failed.** Google services repeatedly threw SecurityException for READ_DEVICE_CONFIG. The live platform defines it as signature or preinstalled and denied all three ordinary apps. Force-stopped the three packages and verified the crash loop ceased. This stop was superseded by the [firmware trials](#google-services-on-a). The APKs remain on shared userdata. Review cleanup before a stock fallback.

A separate integration review is needed. Product has about 31 MiB free, system 197 and system_ext 129. The three APKs total about 218 MiB. Do not assume the archive layout fits. Its three privileged permission entries list 153 requests in total. Review those individually, dependencies, setup impact, signing, data compatibility and distribution before any firmware change. No evidence of certification or working sign-in.

### Reproducible ZIP checklist

[M8](../backlog.md) remains open. This boot is evidence for one A trial, not a release image. Distinguish these layers during rebuild and clean-device acceptance.

- Keep the [XMOS fix](#physical-xmos-failed-open-trial), checker compatibility and audio binding together with the product overlay. Convert the private product insertion into a reproducible signed build step. Exclude development USB trust and logging from release. Verify the complete chain and slot boundaries from fresh inputs.
- Track [stock Settings and SystemUI control paths](https://github.com/sgorman71/r9/blob/main/Android%2014%20port/README.md#74-framework-control-paths), Ethernet enablement and UI, camera and flashlight declarations, RGB Lab startup, hardware volume and routing, actual playback and reboot persistence. Validate output safety before external playback. Recheck Wi-Fi, Ethernet and telephony after a clean setup.
- Treat Google apps installed by ADB as shared userdata only. Decide installation and redistribution separately. Never bundle credentials or assume an app present after a dirty flash ships in the ZIP.
- Require device and layout checks, verified update state, independent recovery, preservation of B, rollback rehearsal, enforcing policy, Qualcomm ICE and current security review before packaging. Trial authorization does not extend to a ZIP installation.

## Offline cellular capability trial

**Built and verified offline only.** The original baseline had all three capabilities enabled. The [builder](../scripts/r9-m6-telephony.py) creates an unsigned, code-free static resource overlay for preinstallation under product/overlay. It maps only config_voice_capable, config_sms_capable and config_mobile_data_capable to false. The trial framework declares no overlayable groups and product has no overlay config file. See [Android overlay rules](https://source.android.com/docs/core/runtime/rros). No feature XML, radio manifest, APK from the base image, SELinux policy or encryption setting changed.

On the Mac use the exact system/framework/framework-res.apk extracted from the running build's offline system image. Use a fresh output path. From the repository root run

```sh
python3 -B scripts/r9-m6-telephony.py ../java/sdk/android-15/aapt2 inbox/m6-telephony/framework-res.apk inbox/m6-telephony/r9-cellular-overlay.apk
python3 -B tests/test-r9-m6-telephony.py ../java/sdk/android-15/aapt2 inbox/m6-telephony/framework-res.apk
```

The [tests](../tests/test-r9-m6-telephony.py) check deterministic rebuilds, pinned inputs and rejection of altered dump results. Unsigned SHA-256 `c84f6ae20c83ed41e80a3edb2835a54b2a7e401776766ef888e89e90e1a7f82b`. APK signing, product integration, AVB, runtime mapping and hardware testing remain pending. Before accepting a trial verify the three effective values, no slot1 waits or recurring phone ANRs for at least 16 minutes, and normal setup, connectivity, UI and audio. Keep the separate init abort under observation.

### Dependency audit

Across 144 standalone APKs (143 IDs), com.android.phone shares a UID with four other packages. Telecom requests a permission it declares. Ten scanned APK or framework DEX sources mention the package. Only Dialer, Messaging and Camera2 respectively declared DIAL, SMS_DELIVER and IMAGE_CAPTURE in the scanned manifests. Emulator multidisplay shares android.uid.system. Check NFC and secure element clients together. No removals recommended from this scan alone.

The audit grouped manifests by package and checked shared IDs, libraries, provider authorities, permissions, visibility queries and intent actions. It also searched DEX and configuration strings. References may be optional. Dynamic callers, native code, nested APEX packages and actual intent resolution remain unverified.

## Physical XMOS failed-open trial

**A reached 950.33 seconds on one Android 14 boot.** Across 20 samples from 365.8 seconds onward, the boot ID and process IDs for system server, Launcher3, System UI and audioserver stayed constant. SELinux stayed enforcing and encrypted file storage remained active. The display slept normally. The phone process repeatedly timed out. Leave this boot intact. Wake, sustained playback, repeat boots and overnight stability remain untested.

The owner approved only boot_a and vbmeta_a and one normal A start. Green START reported A active, successful and bootable with five retries, B successful and bootable with seven. Bootloader Fastboot accepted the transfer but rejected the boot_a write with unknown command. After a fresh check in fastbootd, both explicit A writes returned OKAY. Capacities, active A and both successful flags matched before and after each. A fastbootd lacks snapshot status and retry counts. No raw device readback, B write, slot switch, reset, policy change or storage change. No remaining device authorization from this trial.

### Signed pair and boot evidence

The private pair is under ignored inbox/m6-xmos. The 67,108,864-byte [boot candidate](#offline-xmos-failed-open-fix) was unchanged. The [AVB builder](../scripts/r9-m6-avb.py) signed the 8,192-byte parent twice identically, SHA-256 `aad47ddcd04b7d35d60739714ef7c3a8674399849043f584053672ae23ff22b2`. Only the boot descriptor changed. Both levels, key binding, flags and rollback indices passed against the existing [diagnostic child](#physical-kernel-logging-trial) and reference images. Verification rejected the earlier boot under the new parent and a damaged signature. Offline recovery reference remains Android 12. The previous parent and boot must remain paired for any reversal.

Android reported the expected combined digest `7e5a851d70024c27908eb72148b23820265dfe8d1d0cfa11411c729a00f3d298`, slot A, SELinux Enforcing, encrypted file storage, ext4 with inlinecrypt, ro.debuggable=0 and diagnostic kernel logging enabled. Boot animation finished at 24.144 s. USB reconnected during startup and sys.boot_completed was 1 at 25.94 s. The monitored uptime continued past the former cutoff. Keep development trust and logging out of releases.

### What changed at shutdown of the XMOS version check

The kernel still reported errno −13 on ttyHS2. All ten retries ran. At 4.061 s after denial, the existing empty-handle branch logged that it could not close ttyHS2. The power-off routine returned and version work finished 5 ms later. The earlier restart did not recur during observation. This supports the failed-open diagnosis without establishing a previous panic or successful serial communication.

System server, Launcher3, System UI and audioserver had stable process IDs across spot checks. AudioFlinger and audio policy were available and mixer outputs were idle. One separate process named init (PID 2272) aborted during startup. PID 1 remained alive. The crash helper could not attach under enforcing policy, so the specific cause remains unknown. The crash buffer still showed one fatal entry at 127.8 s. No playback, UI interaction or display wake was requested.

### Physical framework checks and startup failures

Repeated the passive probes from [the framework lab](../scripts/framework-guest/lab.py) and [permission checks](../scripts/framework-guest/permission-check.sh) over authenticated USB. All 11 named services were listed, including AudioFlinger and audio policy. Both zygotes, SurfaceFlinger and System UI were present. Activity Manager reported ready and booted, user 0 was running unlocked and PermissionController had no pending or held startup record. The screen stayed asleep. These probes do not exercise the lab's Binder instrumentation, app launches, simulated device writes or PCM playback. The stock-only audit was not run. The updater client was absent, so updater idle was unverified.

**The event check failed.** 44 application timeouts were visible at 945 seconds, all in `com.android.phone`. Activity Manager killed and restarted the persistent process roughly every 20.5 seconds. The main thread in a retained ANR trace went from PhoneApp through PhoneFactory and RIL hardware configuration to IRadio.getService. The same process logged repeated waits for `android.hardware.radio@1.4::IRadio/slot1`. This is separate from the native abort.

Stock and trial vendor manifests both advertise that radio, and both include the same GSM, CDMA and IMS feature files. The live property is `ro.radio.noril=yes`. This value suppresses cellular support in the stock Android 12 RIL constructor. Offline DEX inspection showed the Android 14 constructor omits that guard. It treats any of voice, SMS or mobile data as sufficient. Resource IDs in TelephonyManager matched `config_voice_capable`, `config_sms_capable` and `config_mobile_data_capable`, all true on A. Test all three false offline before considering a new image. Check for radio waits and recurring ANRs, then regress boot, connectivity and audio. No package was disabled.

**The single native abort remains unattributed.** At roughly 24.5 seconds, a process named init (PID 2272) aborted near the launch of r9_cd_events (2274). The crash helper could not attach. The strongest lead is the boot-complete start of qti-testscripts in vendor init.qcom.rc. Its product script is absent on A. In an offline scan of explicit service labels in system, system_ext, product and vendor, only qti-testscripts lacked a matching process type declaration in the scanned CIL on both stock and trial. The exec file type is distinct. [Android 14 init](https://android.googlesource.com/platform/system/core/%2B/refs/tags/android-14.0.0_r74/init/service.cpp) treats a failed setexeccon as fatal before exec. No captured line binds that PID to the service. Keep enforcement intact and isolate this separately from telephony.

### Stock and port package comparison

Manifest package IDs from standalone APKs in system, system_ext, vendor and product yielded 188 stock and 143 trial IDs. There were 103 shared, 85 stock-only and 40 trial-only IDs. Two port NetworkStack APKs share one ID. This excludes nested APEX contents. At 945 seconds 141 trial IDs appeared in the enabled system package list. Exact process names included port-only NFC, secure element, messaging and emulator multidisplay. Check hardware declarations and dependencies before pruning. Process presence alone does not establish a fault.

## Offline XMOS failed-open fix

**Offline review passed before the physical trial above.** The standalone image has an embedded boot hash and requires its matching signed parent. Keep both private.

The [builder](../scripts/r9-m6-xmos.py) starts from the exact Android 12 beta stock boot used for the Android 14 port. It rebuilds the reviewed RGB and enforcing baseline with SHA-256 `0b43bf572058e66a8efec1b3aedfa52979864316c73965e16bbcfcdeb0087968`. It rejects other inputs and refuses to overwrite output. No system or vendor edits, policy changes, encryption changes or Android 10 offsets.

In the decompressed kernel, `xmos_uart_open` first checks whether the slot is already populated. Previously it published the result of filp_open before testing for an error. Now a failed open leaves an empty slot, preserving the errno for logging. The existing close path skips an empty slot. The existing read worker may retry the denied open, so additional denial messages are possible. This change grants no serial access, adds no synchronization and does not establish XMOS audio functionality or the physical reboot cause.

| Kernel offset | Change |
|---|---|
| `0xd8ce64` | Replace the unconditional store with NOP, preserving CMN flags and the return value. |
| `0xd8cea8` | Store the handle only on the existing success branch, replacing a redundant page address calculation. |
| `0xd8ceb4` | Use the same page already in X1 for the success format pointer before X1 is adjusted. |

On Apple Silicon with the [Android 12 build prerequisites](../kernel/android-12/README.md), run from the repository root with a fresh private output path.

```sh
umask 077
mkdir -p inbox/m6-xmos
python3 -B scripts/r9-m6-xmos.py inbox/restore/stock/boot.img inbox/m6-xmos/boot.img
python3 -B tests/test-r9-m6-xmos.py inbox/restore/stock/boot.img
python3 -B tests/test-r9-boot.py inbox/restore/stock/boot.img inbox/restore/a12-rgb.img
python3 -B inbox/restore/avbtool.py verify_image --image inbox/m6-xmos/boot.img
```

The [native test](../tests/test-r9-m6-xmos.py) executes the selected ARM64 words with a local handle slot, simulated open results and captured log arguments. The first fixture used zero padding on a live path and hit SIGILL. Replacing it with five NOPs fixed the fixture. Four XMOS tests and three existing boot tests passed. Cases covered all 4,095 error returns, the boundary immediately below that range, NULL, valid and cached handles, and retry after denial. The tests do not execute kernel I/O or the physical shutdown sequence.

Two builds matched byte for byte. GPT‑6.3 Astra at ultra independently checked the corrected fixture, modeled the errno range, and verified the rebuilt image, nine changed kernel bytes across three instructions, header ID, enforcing arguments and embedded boot digest. The gzip member grew from 15,086,015 to 15,086,016 bytes within the same pages. All following sections retained their layout. The boot footer and SHA-256 descriptor verified with algorithm NONE. No top-level signature or hardware stability claim.

| Output | SHA-256 |
|---|---|
| Decompressed kernel | `cc45e1d430e8f43e70b8e79297a26dfc4584a0c810799689fb5b83477e9b69f5` |
| 67,108,864-byte boot.img | `5774687ce7ed5cb702b67c47aacd854b697c593d9213f3f5e9ac4e528b947538` |

## Physical kernel logging trial

**Earlier trial before the XMOS fix.** Android 14 reached the launcher and reported boot completion, then restarted. The owner returned to green START. A successful slot flag does not establish stability.

The approved test wrote only system_a and vbmeta_system_a and issued one normal reboot after fastbootd. The owner observed automatic restarts and returned to the bootloader. No wipe, slot switch, policy, ICE, kernel or B firmware change. Bootloader preflight showed A six retries and B successful with seven. A fastbootd lacked snapshot status. Its available flags and the four A logical capacities and child size matched before and after each write. Both writes returned OKAY. No partition readback was available.

### Private diagnostic image

The starting filesystem was the [ICE checker build](#signed-ice-checker-candidate). Replaced the first 20 comment bytes of /system/build.prop at raw offset 400637952 with `ro.logd.kernel=true` and LF. The rest of the comment still begins with #. Every other raw byte matched. Linux e2fsck 1.47.2 passed all five read-only phases, debugfs confirmed the logging override and ro.debuggable=0, and the guest and Mac raw hashes matched.

The fixed-size AVB command rejected the available headroom. The repository's existing footer recipe without an explicit partition size produced the exact required size. The signed filesystem prefix matched the raw input. Both AVB levels verified against the development identities and reference payloads. Repeat child signing matched, only the system descriptor changed, and verification rejected the old child with the new system and a damaged child signature. As before, the offline recovery reference was Android 12. Keep the private ADB-authorized artifacts and logs under ignored inbox/m6-klog, outside releases.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| system.raw | 1241513984 | `db484a75152bb37fc89a75adf1dca8d4c1383e448adf2ff7ea5b26b31741f831` |
| system.img | 1251303424 | `49fb76c55ef4173c6e4b4c7eea80bf831386b20610d854710f940f020d2965ab` |
| vbmeta_system.img | 4096 | `6e32f95dacb5e9a8e9595e7c5ffa3ea727fa88d82f8276e39090280513a1d7ad` |

### Physical observations and limits

The first USB stream ended at 24.340 s. ADB reconnected during automatic startup and a later buffer dump reached 28.700 s. The A sessions reported the expected combined digest `e532fc95462c582dd1924394fc03fab654f5648c1c78d19db41b48fdba26cb95`, Android 14, Enforcing, file encryption, logging enabled and debuggable zero. At 27.89 s the later session reported sys.boot_completed=1, boot animation stopped and audioserver running. The owner saw the launcher twice and reported further rebooting. No playback or sustained uptime validated.

| Kernel time (s) | Later capture |
|---|---|
| 25.717 | Bluetooth version work finished and XMOS version work started |
| 25.724 | XMOS open on ttyHS2 returned −13 |
| 26.330 | Driver requested a 3500 ms connection notification |
| 26.496 | XMOS power-on routine returned |
| 27.500–28.700 | Seven version retries at roughly 200 ms intervals |

Power sequencing accounted for 772 ms after the failed open. Adding the modeled 3.20 s to power-on return predicts the shutdown decision near 29.696 s, 35–53 ms after the earlier captures ended on other starts. This is consistent with the timeout hypothesis. The last three retries, actual player mode, close, panic and reset trigger remain unobserved. Prioritize offline review of failed-open handling before any further hardware trial. Preserve enforcing policy and the original signed pair. Remove diagnostic logging for release.

## Retained log retrieval and reboot timing

Before the kernel logging trial A had six retries and its success flag was clear. The owner approved one A reactivation and retrieval start. No flash, erase, B firmware write, encryption change or SELinux change occurred during retrieval.

Authenticated USB confirmed the expected Android 14 A digest and Enforcing. The Mac retrieved all four recorder files from `/data/local/tmp/r9-startup`. The 925,696-byte startup log matched the device SHA-256. Directory inode and link counts matched the second start below. The USB reboot-to-bootloader command timed out on the host, but Fastboot returned without manual intervention. The owner confirmed green START.

The retained log cuts off mid-line 852 ms **before** the host's Activity Manager ready event. Eleven heartbeats span 17.54–28.82 s with zygote and audioserver running and no boot completion. Neither recording identifies a fatal event. Private logs stay outside Git.

| A capture | Activity Manager ready (s) | Last host line, estimated uptime (s) | Time since ttyHS2 denial (s) |
|---|---:|---:|---:|
| Direct audio 1 | 28.330 | 29.645 | 3.953 |
| Direct audio 2 | 29.241 | 29.643 | 3.960 |
| ICE checker | 29.634 | 29.661 | 3.973 |

Estimate uptime by adding the log timestamp difference since `boot_progress_ams_ready` to its reported uptime, assuming a stable clock over that interval. Capture ends cluster within 18 ms while readiness varies by 1.304 s. Treat these as logging cutoffs. The reset time and cause remain unknown.

Each capture shows an enforcing denial of kernel worker read/write access to the XMOS serial port (`ttyHS2`). Static inspection of the candidate kernel shows the Bluetooth serial path clears its handle on open failure. The XMOS path retains the error value and a conditional read path checks only for a nonzero handle. A 3.5 s delayed work item in the power sequence has a different callback from the UART read. Timing alone cannot establish that the read ran or caused a kernel fault.

## Offline kernel logging and XMOS checks

No additional R9 start or USB operation. The following checks preceded the physical logging trial. The physical reset cause is still open.

### Kernel logging

The verified Android 14 system sets `ro.debuggable=0`. No explicit `ro.logd.kernel` assignment appeared in the inspected partition property and init files. The shipped logd defaults kernel collection to debuggable builds without the low-RAM flag, then reads the explicit override. The R9 kernel has PRINTK and no PSTORE. A later boot may lose the final kernel messages.

In a disposable offline ARM64 QEMU guest, ran the verified image's logd and logcat with synthetic properties, a minimal scheduler profile and a shell client (UID 2000, log group). Exercised three configurations in each of three tests. The two controls, property absent and false, produced no marker. True opened /proc/kmsg and delivered both priorities in a buffer dump, a monotonic dump with simulated FiiO messages and a live filtered stream. The live test excluded an unrelated line. The open error had an empty tag, so filtering only by the FiiO tag would miss it. The tested stream was:

```sh
logcat -v threadtime -v monotonic -b kernel -T 1 -e 'xmos_uart_open|xmos_read_version_work'
```

Synthetic markers are test inputs. The guest used standalone logd, omitted Android init and did not exercise the R9 policy. Separately, the candidate logd.rc supplies /proc/kmsg and SYSLOG. Platform policy permits init and logd to read proc_kmsg, logd to read the kernel log and shell to connect to logdr. No new SELinux rule identified. Live property values, service startup, filtering and USB delivery still need verification.

### XMOS shutdown hypothesis

The last host line in the first direct-audio capture is a change event on I²C bus 6 at address 0x38. Both matching embedded device trees in the candidate boot image map that controller and address to enabled `fiio,xmos316`. Only one capture contains this event. Its payload is missing and multiple driver paths can emit it.

The candidate and enforcing boot images matched. Using the kernel hash below and its embedded symbol table, traced the following sequence:

1. Bluetooth version work schedules `xmos_read_version_work`. Starting from power off, the XMOS worker powers up and checks for an ATVER reply. The UART open failure leaves a nonzero error in the stored handle.
2. With no reply the worker requests 100 ticks then eleven 20-tick waits, including the final transition. At 100 Hz that totals 3.20 s plus power sequencing, FPGA work, scheduling and other overhead. The model does not account for the entire observed 3.95–3.97 s interval.
3. Player mode 2 skips the power-down call. Otherwise the power-off branch can send a zero-rate event and then pass a nonzero handle to filp_close. This path needs no incoming serial data. The separate 3.5 s connection notification does not establish that a UART read occurred.

Five branch-model checks passed against the decoded constants and call targets. A failed open with no reply and assumed mode 0 reached an invalid close. Mode 2 and a cleared handle skipped it. A valid reply with a valid handle and an already-powered case with a valid handle both modeled normal closes. This was a control-flow model, not execution on the physical driver. Actual mode, timeout, close and panic remain unobserved. The next boot's bootstat reported only a generic reboot.

The next diagnostic candidate would enable only `ro.logd.kernel=true` on a private system copy and collect a narrow live stream over authenticated USB. Test the build delta and reversal offline first. Enabling logd can expose additional kernel messages to authorized readers even with a filtered host capture. Keep the user build, stock policy, ICE and B firmware intact. No approval for another boot or flash is implied.

## Physical ICE checker trial

At the end of this earlier trial the bootloader selected B with A unbootable and zero retries. B reported successful, bootable and seven retries. USB briefly reported an unauthorized ADB transport before Fastboot returned. Its OS was not confirmed. B firmware was not written, but userdata is shared and was erased once. Do not assume B can use the trial data. No further erase, activation or boot is approved by this trial.

The [signed pair](#signed-ice-checker-candidate) passed preflight. A was active with two attempts. Android 10 fastbootd did not expose snapshot status. The last B check reported none. Only system_a and vbmeta_system_a were flashed, with unchanged expected capacities and B flags after each. One userdata erase and one host reboot request followed. Both observed starts matched the new combined digest, Android 14, slot A, SELinux Enforcing and file encryption on ext4 with inlinecrypt. Primary audio handle 10 loaded both times.

| Observation | First A start | Automatic second A start |
|---|---|---|
| /data/local inode and links | 1391281, 5 | 1391281, 5 |
| /data/local/tmp inode and links | 1391282, 2 before recorder creation | 1391282, 3 with recorder directory |
| /data/lost+found inode and links | 11, 2 | 11, 2 |
| Host log | 995,955 bytes, Activity Manager ready at 29.634 s | 792,754 bytes, Package Manager ready at 18.173 s |

The second start reported the original on-device startup.log at 925,696 bytes and a zero-byte recorder error file. The recorder was started only on the first boot. File size and identity evidence support directory persistence. The subsequent retrieval above verified the file. System and user 0 device-encrypted key references repeated. On the second boot vold created a credential-encrypted key, reported a policy mismatch on /data/data and then reported setting its policy successfully. The previous /data/system_de/0 failure did not recur in the capture. Persistence of credential-encrypted app data remains unverified.

The display went black and neither start confirmed boot completion. No fatal exception or definitive restart cause was captured. Preserve the trial data pending a separate recovery decision. The next diagnostic priority is the interval after the first host log stops. Earlier retry counts and reader instructions below are historical.

## Physical storage investigation

**Earlier reader trial.** The reader stops before `init_user0` and cannot boot the Android UI. Keep the unit at the bootloader pending a reviewed next step. The reader attempts a timed return to the bootloader, but USB reboot requests timed out. Automatic restarts consume A retries and risk fallback to B with incompatible shared data. Keep the amplifier muted. No image in this experiment is for distribution.

The audio trial's local recorder grew from 495,616 to 954,368 bytes before USB disconnected. The concurrent host copy reached Activity Manager readiness at 28.33 seconds. The next A reader could find neither the startup directory nor, across subsequent starts, synced markers under tmp, tests and tests/unrestricted. No reset occurred between marker creation and lookup. Enforcing remained active. The first recorded storage key reference matched across the audio start and three reader captures. The per-boot reference changed as expected. Matching references alone do not prove that filenames or file contents can be read.

The live mount was read-write ext4 with inlinecrypt on mmcblk0p71. A denial for e2fsck on mmcblk0p46 concerned a different block device. The parent `/data/local` retained inode 1933313. The tmp inode changed from 1933341 to 1933351 to 1933358. The last parent link count was five, consistent with three direct subdirectories. The packaged init requests encryption=Require with the default reference on the parent. Only /data/per_boot explicitly requests the per-boot reference in this sequence. No explicit cleanup of /data/local was found in the scanned init and shell files.

### Observation without child creation

The private observation image was made from the reader system (SHA-256 `34a3614d93014fa653ff3696a27d1bb1bf04717cc033ffa04f1081d3de471601`). In its raw filesystem, verify the 58,376-byte `/system/etc/init/hw/init.rc` at block 98151 (4096-byte blocks, SHA-256 `b43777f47031f4c6b3a4ef0b60c0f045d473e2423ffc37c0b00c15e08e9bcdb4`). Replace only the seven mkdir lines below /data/local with spaces preserving newlines. The targets are tmp, traces, tests and tests/{product,system,unrestricted,vendor}. Retain the parent and its policy. Verify every other byte, inventory and filesystem, then rebuild the tree and child signature as for the audio diagnostic.

The exact diff, Mac and Linux raw hash comparison, read-only e2fsck and both AVB levels passed. Only system_a and vbmeta_system_a were flashed for the observation. Android reported A, Enforcing and expected combined digest `21a479ac4c4f7e7929d9414b0df3299896d4fd4f164d0af055a715a6c6d174fb`. No wipe, change to encryption or B firmware write occurred during this observation.

At uptime 18.59 s, the same /data/local inode now had two links. The three direct subdirectories were absent before recreation. /data/lost+found had **614 links**. This suggests detached directory trees. There is no baseline count or mapping to the missing files. Shell could not read /dev/fscklogs/log. Keep that access boundary intact. The Android 14 e2fsck binary reports 1.46.6 and contains a different-policy diagnostic absent from the stock 1.45.4 binary. Android 14 [pass 2](https://android.googlesource.com/platform/external/e2fsprogs/+/android-14.0.0_r1/e2fsck/pass2.c) checks encrypted names and parent/child policy consistency. This identifies a possible mechanism, not proof of repair on this volume.

The R9 returned to bootloader with two A attempts remaining and B successful, bootable with seven. Both attempts were subsequently used in the ICE checker trial. Preserve checking and SELinux enforcement. The original restart after Activity Manager readiness is still unexplained.

### Offline reproduction of directory loss

**Leading explanation for the repeat-boot failure.** A full check by the Android 14 binary can detach an entire subtree that the R9 kernel considers valid. This result does not establish the cause of the first Android restart. No R9 boot or write was used for this investigation.

In the decompressed candidate.2 ARM64 kernel (SHA-256 `b6b7172bd89da3849440a54c58cb2f695aaf336ce8ce6a124dd5af558e15dde1`), offsets are relative to the uncompressed image. The policy setter at `0x24fde0` builds a context without the extra flag. In `fscrypt_inherit_context` at `0x250720`, mode 127 (ICE) and storage type sdhci lead to an OR of 0x10 into byte 3 of the child context. The storage helper at `0x2511a0` examines androidboot.bootdevice. The kernel's ICE comparison at `0x24fa98` checks the descriptor and modes and masks the flags difference with 0xef. An independent review confirmed these branches. Both boot device trees at boot.img offsets 0xf90000 and 0xff8d28 identify the nonremovable controller at c0c4000 and name c0c4000.sdhci in the vendor path, consistent with the captured mmcblk0p71 mount. The logged c084000.sdhci string concerns the separate card slot.

Ran the original ARM64 checkers and corresponding libraries in an isolated QEMU initramfs using the pinned guest kernel and BusyBox. The harness used the bootstrap linker with a private library path, synthetic metadata and no real keys, journal replay, device storage or Android framework. The Android 12 checker was 1.45.4 (`f28e713a2dadc506fd36a63a34a75117a20bfd2ec36afd66c9545d0eccefee88`). Android 14 was 1.46.6 (`edd9a425bd6a967bea5e17f1186b9615a9562b3739d542363a096ae69b937437`).

To reproduce, use a disposable 16 MiB ext4 image with 4096-byte blocks, encrypt enabled and orphan_file, metadata_csum and 64bit off. Give a directory three children and the last child four subdirectories. Use 16-byte placeholder names, encrypted inode flags and 28-byte v1 encryption contexts with modes 127/4, identical dummy descriptors and distinct nonces. Set parent flags to 0 and descendants to 0x10. Compare fresh copies against matching 0/0 and 0x10/0x10 ICE trees and a matching AES tree. Also exercise a separate synthetic AES mismatch as a negative control. Verify links by inode after each run and follow with a forced read-only check.

| Input and repair invocation | Android 12 parent links | Android 14 parent links |
|---|---|---|
| Clean, `-y` | 5 | 5 |
| Clean bit cleared, `-y` | 5 | 2 |
| Clean, `-f -y` | 5 | 2 |

All twelve comparisons across the two fixture variants matched expectations. On the isolated mismatch Android 14 reconnected exactly three directories to lost+found (2 → 5 links), leaving the nested directory at six links. Matching controls remained intact. On the clean unforced copy a subsequent read-only full check still reported the mismatch. The [Android 14 mount code](https://android.googlesource.com/platform/system/core/+/android-14.0.0_r1/fs_mgr/fs_mgr.cpp) can request a forced check after an unclean shutdown or mount failure. The physical run's actual invocation, on-disk flags and repair transcript remain unobserved. Preserve normal checking and encryption. The offline compatibility experiment below addresses this mechanism.

### Offline ICE checker fix

**Offline tests passed. A held the observation reader at this stage.** The [builder](../scripts/r9-m6-fsck.py) takes the pinned private M6 audio image with normal startup and writes a new unsigned raw filesystem. It refuses other builds and existing output paths. Do not flash the raw file. The offline experiment used no boot attempts and does not recover files already moved to lost+found.

At checker offset `0x441f4`, eight ARM64 instructions build the 12-byte comparison record after the original version and length guards. Only the exact header `01 7f 04 10` maps to `01 7f 04 00` in memory. This makes the two forms equivalent in either order. The eight descriptor bytes are copied unchanged. No xattr writes, library substitutions, fstab changes or SELinux changes were added. Scope is every filesystem checked by this R9-specific executable with that exact header. Do not reuse it for other builds. The change does not establish the cause of the initial black screen.

From the repository root use a fresh private output path.

```sh
umask 077
mkdir -p inbox/m6-fsck
python3 -B scripts/r9-m6-fsck.py inbox/m6-audio/system.img inbox/m6-fsck/candidate.raw
e2fsck -fn inbox/m6-fsck/candidate.raw
```

Two builds matched SHA-256 `6304c81cbc4fd3c85c71d29f6359b932e5f7c9489b7a8661fce47eb132566051`. Every raw byte outside the 32-byte region at offset 363078132 matched the audio source. Linux e2fsck 1.47.2 passed all five phases. The guest executed the extracted checker (SHA-256 `1d27bede5af4fbd1cc9f5e300349feafbc762a469ffd6668c9fefc7bb7e88936`).

#### Repeat the ARM64 checks

Use the existing private lab in `inbox/fsck-lab`. Keep the ARM64 kernel at `kernel`, static BusyBox at `root/bin/busybox` (both pinned in [runtime.sha256](../scripts/framework-guest/runtime.sha256)), and empty root/{dev,proc,sys,tmp} directories. Under root/{a12,a14,fixed}/system stage each original bootstrap linker as bin/linker64, the corresponding bin/e2fsck, bootstrap libc, libdl and libm plus the checker dependencies in lib64. The fixed tree copies a14 with only bin/e2fsck replaced by the builder output's checker. Use a dedicated lab with no personal files. The guest uses LD_LIBRARY_PATH and emits expected missing Android linker configuration warnings. It exercises the binaries without a full Android boot or hardware encryption.

Generate fresh synthetic controls with the [test helper](../tests/test-r9-m6-fsck.py) on Linux using e2fsprogs 1.47.2 and /usr/sbin on PATH. Transfer just the two compressed fixture files to the Mac lab's root directory if using a separate Linux VM.

```sh
python3 -B tests/test-r9-m6-fsck.py --fixture controls.gz isolated.gz
```

Run on the Mac from the repository root. [Guest init](../tests/r9-m6-fsck-guest.sh) operates on disposable copies in guest RAM.

```sh
umask 077
lab=inbox/fsck-lab
cp tests/r9-m6-fsck-guest.sh "$lab/root/init"
chmod 700 "$lab/root/init"
(cd "$lab/root" && find . -print | cpio -o -H newc > ../initrd)
qemu-system-aarch64 -machine virt,accel=tcg -cpu cortex-a72 -smp 2 -m 1024 \
  -nodefaults -nic none -display none -monitor none -serial stdio -no-reboot \
  -kernel "$lab/kernel" -initrd "$lab/initrd" \
  -append "console=ttyAMA0 loglevel=3 panic=-1 enforcing=1" </dev/null >"$lab/guest.log"
python3 -B tests/test-r9-m6-fsck.py "$lab"
```

Passing the lab path enables all five tests. The nine tree runs compare clean, dirty and forced checks across all three binaries. Original Android 14 detached the three children on dirty and forced checks. Both Android 12 and corrected Android 14 preserved them in all cases. The two additional forced runs compared eleven policy pairs. The corrected checker preserved all four compatible pairs and still repaired all seven deliberate mismatches covering descriptor, flags, contents mode, filename mode, AES and v2. Read-only rechecks were clean after repair. The [signed candidate](#signed-ice-checker-candidate) has since passed offline review.

### Signed ICE checker candidate

**Offline review and signing complete. No device action taken.** Independent review of commit `31194e5` confirmed the context bounds, ARM64 registers and branches, eight descriptor bytes, exact comparison and 32-byte change boundary. The reviewer also checked the guest fixtures and results. At signing, the observed state was A active and bootable, B successful and bootable with seven retries. Recheck live state before any authorized trial.

Private files in `inbox/m6-fsck/signed` include development ADB trust. Keep them out of Git and release bundles.

| Target | File | Bytes | SHA-256 |
|---|---|---:|---|
| system_a | system.img | 1251303424 | `15fb3fa139496ed0c91083456afaea89d2c227576c3f776cc178436efffffe0f` |
| vbmeta_system_a | vbmeta_system.img | 4096 | `ec856c4f1bca3d25133907f19e2e0700fa405b1b8038ac90ce9f2f1f6e8da97e` |

The system SHA-256 hashtree uses the raw digest as salt and no FEC. The existing [AVB builder](../scripts/r9-m6-avb.py) signed the child twice with identical bytes. Only the system descriptor changed from the audio trial. Both pinned signing identities and the full offline chain passed verification, with flags zero, parent index 0 and child index 1644019200 at chain location 2. Expected combined digest is `7171ebea5b0f9242a6cc65687f83f32fc4fce5ae793bf15cf7b41d0789acb012`. The verifier rejected a damaged signature and the earlier audio image paired with the new child. All five checker tests passed again with the executable extracted from the final system image.

The parent remains unchanged. Verification used the Android 12 reference recovery while A previously showed Android 10 recovery. The offline result cannot establish live bootloader acceptance. No existing data was repaired. For a separately approved A-only trial, distinguish old storage damage from first-start behavior, coordinate physical return to the bootloader before automatic fallback, and authorize any shared userdata erase separately. Do not modify B firmware, encryption or SELinux.

## Physical audio binding trial

**A started System UI but rebooted to recovery. Daily use remains NO-GO.** Two clean starts with the normal-init private diagnostic passed primary-user setup. Both USB logs ended around primary audio initialization. The second showed DeviceHalHidl NOT_ENOUGH_DATA on getMasterVolume and getMasterMute. The candidate still used the M4 preload despite the [later lab result](android-14-startup.md#primary-audio). The existing encryption policy conflict explains a subsequent failure and does not establish the original cause.

The A-only trial replaced the preload with the lab's direct dependency in the 64-bit 6.0 adapter. The authenticated diagnostic still includes development host trust. Both AVB levels verified offline, the raw filesystem digest matched across Mac and Linux, e2fsck passed and all 3,575 entries matched the expected inventory. B fastbootd reported no snapshot. B remained successful and bootable through the writes, shared userdata erase and A activation. No B firmware was written. Recheck flags before further action.

On the R9, A reported Android 14 and Enforcing. AudioFlinger loaded primary handle 10 and opened 48 kHz streams. No DeviceHalHidl transaction failure appeared in this capture. A2DP returned -22. Activity Manager reached readiness at 29.241 seconds and launched System UI. USB logs end during codec probing without a captured fatal exception. The owner observed a black screen, reboot and recovery warning. Playback, boot completion and the cause of the restart remain unverified. Avoid further resets without a new evidence collection plan.

### Reproduce the offline audio edit

Use a fresh, disposable 1,241,513,984-byte raw filesystem copy from the verified candidate.2 system before adding the AVB footer. Never distribute a developer-authorized image. From the repository root with the lab e2fsprogs tools on PATH, run the following against that copy only. The debugfs steps assume the original translated client has one link and the destination is absent. Stop on any unexpected output. The script pins all four files and replaces the preload with blank lines to preserve file size.

```sh
python3 -B tests/test-r9-m6-audio.py
debugfs -w -R 'ln /system/lib64/r9/android.hardware.audio@6.0.so /system/lib64/hw/r9.so' inbox/audio-work.img
debugfs -w -R 'set_inode_field /system/lib64/hw/r9.so links_count 2' inbox/audio-work.img
python3 -B scripts/r9-m6-audio.py inbox/audio-work.img
e2fsck -fn inbox/audio-work.img
```

The output is an unsigned filesystem. Verify the full inventory, rebuild the system hash tree and sign the matching child metadata with the existing development identity before any hardware consideration. Keep the generic client, VNDK 31, vendor and enforcing policy unchanged. This experimental edit is separate from the pinned candidate.2 builder.

## Primary user storage diagnostic

**Android 14 executed on A with SELinux Enforcing and VNDK 31. Boot completion remains unverified.** A private diagnostic changed the init recovery prompt to show the full menu while preserving the failure reason. The owner photographed both the reason and command line confirming `init_user0_failed`. A separate early USB diagnostic ran the same `vdc --wait cryptfs init_user0` before framework startup. Authenticated ADB reported A, release 14 and the expected diagnostic vbmeta digest. The diagnostic intentionally stops before framework startup. Do not use it as a normal boot image.

- Vold created the credential-encrypted key and loaded the device-encrypted key. It recovered from a conflicting policy on `/data/data`, then failed to apply the device-encrypted policy to `/data/system_de/0` because an existing policy differed. The requested policy was v1, modes 127/4, flags 0. This explains the observed repeat failure. The reason for the initial failure after a reset remains unknown.
- The early USB session disconnected before a confirmed bootloader return. Recheck the live slot and flags. Replace the bounded diagnostic with the normal-init authenticated pair before a clean first-boot capture. Keep logging private and remove development host authorization from the final build. Preserve encryption, enforcing policy and B. A reset destroys shared data on both slots.
- The owner reached full recovery using the lower rear button during startup. Android 10 recovery offers Reboot to bootloader. From green START, the Mac successfully requested userspace fastbootd via `fastboot reboot fastboot`. Verify identity, active slot and capacities again after every transition. A's older fastbootd lacks snapshot status. B's fastbootd reported none. Repeated starts exhausted A retries once during diagnostics and the bootloader fell back to B. No diagnostic write targeted a B partition.

## DTBO repair and private diagnostics · 2026-12-27

**A reached an Android animation and then Android 10 recovery. No completed A boot yet.** The first fallback had marked A unbootable. With B active, fastbootd accepted the pinned Android 12 dtbo_a. B booted with unchanged maps, AVB digest and RGB APK. After erasing shared userdata again, reactivating A and rebooting, USB briefly exposed unauthorized ADB. The owner saw Android startup, then the recovery data warning. The owner confirmed the recovery factory reset. The same animation and warning recurred. Avoid further reset retries. The photo identifies Android 10 recovery QKQ1.200920.002/FiiO06250250. A recovery version does not identify the running system. B firmware remains the fallback, but its user-installed release app was wiped again.

The private diagnostic system image adds the local development host's public ADB key at the standard /adb_keys location for early authenticated shell logging. Keep it outside distribution and Git. The diagnostic adds no root access, SELinux policy changes or authentication disablement. All 3,573 original filesystem entries, file contents, modes, owners and security attributes matched candidate.2. The new file has mode 0644, root ownership and adb_keys_file context. The pinned e2fsck passed. The rebuilt child vbmeta reproduced twice and both chain levels verified against the provisional references. The original parent and enforcing boot remain unchanged. Recovery on A differs from the reference build. Target only system_a and vbmeta_system_a for this diagnostic and replace both with a non-diagnostic pair when finished. Recheck active slot, bootability and all capacities in userspace fastbootd first. Never reuse the old placement model as the live map. The ZIP is deferred.

## Physical Stage 5 checkpoint · 2026-12-27

**Android 14 did not complete its first boot. Android 12 B returned to the home screen and RGB Lab 0.4 was reinstalled.** The owner approved the shared-data wipe, A activation, first attempt, one subsequent START and release app restoration. No further device action is authorized by this record. Do not repeat the wipe, switch or flash as a diagnostic.

- The preflight matched Stage 4. Userspace fastbootd reported B successful, snapshots none and unslotted physical userdata matching Android's size. Erasing only userdata returned OKAY. Its type query and explicit ext4 format failed with `Fastboot HAL not found`. Both builds specify formattable ext4. No separate metadata erase or B firmware write was requested.
- Fastbootd accepted activation of A and reported A current, unsuccessful and eligible, B successful and eligible. Normal reboot reached bootloader Fastboot (sdm660, userspace no) with START selected. A still had six retries and both slots were eligible. Boot failure reason variables were unavailable.
- One approved `fastboot continue` lost the USB response (e00002ed). Android ADB subsequently appeared unauthorized. After owner authorization Android reported **_b**, Android 12 eng.FiiO.20241105.121144, completed boot, reboot,factory_reset, previous reason reboot,fastboot. No host command selected B. Neither the stage reached on A nor the mechanism of automatic return is established. No accessible pstore or last_kmsg and no specific failure in filtered B logs. Current A retry count and eligibility are unknown.
- Both lpdump section hashes match Stage 3. B's reported vbmeta digest matched Stage 4. File-encrypted ext4 userdata mounted, updater idle, audio server running, both LED nodes present. The wipe removed installed apps and preferences. Installed the pinned Android 12 release APK only and verified version 0.4 and the original SHA-256. No notification access or lighting automation was enabled. Physical RGB, audio and application data restoration remain unverified.

### First boot diagnosis · DTBO mismatch

**Leading hypothesis, no retry performed.** The live B audit reported DTB 1, DTBO 7, MSM ID 0x13d and the SDM 660MW external audio MTP board. This identifies the [working overlay selection](https://source.android.com/docs/core/architecture/dto/implement). A's raw bytes and actual selection remain unobserved. The [FiiO 1.0.6 OTA](https://r9pack.fiio.net/beta/R9-update-1.0.6.zip) matches the historical build, pinned Android 10 boot and all three pre-resize A logical sizes. Selected OTA blocks passed operation and partition hashes. Android 10 and 12 stock AVB signatures verified under their matching embedded public keys.

DTC 1.8.1 fdtoverlay test on the SDM 660 base (Android 10 index 8, candidate index 1) with overlay 7 gave the following results. Candidate.2 boot rebuilt byte-identically from the reviewed RGB boot. Its ramdisk and base trees match Android 12.

| Base | Android 10 overlay | Android 12 overlay |
|---|---|---|
| Android 10 boot and recovery | Pass | Pass |
| Candidate.2 boot and Android 12 recovery | FDT_ERR_NOTFOUND | Pass |

Android 10 overlay 7 targets `rmnet_ipa` in fragment 69. This is its only missing symbol against candidate.2. The stock Android 10 ABL contains a UFDT overlay failure path and [Android 10 libufdt](https://android.googlesource.com/platform/system/libufdt/+/android-10.0.0_r1/ufdt_overlay.c#261) rejects unresolved symbols before kernel startup. Both stock recovery images contain their respective embedded overlays. The offline result establishes an incompatible pairing, not the cause of the observed fallback.

Candidate.2's parent authenticates Android 12 DTBO and recovery prefixes. Both fail against 1.0.6. The development keys differ from both stock builds. The child index at location 2 matches Android 12 (1644019200 versus Android 10's 1596585600). No direct evidence of rollback rejection. The reference kernel lacks CONFIG_PSTORE.

Proposed first change under separate approval only: replace dtbo_a with the existing 8 MiB Android 12 stock dtbo.img (SHA-256 `0ee31c686f8912733cd78bc4c8899eb03c6fde967318689a2f85506e731cb56e`) while B stays active. Preserve recovery, B and both bootloaders. Recheck B and A flags before considering another boot. A's recovery descriptor, firmware and key acceptance remain unresolved. B has initialized shared userdata again. No automatic retry or reset.

## Physical Stage 4 checkpoint · 2026-12-27

**Candidate.2 staged on A. Android 12 RGB is running on B. Do not repeat the resize or flash.** The owner accepted unresolved AVB compatibility for staging only. No slot selection, A boot or wipe was authorized or performed. The audit summary above is historical.

Both Stage 3 map pins and all seven local files passed preflight. Fastbootd on the previously identified recovery transport reported B current, successful and bootable with no snapshot before and after each write. Explicit targets in order were system_a, product_a, vendor_a, system_ext_a, boot_a, vbmeta_system_a and vbmeta_a. The host requested same-size logical resizes and printed sparse header warnings on the raw logical images before splitting them for the 256 MiB transfer limit. All 17 sends and corresponding writes returned OKAY. Recovery and DTBO were left untouched.

Normal reboot completed on the original Android USB identity, B build eng.FiiO.20241105.121144, updater idle. Both lpdump sections matched the Stage 3 pins below. The only audit differences were timestamps. Reported B vbmeta digest, RGB Lab APK hash, SELinux mode and running audio service matched preflight. Both LED color nodes and the installed app packages were present. No physical playback or lighting test, raw device readback or Android 14 runtime verification occurred.

Next decision is a separately authorized first boot and shared-data transition. A recovery and DTBO identity, key acceptance, rollback behavior and automatic fallback remain unresolved. Do not infer bootability from transfer success.

## Physical Stage 3 checkpoint · 2026-12-27

**A resized, Android 12 RGB running on B. Do not repeat the resize or boot A.** The owner approved stages 1–3 only. From verified B, userspace fastbootd reported unlocked, two successful slots and no snapshot. Its USB serial differed from Android's. The single newly enumerated endpoint matched the product, shared super and seven original logical sizes. With B active, fastbootd resized system_a, product_a and vendor_a in order, then created system_ext_a. All four operations returned OKAY. B sizes and eligibility passed after each. No image flash, slot change or wipe occurred. Treat Android 10 on A as lost regardless of boot flags.

Both post-reboot lpdump tables match except for slot number. All four B entries and their group match original slot 1 exactly. All eight logical sizes match the rehearsal, with no overlapping extents. Actual A sectors in logical order (end exclusive, 512 bytes each) supersede the hypothetical placements below.

| Name | Bytes | Physical intervals | Group / attributes |
|---|---:|---|---|
| system_a | 1251303424 | [2048,2446000) | qti_dynamic_partitions_a / readonly |
| product_a | 338198528 | [3280208,3871936), [2446000,2514816) | qti_dynamic_partitions_a / readonly |
| vendor_a | 710205440 | [3871936,4852288), [2514816,2921584) | qti_dynamic_partitions_a / readonly |
| system_ext_a | 1420394496 | [2921584,3280208), [4852288,7267872) | default / none |

New lpdump section SHA-256 values using the layout checker's boundaries are `13938dcd994dfe6776d984a535471bd781e7fcccf9f210a4fbde8866f67859f6` (0) and `e8476f157db6dfe4f4db9548d5a8abaca7fc9ecbe1ae487db93dcd0bac94176c` (1). Keep historical checker pins for replay only. Before any separate flash decision, review the default group and attributes, split extents and AVB dependencies against this new baseline.

Normal reboot returned to the original Android USB identity on B, completed build eng.FiiO.20241105.121144, updater idle. Reported vbmeta digest, release RGB Lab APK hash, permissive B SELinux and running audioserver matched the preflight. Both LED color nodes were present. No raw payload readback, physical lighting or playback test. No further device action authorized.

## M6 offline review

### Offline installation rehearsal

**Host readback passed. Physical installation remains NO-GO.** The [rehearsal](../scripts/r9-m6-rehearse.py) has no USB, flash, reset or activation mode. It requires Python 3.10+, OpenSSL, the pinned offline avbtool, the original private inputs below and about 18 GiB of temporary space on a trusted local volume. Use a private temporary directory on encrypted storage. No private signing keys are needed. Keep reports and firmware outside Git.

```bash
python3 -B tests/test-r9-m6-rehearse.py
python3 -B scripts/r9-m6-rehearse.py inbox/m6-audit.log inbox/candidate2 inbox/restore inbox/avb-reviewed
```

Both saved R9 audits produced identical JSON on the Mac (SHA-256 `8717ed013a2a92003517fec2e7a9dde053187c50fdf56b3af6c3d815c3a3afe2`). A zero exit means the host experiment passed. The JSON always reports `flashable=false` and `decision=NO-GO`. A mismatch or interrupted run invalidates the experiment. Recheck inputs before repeating. A hard kill may leave private temporary files.

1. Verify the pinned review receipt, every listed file including the B return kit, 25 stock images, candidate.2 manifest, verification receipt and payloads. Reject ambiguous update state, a changed baseline or a different map. Compare boot and both vbmeta sizes with recorded capacities.
2. Create a temporary 12 GiB file. Seed four **stock reference** B payloads at the recorded slot 1 offsets. No live B bytes are available. Other regions start at zero, including the metadata area and old A. Copy the four expanded candidate payloads to the proposed A extents. Compare SHA-256 for every range outside A before and after, then read back B against the stock pins and A against candidate.2.
3. Reconstruct A images from those reads. Copy the physical payload files separately. Check both embedded public keys, signatures, flags, rollback fields, seven descriptors, hashes, hash trees and combined digest with the stock recovery and DTBO placeholders. The combined digest matched the [reviewed chain](android-14-avb-review.md#candidate2-signed-development-chain).

The old A entries represent 2,483,322,880 bytes. Adding 3,720,101,888 bytes of candidate mappings before removing them would exceed the group limit by **888,651,776 bytes**. Reject plans that create both sets in that group at once. The host uses a prospective replacement table and keeps the old sectors reserved. It does not serialize, commit or recover Android logical partition metadata. There is no flashable super image.

**Next decision.** Establish a supported way to read all metadata copies and relevant A bytes and to verify writes independently. The recorded fastbootd cannot fetch partitions. If no such path exists, stop before staging. Require evidence of allocator placement and recovery from an interrupted metadata update, then resolve A firmware compatibility, AVB trust, rollback and [clean return to B](recovery.md#candidate2-return-plan). Rear-button entry is an owner-accepted assumption. Recovery under the selected A chain remains unverified. Do not boot the historical A installation to identify it.

### Direct fastbootd readiness check

At `0994861` on 2026-12-27 the owner chose direct ADB entry and deferred the rear-button test. The checked-in collector confirmed completed Android 12 beta B, unlocked/orange and idle updater. `adb -d reboot fastboot` reached one userspace fastbootd reporting sdm660_64, Android 12, two slots, current B, both successful=yes and unbootable=no, snapshot-update-status=none, secure=yes and unlocked=yes. No slot selection, flash, reset, root or configuration change was requested.

- Android and fastbootd both confirmed physical vbmeta_system_a/b at 65,536 bytes each. The 4,096-byte child fits. All seven logical sizes matched metadata slot 1. system_ext_a could not be opened, consistent with its absence. Super starts at sector 2359296 with zero alignment offset and 512-byte device sectors. This updates the older capacity and snapshot unknowns below. The offline checker still describes its original capture. Slot 2 lpdump returned 129 with no data, and Android snapshotctl lacked permission.
- The live B vbmeta SHA-256 matched the stock Android 12 combined digest `161b6fb8282509637542cfa9d5159f95e6cfd1de3a88418601ea11f8de1bace3`. This identifies the reported metadata, not the patched boot bytes. The installed RGB Lab APK matched the pinned return kit. Shared data is file-encrypted ext4 with inlinecrypt.
- Fastbootd reported fetch unsupported on user builds. Partition hash, retry and stored rollback queries yielded no values. A payload identity, candidate key acceptance, safe metadata publication, clean B reprovisioning and independent recovery remain unresolved. **NO-GO.**
- With B still successful and current, normal fastboot reboot returned OKAY. Android completed startup on B with build eng.FiiO.20241105.121144, kernel 4.19.157-perf, Permissive SELinux and idle updater. Both recorded logical maps, vbmeta digest and RGB APK digest matched before and after. Both LED nodes were present. No physical lighting or audio test was performed.

### Signed chain and A-only plan

**NO-GO for a physical trial.** The [development AVB chain](android-14-avb-review.md#candidate2-signed-development-chain) verified against candidate.2 and provisional stock Android 12 recovery and DTBO. The [clean-data plan](android-14-data-review.md#clean-data-decision) accepts loss of installed data while preserving the B firmware and providing the [Android 12 RGB return kit](recovery.md#candidate2-return-plan). There is no device authorization in this handoff.

The reviewed target list is closed to additional writes. The following sectors are half-open at 512 bytes per sector. The active reference is the slot 1 map. Use its B entries and preserve their group and read-only attributes. Slot 0's older three-partition B map is unsafe as a source.

| Proposed A logical mapping | Protected B mapping |
|---|---|
| system_a [4853760, 7297712) | system_b [12583936, 16188208) |
| product_a [7299072, 7959616) | product_b [16188208, 16614624) |
| vendor_a [7960576, 9347696) | vendor_b [16614624, 17651368) |
| system_ext_a [9349120, 12123328) | system_ext_b [17651368, 18131672) |

The only proposed physical payloads are boot_a (67,108,864 bytes), vbmeta_a (8,192 bytes within 65,536) and vbmeta_system_a (4,096 bytes, both targets subsequently confirmed at 65,536 bytes each). A logical metadata publication in shared super is also required. Slot 2, backup copies and allocator alignment still require validation. Recheck snapshot state immediately before any future operation. Do not assume the recorded gap is writable. The builder emits the proposed intervals and the B map in review.json without issuing any writes.

The intended sequence is to capture and compare all live metadata and dependencies, validate independent recovery and B provisioning, stage verified payloads only in confirmed free extents, and verify readback before publishing the replacement A mapping. Require an interruption-safe publication mechanism preserving active B and its backups. Check the resulting map and payloads before considering A boot and child metadata, then the parent metadata last. Keep B active throughout staging. Verify the entire readback against the accepted chain and preserved B before any separately approved activation and data transition. No available allocator or fastbootd sequence has yet been demonstrated to enforce those placements. An interruption at any point invokes the return plan above.

### Candidate.2 offline verification

**First installation remains NO-GO.** Candidate.2 addresses the categorized RGB denial and build identity mismatch from candidate.1. See [identity, policy and replay](android-14-fiio-candidate.md#candidate2-identity-and-led-access). Android runtime enforcement, selected app context and physical RGB writes remain untested.

The local build used the approved candidate signer. The two signed APKs matched. The reviewed boot and public certificate are byte-identical to candidate.1. System and vendor each matched across two independent builds. The manifest records reuse of the previous verified product and system_ext images. Comparing path, file digest and metadata across 3,573 system and 4,115 vendor entries isolated the changes to build.prop, RGBLab.apk, the candidate marker and vendor_sepolicy.cil. The scoped audio libraries and FiiO service payloads were unchanged.

| Candidate.2 file | SHA-256 |
|---|---|
| `product.img` | `844067638a718bbd4968f9dbd0f42f19c88e6023e54a4174f7ca27f697f16a25` |
| `system.img` | `f50aaebe2a95f0a86b870a51586158f782533cb40e5185358f39ce19ff867f36` |
| `system_ext.img` | `07de5b06e9fcf0c4587dc335e884c3f02c0123f88262268aa3c44a0e3ed6d930` |
| `vendor.img` | `e32072feb92b4a9f4f65bec7f2f9af287da08b162dfaf003fe0a6edf4427b8c8` |
| `boot.img` | `0b43bf572058e66a8efec1b3aedfa52979864316c73965e16bbcfcdeb0087968` |
| `rgb-lab.apk` | `e716787cfef7e7f045a1909f503d949d097cbf47e34261cf0026c29dbc8dcb75` |


All five serialized-image tests passed. Compiling the packaged policy reproduced the intended SHA-256 `be8e27c22e7ab028dba5cb4c36baba37213ef1541aced45f992b6190428b7cd1` with neverallow checks enabled. It passed 299 existing service decisions, 36 candidate decisions including both app category sets, and nine compiled label checks. Both VNDK 31 architectures and all four AVB hash trees passed verification. The receipt SHA-256 is `65f9230e9ccae971b78173a435e902e0603a924504cf47d62d03b5f9eb8d947f` for manifest `cb424327ff7eb768a389a9d829584791fbe6e9eaaffb764e8c4e9abe637a708f`. The expanded sizes are unchanged, so the A-only model below still applies.

Use the ignored Mac directory `inbox/candidate2` for this build. Original candidate.1 hashes, limitations and test results below remain historical. The separately built development metadata above covers these files. Physical recovery, A firmware dependencies, shared data and key preservation remain unresolved. No R9 commands or M5 Android guest runs occurred.

### Candidate.1 failure control

**NO-GO for candidate.1.** The [boot and policy review](android-14-boot-review.md) reproduced an LED write denial with both modeled Android app identities. The original 15 decisions used an uncategorized subject. The [AVB review](android-14-avb-review.md) found five incompatible stock descriptors and two missing replacement metadata images. The [shared-data review](android-14-data-review.md) found no demonstrated rollback for the shared ext4 data and hardware-bound keys. That review left candidate.1 intact. No device access occurred during the review or candidate.2 work.

### A-only allocation model

The [offline checker](../scripts/r9-m6-layout.py) pins both saved lpdump sections, each reviewed manifest and its corresponding verification receipt, then hashes the four expanded logical images and bundled files. Run from the Mac checkout with the retained private evidence. Changed inputs require fresh review. A zero exit confirms only that the model fits this recording. The result always reports NO-GO.

```bash
python3 -B tests/test-r9-m6-layout.py inbox/m6-audit.log
python3 -B scripts/r9-m6-layout.py inbox/m6-audit.log inbox/candidate2
```

The model assumes 1 MiB start alignment and 512-byte sectors. Each end is exclusive. It excludes every existing extent in both observed maps from placement.

| Replacement entry | Start | End |
|---|---:|---:|
| system_a | 4853760 | 7297712 |
| product_a | 7299072 | 7959616 |
| vendor_a | 7960576 | 9347696 |
| system_ext_a | 9349120 | 12123328 |

This leaves 235,831,296 bytes before B after alignment. The replacement group has 1,594,671,104 bytes of headroom. The old A sectors can remain untouched in this calculation, but the old A entries cannot coexist with the proposed entries inside the group. Removing the old mappings loses normal access to those images. No Android 10 restoration is implied.

### Proposed write boundaries and return

1. Before preparing any operation, reconcile all three metadata slots and backups, active B mappings, attributes, block alignment, snapshot state and A firmware identity. Resolve slot-selected modem, Bluetooth and DSP compatibility. Require actual target identities and capacities, including vbmeta_system. Reject a changed baseline.
2. The proposed scope is the four A mappings above, their A payloads, boot_a and a verified pair of A vbmeta images. Publication requires a reviewed logical metadata update inside shared super. Prove the allocator's actual placement, intact active B map and recovery at interruption points offline first. Generic resize does not guarantee these offsets. Exclude B payloads, both recovery partitions, both DTBO partitions, firmware, physical metadata and userdata. No raw super replacement. If dependencies require wider changes, stop and revisit the plan.
3. Before any slot selection, require matching readback of targets and protected mappings, a verified recovery route independent of Android, and a tested data and key preservation strategy. A mismatch or interrupted operation means stop, preserve evidence and keep B selected if still active. No automatic retries, wipe or reset.
4. A future separately authorized return would use independently reachable recovery fastbootd, verify identity and B availability, and select B only if required and approved. Verify boot completion, successful flag, credential unlock, media, settings, audio and both RGB zones. If recovery, B or keys are unavailable, stop. The verified Android 12 files alone cannot recreate shared secrets or guarantee restoration.

Retain `inbox/integrated-final` as the original candidate.1 control. The layout checker also accepts that exact pair of historical manifest and receipt. A clean full rebuild can have different provenance metadata even with identical images. Review those differences before adding any new pair.

## Fresh session prompt

> Continue the FiiO R9 Android 14 port locally using current main. Read AGENTS.md, README.md, backlog.md, this handoff and the integrated candidate guide. Review the retained candidate.json, verification.json and SHA256SUMS before reuse. Continue M6 from the recorded audit and integrated offline candidate; do not repeat unchanged baseline or M5 guest work without a specific decision it can change. Preserve Android 12 RGB on B, both VNDK 31 ABIs and enforcing SELinux. The candidate signing key is private and differs from the release key. Resolve independent recovery, the A-only layout/shared-data plan and AVB trust/rollback before recommending a first installation. No device action is authorized by this handoff; obtain separate explicit approval for hardware transitions, installs or persistent changes. Maintain documentation and the backlog, commit and push authorized work. Release goals remain a stable Android 14 R9 with full RGB Lab, functional FiiO audio and current verified security coverage, plus a reproducible safeguarded installation ZIP.

## Evidence to carry forward

- [Hardware history](hardware-findings.md) and [migration record](advanced-installation.md) support stock Android 10 1.0.6 on A and Android 12 beta `eng.FiiO.20241105.121144` with the RGB boot patch on B. Both slots previously had successful boot records. A has not been boot-tested since migration. Neither the letters nor the flags establish current contents.
- [Recovery evidence](recovery.md) shows userspace Fastboot (fastbootd) accepted slot selection both ways. Bootloader Fastboot rejected slot selection and RAM boot. A successful file transfer proves neither. Recovery after a failed experimental boot remains unproven. The owner accepts possible userdata loss. No wipe is authorized.
- [M4](android-14-image.md) is four offline images totaling 3,720,101,888 bytes against a historical group limit of 5,314,772,992. The later integrated offline candidate adds a statically verified enforcing-configured RGB boot. There is no hardware-validated Android 14 boot, device trust chain or install package. AVB algorithm NONE provides no signing assurance. [FiiO and RGB integration](android-14-fiio-candidate.md#integrated-offline-candidate) is available as a separate offline candidate. Never flash M4 or a guest overlay.
- [Guest checkpoint 9e4a272](https://github.com/sgorman71/r9/commit/9e4a272989fcf371852dc0a9ccdee407bd2b20a1) reached phase 1000 and unlocked user 0. [FiiO Music 3.3.6](android-14-music.md#m52-app-trial) displayed its splash. The 8.01× gain change at indices 5 and 10 was a reference stream. Home, player playback, media access, service delivery, DAC and stability remain open. Extractor crashes and system server restarts need classification before release. Avoid another 135-minute guest run without a specific decision it can change.

## M6 · Read-only Mac audit

Use a local Mac shell with access to the rear USB-C data connection. A cloud checkout cannot inherit that access. Review [working agreements](../AGENTS.md) and check the checkout and pending edits. Use an already authorized USB connection and [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools). If missing, request the needed access or tool first. No device settings changes. The [M1 guest guide](android-14-m1-mac.md) is for disconnected offline work only. No firmware download, signing key, virtual machine or build is required for the audit.

From the repository root run the following. The first block touches no device. Review the [collector](../scripts/r9-m6-audit.sh) before use.

```bash
git status --short --branch
git rev-parse HEAD
bash tests/test-r9-m6-audit.sh
```

After the owner grants local read-only USB access, pause playback, ensure stable power and connect only the intended R9. Run in Bash.

```bash
umask 077
mkdir -p inbox
report=$(mktemp inbox/m6-audit.XXXXXXXX) || exit 1
bash scripts/r9-m6-audit.sh >"$report" 2>&1
status=$?
cat "$report"
printf 'Collector exit %s\n' "$status"
```

The script selects one USB device, checks the exact model, unlocked Android 12 beta B baseline, completed boot and idle updater, then queries boot control, partition metadata, readable boot and recovery hashes. Fastboot is checked on the host for its version only. The [mock test](../tests/test-r9-m6-audit.sh) covers the expected path and rejects mismatched model, slot and non-idle or ambiguous update status. A zero collector exit does not certify the device. Check each command's output and status. A denied, unsupported, empty or inconsistent result is unknown. Do not escalate privileges or change modes to fill gaps.

Record the date, Git revision, tools and a sanitized table in this document. Keep raw logs, serials, firmware, APKs and all keys out of Git. Fill each row with the observation, evidence source and unresolved risk.

| Check | Required evidence | Live status |
|---|---|---|
| Identity and state | Model, kernel, build, system and vendor patch levels, verified boot, lock state, idle OTA, snapshot state | Android 12 B confirmed; unlocked/orange; updater idle; SELinux Permissive; snapshot state unknown |
| Both slots | Count, suffix mapping, current versus next active, bootable and successful flags for each. Explain missing retry data | fastbootd reports two slots, current B, both successful and not unbootable; retry counts unsupported; no slot selection performed |
| Image identity | Compare like-for-like boot digests with [Android 10](../kernel/android-10/README.md) and [Android 12 stock and RGB](advanced-installation.md) references. Account for partition padding. A boot digest alone cannot identify every logical partition | Stock OTA, all 25 stock partitions and stock/RGB boot restore files verified locally; live boot/recovery and A contents still unreadable; M4 verified on retained cloud host |
| Layout | Compare both metadata slots, physical super size, groups, free extents, alignment, snapshots, logical sizes and shared partitions with M4. Check growth of system_ext, product and vendor individually. Protect all B extents and shared firmware | Both metadata copies read; 12 GiB super; group limit matches M4; A needs resizing and system_ext_a; metadata copies differ for B |
| Recovery | Identify dedicated or shared recovery dependencies, verified matching stock restore artifacts and access to fastbootd if Android and ADB fail | Dedicated recovery_a/b present; ADB recovery entry, manual Enter fastboot and return to Android 12 B verified; physical entry and live contents unverified; matching stock recovery artifact verified locally; complete boot dependencies remain open |
| Decision | GO, NO-GO or insufficient evidence for each prerequisite. State whether A is a possible target and separately whether a trial is safe | **NO-GO for installation. A is a possible capacity target only. M6 remains open.** |

If Android cannot establish independent recovery, report the gap. Propose a separately approved, non-writing recovery-entry check using [FiiO's instructions](https://www.fiio.com/newsinfo/891476.html) and the [recorded Fastboot checks](advanced-installation.md). Do not execute the installation walkthrough. Check userspace mode, correct product, slot count, current slot, both sets of flags and an exit path without changing slots. Recovery from a healthy device is weaker evidence than recovery independent of a broken target. Never rely on automatic rollback, ordinary bootloader Fastboot, a factory reset or a working ADB session as the sole fallback.

Before recommending a trial, establish that recovery and the preserved slot remain reachable with the proposed writes, verify matching stock files and restoration steps, and review exact target partitions, AVB descriptors, signing trust, rollback indexes, compatible kernel, ramdisk, DTBO, encryption and shared data risks. Resolve every safety-critical unknown or return NO-GO. Record any further permission required. A favorable audit authorizes no action.

## 2026-12-27 · Physical M6 audit

Evidence baseline: clean checkout of `main` at `ddc704e8e37f7412e484e0bfdb4ed16e2c6c0a49`. The older checkout on the Mac was at `ece76c6` with unrelated untracked work; it was left untouched. All requested Android 14 documents and the audit script were present in the fresh GitHub checkout. Raw collector output remains in ignored `inbox/m6-audit.log`; no serials, dumps or proprietary files are committed.

Host: ARM64 macOS 27.3, build 26C62; ADB 1.0.41 and fastboot 37.0.3-16887417. About 175 GiB host disk space was available. No emulator, package installation or firmware download was needed. The collector mock baseline and four rejection cases passed. The sandbox could not reach the USB device; the unchanged collector then ran with authorized local USB access at 12:01:29 UTC and exited zero. Its individual failures below remain unknowns despite that overall exit status.

### Firmware, boot and security

- Live properties identify `FiiO R9`, Android 12 `eng.FiiO.20241105.121144`, kernel `4.19.157-perf`, current slot `_b`, completed boot, VNDK 31 and ARM64 plus 32-bit ARM ABIs. Vendor fingerprint is `qti/R9/sdm660_64:12/SKQ1.220319.001/FiiO11051208:user/release-keys`. The installed RGB Lab package reports version 0.4, code 4. This confirms Android 12 and the app on B, not the exact RGB kernel bytes or current physical lighting behavior.
- Boot properties report flash lock `0`, vbmeta state `unlocked`, verified boot `orange`, AVB version `1.2` and verity mode `enforcing`. Bootloader version reports `unknown`; rollback indexes, descriptor chain and trusted keys were not obtained. An unlocked state alone does not establish compatibility with arbitrary images.
- **Live `getenforce` reports `Permissive`.** Verity enforcement is a separate mechanism. The Android 14 requirement remains enforcing SELinux; do not copy this baseline's permissive state into the candidate or claim enforcement from the verity property. No SELinux setting was changed.
- System and vendor advertise security patch `2022-02-05`. These are declared dates, not a verification of applied fixes. The pinned Android 14 GSI is also an old fixture; latest security coverage remains an open release requirement.
- Update engine explicitly reported `UPDATE_STATUS_IDLE`. `ro.virtual_ab.enabled` and `ro.boot.snapshot_merge_status` were empty. Snapshot merge status could not be queried; neither blank properties nor an idle updater certify the absence of snapshot state.
- Every `bootctl` query failed with exit 127; it is absent from the checked system, vendor and system_ext binary paths. Boot HAL 1.0/1.1 services are registered, but no client was installed or invoked to change state. At this initial Android-shell audit, slot count from boot control, next active slot, bootable/successful flags, retry counts and merge status were unverified. The separately approved fastbootd follow-up below resolves slot count and successful/unbootable flags, but not retry counts, merge status or an independently reported next-active field. Partition naming and metadata show A/B layout, not these flags.

### Physical layout and capacity

Both logical metadata copies are version 10.0 with three metadata slots, 65,536-byte maximum metadata and no header flags. Both report a 12,884,901,888-byte super partition, first logical sector 2,048 and a 5,314,772,992-byte maximum for each qti dynamic group. Metadata slot 0 describes an older three-partition B layout; slot 1 describes four B partitions. Live mapper sector counts match slot 1. Do not treat the copies as interchangeable or overwrite metadata using the older B map. The third metadata slot was not inspected.

| Logical partition | A bytes, both metadata copies | B bytes, metadata slot 1 and live mapper | M4 image bytes |
|---|---:|---:|---:|
| system | 1,678,417,920 | 1,845,387,264 | 1,251,303,424 |
| product | 302,964,736 | 218,324,992 | 338,198,528 |
| vendor | 501,940,224 | 530,812,928 | 710,205,440 |
| system_ext | Absent | 245,915,648 | 1,420,394,496 |
| Total | 2,483,322,880 | 2,840,440,832 | 3,720,101,888 |

M4 fits the live group ceiling with 1,594,671,104 bytes of nominal group headroom. Relative to A, product needs 35,233,792 additional bytes, vendor 208,265,216 and the new system_ext 1,420,394,496; system can shrink by 427,114,496. Net growth is 1,236,779,008 bytes. These figures establish capacity plausibility only, not a validated allocation or install procedure.

A occupies super sectors `[2048, 4852288)` in both copies. Live B occupies `[12583936, 18131672)` in slot 1. The intervening unallocated interval is 3,958,603,776 bytes; together with existing A allocation it exceeds M4's total without entering those B extents. This is arithmetic from reported extents, not a reviewed lpmake/fastbootd plan. Preserve B's live extents and all dependencies in any later plan, account for alignment and metadata reservations, and recheck current state before every approved operation. A raw super replacement is not justified.

Physical boot_a/b are each 67,108,864 bytes, recovery_a/b each 100,663,296, vbmeta_a/b each 65,536 and dtbo_a/b each 25,165,824. No unsuffixed recovery partition was found. Boot/recovery hashes were unavailable; the blocks and inactive system/vendor mapper nodes are not readable as shell. No root, mount or permission change was attempted. Dedicated recovery partitions do not prove independent bootability or which bootloader/firmware dependencies are shared.

### Recovery and candidate decision

The migration introduction in [hardware findings](hardware-findings.md#stock-android-12-beta-migration-log) still says the Android 12 RGB kernel is untested, while the later RGB trial section records a successful hardware trial. This conflicts with the requirement to distinguish current evidence from history; use the later trial as historical RGB evidence, not that stale introduction. No historical log was rewritten in this audit.

The owner's understanding is **partly verified**: B currently runs the expected Android 12 beta with RGB Lab installed. The reviewed RGB boot installation is historical evidence, not a newly matched digest. A's Android 10 1.0.6 identity and actual post-migration boot behavior remain historical only; the later fastbootd check confirms its flags, not an actual boot; its present logical layout is consistent with that history but cannot establish its files or ability to handle migrated userdata. Current userdata is file-encrypted and shared. Accepting data loss does not make B recoverable after a wipe or incompatible migration.

FiiO's [R9 recovery instructions](https://www.fiio.com/newsinfo/891476.html), rechecked for this audit, describe USB-connected power-off entry using the lower rear recessed button and power. They do not demonstrate that this unit reaches fastbootd, that slot B remains selectable after A fails, or that a factory reset restores images. The repository records userspace Fastboot slot selection in healthy sessions, and ordinary bootloader Fastboot rejecting slot selection and RAM boot. No recovery entry or boot test was performed during the initial read-only collection; the later approved recovery check is recorded below.

During the initial audit, a bounded filename search in Downloads, Documents and the older repository (depth five) found no matching R9 ZIP, boot/recovery image, build.json or SHA256SUMS. The later artifact audit below supersedes that restore-file status and corrects the Downloads alias search limitation. This does not prove absence elsewhere on the Mac or a remote build host. The fresh checkout intentionally contains no private firmware or M4 binaries. Matching stock Android 12 restore artifacts and the exact working RGB boot image must be located and hash-verified; the Android 10 fallback artifacts also need verification if relied upon. M4 compatibility here is a comparison with checked-in measurements, not verification of locally supplied candidate bytes.

**NO-GO for the first physical installation.** A is a plausible inactive capacity target, not a verified safe target. Required gates are:

1. ADB recovery entry, fastbootd identity/flags and return have now passed as recorded below. Hardware-button recovery entry independent of Android remains untested and requires a separately coordinated check. Do not repeat the software entry solely to reconfirm unchanged flags. Identify and preserve the complete recovery dependency chain before a trial; healthy-device recovery does not prove recovery after a broken target.
2. Stock Android 12 restore material and the reviewed RGB boot artifact are now verified locally. Obtain like-for-like live image identities and device trust/rollback evidence through an approved available read-only interface; account for partition padding. Artifact identity is not proof of installed contents. Do not root merely to fill audit gaps.
3. Produce a reviewed A-only logical allocation and exact write set preserving B, its recovery and shared firmware. Account for differing metadata copies and resolve snapshot state; recheck the now-observed slot flags immediately before any approved operation. Do not infer A firmware from its sizes.
4. Assemble an actual hardware candidate with compatible kernel, ramdisk, DTBO, AVB descriptors/trust, encryption behavior, both ABIs and VNDK 31. M4 has no validated boot image, super image or installation package, uses AVB algorithm NONE and predates separately staged FiiO integrations. Preserve enforcing SELinux and exclude all guest substitutions. Static VINTF, policy and capacity results do not establish physical graphics, audio or encryption compatibility.
5. Disposition critical framework/service/media failures before promoting a candidate; keep M5 emulator work paused unless one narrowly justified result changes this decision. Present candidate hashes, recovery steps, abort conditions and each requested persistent operation for explicit approval. Physical audio trials require their own safe-output approval. Security rebasing and a reproducible safeguarded installation ZIP remain release work.

## 2026-12-27 · Approved recovery and return check

Starting checkout: `867d80e`. The owner approved recovery entry and return, with no flash, wipe, slot switching, root or other persistent modifications, then explicitly requested ADB-assisted entry. The starting properties again matched FiiO R9, Android 12 `eng.FiiO.20241105.121144`, B, completed boot and an idle updater.

Sequence actually performed:

1. `adb -d reboot recovery`. Recovery ADB enumerated as unauthorized; no recovery-shell command was issued. The owner confirmed the Android Recovery screen and its **Enter fastboot** option.
2. The owner selected **Enter fastboot** and confirmed the **fastbootd** screen. Exactly one Fastboot USB device was present. Only the specific read-only variables below were queried; no `getvar all`, slot-selection, flash, erase or unlock command was used.
3. With current slot still B and B reported not unbootable, `fastboot reboot` returned OKAY. ADB initially enumerated as unauthorized during startup. After allowing startup time, ADB was authorized and queries succeeded; the owner also confirmed authorizing ADB. No key deletion or device authorization-setting change was performed by the agent.
4. Android reported model FiiO R9, Android 12 `eng.FiiO.20241105.121144`, `_b`, `sys.boot_completed=1`, kernel `4.19.157-perf` and updater `UPDATE_STATUS_IDLE`. SELinux still reported Permissive.

| Fastboot variable | Observed result |
|---|---|
| is-userspace | yes |
| product | sdm660_64 |
| slot-count | 2 |
| current-slot | b |
| slot-successful:a | yes |
| slot-unbootable:a | no |
| slot-successful:b | yes |
| slot-unbootable:b | no |
| slot-retry-count:a | Unsupported: Unknown variable |
| slot-retry-count:b | Unsupported: Unknown variable |

**Passed:** software entry to recovery, manual transition to fastbootd, both sets of successful/unbootable flags, and completed return to the expected Android 12 B without selecting a slot. **Not established:** physical-button entry independent of Android/ADB, recovery after a broken experimental target, current A firmware contents or actual Android 10 boot, exact working boot/recovery image identities, rollback/trust state, or physical audio/RGB operation after return. Boot flags are metadata, not a boot test. No powered audio test was conducted.

Installation remains **NO-GO**. Preserve this working B and its recovery dependencies. The smallest remaining recovery question is physical entry without relying on Android; live image identification and the reviewed hardware candidate remain prerequisites. The later artifact audit resolves the missing Android 12 restore files. This completed approval does not authorize a further reboot or persistent device action.

## 2026-12-27 · Restore and candidate artifact verification

Starting Mac checkout: `caacd2f`, clean working tree. This continuation performed no device commands or state changes. Searches, downloads and all local inspection stayed on the Mac; the owner separately approved a request to the existing **Start Android 14 Port M1** cloud chat to locate, hash-check and privately export its retained artifacts, without rebuilding, emulation, tracked edits or Git pushes.

### Local restore set

`~/Downloads` is a macOS Alias pointing to `~/Library/Mobile Documents/com~apple~CloudDocs/Downloads`, not a directory or POSIX symlink. The earlier search did not traverse it. The actual target is now searched and contains no firmware. The mounted External and NO NAME volumes remain unreadable with macOS permission errors, including outside the shell sandbox; do not interpret those locations as empty. No macOS privacy permission was changed.

The following source artifacts were then retrieved into ignored `inbox/restore/` in the current Mac checkout. No installer was executed and no proprietary artifact was added to Git.

| Artifact | Source | Exact bytes | SHA-256 |
|---|---|---:|---|
| r9-a12-kit.zip | [Repository release v0.4-kit.4](https://github.com/sgorman71/r9/releases/tag/v0.4-kit.4) | 33,070,851 | `ae13da72b3fcbda6d67777bc6fd905af52179b3376675836331041bfc2fd5648` |
| R9-A12beta-20241105.zip | [Pinned FiiO OTA](https://fiio-test.fiio.net/R9-A12beta-20241105.zip) | 1,185,473,983 | `c99afd1758cb18f042b32329d5d80162d7d1646317f37b29d9a18594b234f10a` |
| a12-stock-boot.img | Verified release kit; independently reconstructed from OTA | 67,108,864 | `c8a914959bdaca2b58a8a18391e733c94f7deebde5f5fb770d23e8608a213411` |
| a12-rgb.img | Verified release kit; independently rebuilt from stock | 67,108,864 | `980b74e08bbb486b889b4d83f027fd591f9485b6cdec71130975ebb06ffa176d` |
| stock/recovery.img | Verified OTA | 67,108,864 | `c47bb9539875844afb600af7537a719344de9678bb42e8bd444a332472a2fb8f` |
| stock/dtbo.img | Verified OTA | 8,388,608 | `0ee31c686f8912733cd78bc4c8899eb03c6fde967318689a2f85506e731cb56e` |

The release ZIP matches both GitHub's asset digest and its checksum file. Both boot members match the checked-in pins. The fresh Android 12 RGB build reproduced the release image byte for byte, and all five `tests/test-rgb-android-12.py` groups passed. These are offline rebuild/simulation results, not a new hardware RGB trial.

All **25 OTA partitions** were reconstructed with the existing inventory reader, validating operation digests and final partition digests, then compared against every size and SHA-256 in `scripts/r9-inputs.json`. All passed. The temporary payload copy was removed after successful verification. The complete original OTA, extracted partitions, `stock-verification.json`, inspection reports and AVB logs remain private in `inbox/restore/` (about 4.3 GiB). OTA metadata identifies A/B, pre-device sdm660_64 and the expected Android 12 build and patch level. The recovery image is smaller than the live 96 MiB recovery partition, and DTBO is smaller than its live 24 MiB partition; whole-partition live hashes must account for unknown padding. The downloaded image hashes do not establish installed bytes.

### Boot, recovery and AVB findings

- The exact stock boot image has Android boot header v2, 4 KiB pages and **`androidboot.selinux=permissive` in its command line**. Kernel configuration includes SELinux and ext4 support, with SELinux as the default security module. The RGB rebuild retains the stock command line. Reusing either image unchanged fails the Android 14 enforcing-SELinux goal; a reviewed candidate boot configuration and actual enforcing startup are required. No boot image was modified for this audit beyond reproducing the existing RGB artifact to a fresh local output.
- Boot ramdisk fstab uses slot-selected logical ext4 system, system_ext and product with `avb=vbmeta_system`, vendor with AVB, and shared userdata with `fileencryption=ice`. Its Q/R/S GSI key filenames do not prove acceptance of M4. Encryption/key-service compatibility and safe reuse of shared data remain unresolved. A userdata wipe can affect B as well as A.
- The stock recovery ramdisk contains `system/bin/recovery`, `system/bin/fastbootd`, its recovery fstab and Fastboot HAL libraries. This confirms an offline recovery implementation is available, not that the device's recovery partition matches it or that every recovery dependency survives a broken target. Physical-button entry remains untested.
- The hash-pinned Android 14 `avbtool.py` (`1f1fddd2764eba76dc659415406062251edcf2eb6b4e83b0f01d0224cd631281`) verified stock boot, recovery and DTBO hashes and all four filesystem hashtrees. The top-level stock vbmeta is SHA256_RSA4096 with rollback index 0, flags 0; vbmeta_system is SHA256_RSA2048 with rollback index 1,644,019,200. The parent assigns vbmeta_system rollback location 2. Chained verification with the child's extracted public key supplied as expected data passed, including all seven partition descriptors. The initial top-level invocation without chain options stopped for missing expected-chain data; the explicit-chain invocation passed. No signature or hashtree failure was found.
- This validates internal consistency against the retrieved artifacts and embedded keys. It does **not** establish the device's trusted root key, current stored rollback values, OTA installer trust or acceptance of a custom candidate. Stock vbmeta/vbmeta_system describe stock contents and cannot be reused unchanged for rebuilt M4 partitions. M4's unsigned footers are not a replacement trusted chain. No verification setting was disabled.

### Retained Android 14 artifacts

The owner identified **Start Android 14 Port M1** and **Continue Android 14 port testing** as prior chats. Reading their history located the retained lab at `/workspace/r9` on the cloud host, not on the Mac. The approved existing-chat lookup ran against its `ddc704e` checkout and reported all 500 scoped hash/metadata checks passing; it performed no emulator run or image rebuild. These results are cloud-host verification, not a local Mac rehash.

| Retained location under /workspace/r9 | Verified scope and limit |
|---|---|
| inbox/m4/ | All four image sizes/hashes match the [M4 record](android-14-image.md), SHA256SUMS, build.json, first-pass records, ext4-prefix hashes and saved AVB-report hashes. Total 3,720,101,888 bytes. VNDK 31, unsigned, nonflashable, no fiio_services build flag. |
| inbox/run1/ | All 25 extracted stock partitions and the pinned GSI match their pins. |
| inbox/final-a/ | M3 resolved staging; all 390 listed file checksums verified. |
| inbox/m51b/stage/ and inbox/m52-music/ | Each overlay's ten ROM files match its stage.json. The latter is the later FiiO overlay. Neither is a serialized four-image candidate. |
| inbox/m52b/336.apk | Official FiiO Music 3.3.6 guest input verified; not evidence of ROM inclusion or physical playback. |

There is **no newer integrated four-image FiiO candidate** in that workspace. The 3.2.3 APK staged with m52-music has the known historical Android signature failure; do not silently promote it. The 3.3.6 guest APK is separate. Existing RGB Lab `app/src/Recovery.java` allows only the two FiiO build IDs, and `Lab.java` disables writes for unsupported builds, so an unmodified app is not an Android 14 RGB integration. Preserve the production compatibility check until a narrowly identified candidate and permissions are reviewed.

Private exports are in the original chat under `/workspace/shared/downloads/r9-m6-private/`: report.md, manifest.json, metadata.zip and evidence.zip. The metadata ZIP is 272,616 bytes with SHA-256 `0ccf4008c995ef1173dccf03a8d8edc3cd710dcb86e7dcafd09f2719051edef0`; the evidence ZIP is 202,639,656 bytes with SHA-256 `fd8ebcf0542c8491882a9bdc93ecf457ba220eabc36841b51d0a18658a2dd4e6`. Both were reopened and checked by the cloud lookup. The four original images are linked in place there to avoid duplicating them on the nearly full host (about 316 MiB left after export). Automatic cross-chat file transfer is unavailable; no M4 image has been copied to or rehashed on this Mac. Download/export from that original chat and rehash locally before any installation proposal. No private artifact was published to GitHub or a public file host. No separate Android 10 restore set was located on the accessible Mac or retained lab.

### Updated first-install blockers

**NO-GO remains.** The missing Android 12 restore set and missing location of M4 are resolved. First installation still requires:

1. Physical-button recovery entry independent of a functioning Android OS, plus a reviewed dependency-preservation and restore procedure. Healthy Android-to-fastbootd entry and B return already passed; avoid repeating that unchanged software test.
2. Live image identity where obtainable, device trust/rollback and snapshot disposition, and the exact A-only logical allocation/write set preserving B and shared firmware. A's flags pass, but current Android 10 contents and actual post-migration boot remain unverified. Preserving B requires an explicit shared-data/encryption plan, not merely preserving boot_b.
3. A reproducible hardware candidate incorporating reviewed FiiO changes, a compatible enforcing boot image, matching AVB metadata and a verified app/signature choice. Its RGB support, USB DAC and other omitted FiiO trigger paths need explicit dispositions. M4 plus an overlay directory is not that candidate.
4. Classification of critical framework, service, graphics, storage and key-service gaps, and final artifact review with all guest replacements excluded. Reuse existing tests and run only checks that change a port decision; M5 stays paused.
5. Local transfer/rehash of the exact candidate, review of candidate hashes and write/recovery/abort steps, then separate explicit installation approval. Current security coverage and the reproducible safeguarded ZIP remain additional release gates; neither is established by these old stock/reference inputs.

## M7 · First approved boot

Build from [pinned inputs](../scripts/r9-inputs.json) and the [offline recipe](android-14-image.md), keeping the 32 GiB lab limit. Private inputs must be supplied separately. Keep both ABIs, VNDK 31, FCM 4, the scoped audio integration and enforcing SELinux. Verify the actual candidate includes reviewed FiiO changes. Exclude guest HALs, fake GateKeeper, software KeyMint, display, power, test storage, audio sink and timing overrides. Revalidate all version-specific bindings after any platform change.

Present the exact candidate hashes, write set, fallback, abort conditions and recovery procedure for approval. Obtain separate explicit approval for each flash, slot change and other persistent modification. Recheck identity, OTA and slot state immediately beforehand. Preserve B on the audited layout. Never rewrite shared bootloader or security firmware as part of a trial. First establish startup, display, touch, home, storage, networking, reboot stability and recovery. Stop on repeated resets, loss of recovery access or unexpected slot changes. Defer powered audio tests until separately authorized with safe loads and conservative gain.

## M8 · Two deliverables

### Owner's working R9

- Demonstrate repeatable cold and warm boots, usable launcher and Settings, sleep and wake, networking, storage, thermal stability, reliable FiiO services and real playback from the owner’s Play-installed player. Compare DAC routing, safe mute and gain, knob volume, sample rates, USB DAC and digital outputs against Android 12. Record gaps and regressions.
- Port the [RGB Lab app](../app/README.md) and required kernel support to the exact candidate. Follow the [RGB baseline](../kernel/android-12/README.md) and independent review requirement. Never transplant offsets blindly. Verify stock presets, independent knob and strip, automatic artwork colors, last-writer behavior, restart and disable/restore. Verify APK signing continuity and permissions.
- At build and release time review the latest applicable [Android Security Bulletins](https://source.android.com/docs/security/bulletin), upstream Android 14 revisions, kernel fixes and available FiiO/Qualcomm updates. The pinned UQ1A.231205.015 GSI is an old comparison fixture. Maintain a dated ledger of applicable fixes, source revisions, tests, actual system/vendor/kernel/firmware coverage and unresolved vulnerabilities. Changing a patch date does not apply fixes. Recheck VINTF, policy, audio, RGB and boot after rebasing. If current coverage cannot be demonstrated, report the shortfall and keep the security goal open.

### Reusable R9 flashable ZIP

Target one artifact for every compatible FiiO R9. Establish the actual supported model revisions, stock starting builds, lock states and installation channel first. Verify installer trust separately from AVB. Determine whether a signed A/B OTA can be accepted by the intended updater or recovery. If unavailable, document the limitation and seek a decision on alternatives. A folder of images or a host flashing kit does not satisfy this deliverable.

1. Generate a versioned, reproducible package with the same tested Android 14, security fixes and RGB functionality. Resolve the inactive slot at runtime. Never hard-code A. Reject wrong products, unsupported builds, unsafe layouts, active updates and rollback conflicts before writes. Preserve recovery and the working slot. Exclude device identifiers, calibration, user data, private keys and unit-specific partitions.
2. Test preflight rejection offline. With separate hardware approvals validate actual ZIP installation, first boot, recovery, update and rollback across supported configurations including reversed slot layouts. Compare installed contents and acceptance results with the owner's build. One unit cannot establish universal compatibility.
3. Before distribution verify redistribution rights for firmware, proprietary apps and libraries, meet source and license obligations, and establish protected signing and future update key custody. If blocked, keep artifacts private and document the gap. Publish only after approval with hashes, signature verification, build manifest, supported-device matrix, installation and recovery instructions, data-loss warning, known limitations and patch coverage. Document how to rebuild and retest each security update.

## Integrated offline candidate implementation

The owner approved the offline implementation plan, local build environment, source/tests/docs, commit and push, and a dedicated private candidate app key. No R9 command or device change was performed during implementation. M5 Android guest work stayed paused. The local Debian VM has no USB passthrough.

The [candidate guide](android-14-fiio-candidate.md#integrated-offline-candidate) documents source, exact inputs and replay. Candidate `r9-a14-candidate.1` combines the reviewed RGB kernel with an enforcing boot argument, the scoped audio adapter, reviewed FiiO service changes, bounded USB stop handling and RGB Lab. Both VNDK 31 ABIs are retained. The APK uses an exact certificate/package SELinux mapping and Android 14 foreground-service declaration. Existing Android 10/12 support remains. A new signer cannot update the installed release in place; shared-data app precedence and preference migration remain a future installation decision.

All four partition builds matched their own first/second records. A compiled-label test caught genfs prefix matching of alternate LED controls; longer guard entries corrected it. Only vendor changed for that correction and was rebuilt twice. The final manifest records reuse of unchanged system/system_ext/product plus the source-manifest hash in component-source.json. That source manifest is provenance, not an alternate deployable candidate. The clean replay command rebuilds all four. The final serialized-image verifier passed all four tests in 471 seconds. It checked packaged files and labels, exact app/signer mapping, VNDK ownership, both ABI libraries, scoped audio binding, replay records, hashes and all four AVB footers/hashtrees. The actual image CIL compiled with neverallow checks and matched the intended policy: SHA-256 `f6a15263f566e2e632baaca867fb797910deb1b054a8dbe3b7c8ed418cb65616`; all 299 existing service decisions, 15 candidate access decisions and nine compiled label checks passed. No permissive domain was present. The receipt binds candidate manifest `18e3b03cf8e2d90effbb8cf9f80aac829f80c60e37a98fdf558caf23b8be5def` to the verifier and image hashes. It records hardware/runtime validation as false.

| Artifact | SHA-256 |
|---|---|
| `product.img` | `844067638a718bbd4968f9dbd0f42f19c88e6023e54a4174f7ca27f697f16a25` |
| `system.img` | `b93e57b411727909220954a31161498a251bf8a6ea9faff329eb5eb1a914336e` |
| `system_ext.img` | `07de5b06e9fcf0c4587dc335e884c3f02c0123f88262268aa3c44a0e3ed6d930` |
| `vendor.img` | `7e8d8f40cc3458d9ab0019ad3b6f12164845b695a320e9d0bae7d3c831ff865d` |
| `boot.img` | `0b43bf572058e66a8efec1b3aedfa52979864316c73965e16bbcfcdeb0087968` |
| Candidate APK | `75d65b5d410a994c0b245052a22c3099a7bc837df0d7a69e01abfe0923f360b6` |

Expanded logical images total 3,720,101,888 bytes; remaining space within the recorded 5,314,772,992-byte group is 1,594,671,104 bytes. This is an offline capacity check, not authorization to resize A or a guarantee that live extents can be changed safely. The private Mac copy is ignored inbox/integrated-final; keys stay outside the repository. Keep candidate.json, build.json, first-pass reports, verification.json and SHA256SUMS with the images. Every copied artifact passed the Mac checksum check. Three pinned boot tests, six app host groups and strict Java compilation, three manifest/ZIP tests, four transformation tests, the private-toolchain PATH check and real signer/bundle rejection checks passed. Two signed APK builds were identical. The local VM was shut down after export; its private disk and tool/package locks are retained. No Android emulator or hardware test was run.

**First physical installation remains NO-GO.** Complete physical-button recovery and recovery-dependency verification; the A-only partition/AVB/shared-data plan protecting B; device trust and stored rollback review; and independent boot/policy review. Then define a separately authorized controlled boot with explicit stop/return criteria. USB DAC/mode producers and omitted controls, graphics, encryption/key services, FiiO Music playback, audio hardware and stability remain unverified or incomplete. The old reference SPLs were preserved; latest security coverage and the safeguarded installation ZIP are still release requirements. Enforcing configuration and compiled policy do not establish runtime enforcement.
