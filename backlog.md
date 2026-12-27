# R9 development backlog

[README.md](README.md) records current evidence. Check an item only after its acceptance criteria have been met. Keep offline results separate from hardware results.

## Android 14 port

**[M6 hardware diagnostics](docs/android-14-handoff.md#physical-audio-binding-trial) · NO-GO for daily use.** Android 14 A reached authenticated early USB with SELinux Enforcing and VNDK 31. A repeat boot failed while preparing encrypted user storage. B remains the firmware fallback.

- [x] Identify the recovery request and capture the failing storage directory on A.
- [x] Carry the direct 6.0 audio dependency from the guest to A and verify primary initialization on hardware.
- [ ] Capture the restart after Activity Manager readiness, resolve it and verify a second boot with the same encrypted data. Verify physical audio, A2DP and RGB. Remove development host trust before release.

- [x] Review candidate.1 boot, categorized access, AVB, A-only placement and shared-data rollback offline.
- [x] Correct the LED policy for categorized apps, reconcile build identity and verify [candidate.2](docs/android-14-handoff.md#candidate2-offline-verification) offline.
- [x] Build both signed development metadata images twice, verify seven payloads, model the active B mappings and prepare the private RGB return kit and clean-data plan.
- [x] Confirm both vbmeta_system capacities and rehearse the [four A placements and B readback](docs/android-14-handoff.md#offline-installation-rehearsal) with the 25 stock inputs and provisional signed chain. Both A versions cannot be mapped together in the A group.
- [ ] Identify a supported readback route for all metadata copies and A payloads. Demonstrate interruption-safe publication while preserving slot 1's four B entries. Recorded fastbootd fetch is unavailable.
- [ ] Establish live A recovery and DTBO identity, trust and rollback behavior, slot firmware compatibility, metadata publication safety and physical recovery. Prove clean B reprovisioning and account for automatic fallback before a trial. Confirm live enforcing mode, app security context and physical lighting only under separate authorization.

[ROM roadmap and handover](docs/android-14-roadmap.md) · [Research report](Android%2014%20port/README.md). The checked items below cover offline evidence only. The supported RGB release remains Android 12.

**Next — resolve the [M6 physical audit NO-GO](docs/android-14-handoff.md#2026-12-27--physical-m6-audit).** The authorized read-only Mac audit is recorded. The approved ADB recovery/fastbootd check confirmed both slots successful and not unbootable and returned to Android 12 B. The pinned Android 12 restore set is verified locally and retained M4 artifacts are verified on the original cloud host. Independent physical recovery entry, live image identities and runtime hardware compatibility remain open. An integrated offline candidate now includes enforcing boot configuration, scoped RGB Lab and reviewed FiiO changes; see the candidate guide for verification and limits. M5 guest tasks are deferred. No Android 14 hardware trial is authorized.

Before each Android 14 test, [assess its value to the port](docs/android-14-m1-mac.md#decide-what-to-test). Record which decision depends on the outcome, the cheapest sufficient check and where to stop. Reuse evidence for unchanged components.

- [x] Verify the [stock and Google comparison inputs](Android%2014%20port/README.md#71-input-and-baseline-checks) and reproduce the generic audio transaction mismatch.
- [x] Check the [scoped translation](Android%2014%20port/README.md#152-test-a-scoped-transaction-shim) against all 41 standard device methods.
- [x] Exercise [cross-process Binder and service restart](Android%2014%20port/README.md#161-results-per-service) and [generated factory and stream proxies](Android%2014%20port/README.md#17-generated-audio-bindings-in-the-guest) in the guest.
- [x] Run [bidirectional VINTF and kernel checks](Android%2014%20port/README.md#18-framework-and-vendor-vintf-compatibility), including negative controls.
- [x] M1 — Reproduce the [input and component inventory](docs/android-14-inventory.md) from a clean checkout and separately supplied firmware.
- [x] Compile the [M2 offline candidate](docs/android-14-candidate.md) and stage the missing FiiO service targets.
- [ ] M2 — Validate service behavior, labels, linker namespaces, graphics, storage and migration before integration.
- [x] M3 — Reproduce the [offline GSI reference and staging tree](docs/android-14-gsi.md) on the 32 GiB host. Full AOSP compilation is deferred.
- [x] Resolve [partition ownership and six service command restrictions](docs/android-14-resolution.md) offline while retaining VNDK 31.
- [x] [Rebuild product and system_ext, review all 974 exclusions and exercise six scripts in an isolated ARM64 guest](docs/android-14-partitions.md). Framework integration remains open.
- [x] M4 — Build and verify the [first offline image](docs/android-14-image.md) twice, including all four partitions and the scoped audio binding.
- [x] Run [seven M5 guest profiles](docs/android-14-framework.md) and record framework startup, crashes and hardware gaps.
- [x] Confirm [system server entry, FiiO property dispatch and software primary output initialization](docs/android-14-startup.md) in the guest.
- [x] Resolve DisplayEventReceiver initialization with a [guest display and VSYNC source](docs/android-14-display.md) and verify phase 200 after package scanning.
- [x] Verify [tunnel mode callbacks, headless surface creation and Window Manager startup](docs/android-14-display.md#window-manager-and-phase-500) through entry into phase 500.
- [x] Verify [virtual backlight power and brightness](docs/android-14-display.md#virtual-backlight) and reach phases 520 and 550 in the single-slot guest.
- [x] Trace the [phase 550 controller process hold](docs/android-14-permissions.md) and verify application process attachment in the guest.
- [x] Verify [PermissionController binding, grant completion and phase 600](docs/android-14-permissions.md#phase-600) in the extended isolated probe.
- [x] Register [software KeyMint in the disposable guest](docs/android-14-permissions.md#software-keymint-guest) and verify the same server initializes user 0 and starts System UI.
- [x] Reach phase 1000 and observe Settings and System UI post [software Canvas frames](docs/android-14-display.md#software-canvas-guest) without EGL aborts in the guest.
- [ ] Confirm a resumed, focused QuickstepLauncher with identifiable home content.
- [ ] Investigate guest GateKeeper availability, Bluetooth HCI startup failures and phone process timeouts.
- [x] Compare the six M4 service bindings, 299 policy decisions and archived guest activity. Locate stock CD action references in FiiO Music.
- [x] Audit [FiiO Music, stock USB and property dependencies](docs/android-14-music.md) on both principal ABIs and classify the guest corrections.
- [x] Stage [selective ROM changes and FiiO Music](docs/android-14-fiio-candidate.md), verify ordered inventory and exercise the filtered USB optical producer in a recorder guest.
- [x] Implement the [integrated offline candidate](docs/android-14-fiio-candidate.md#integrated-offline-candidate): reviewed RGB boot with enforcing argument, candidate-signed RGB Lab, scoped policy and FiiO service changes. See the handoff for per-candidate verification and limitations. Keep hardware/runtime and release acceptance separate.
- [ ] Verify init dispatch under enforcing Android, media access and CD receipt during a justified integrated run. Music 3.3.6 installation and app identity are confirmed in the guest.
- [ ] [M5.1 · FiiO integration](docs/android-14-fiio-services.md) — Trace all six actions, dependencies and framework delivery. Resolve essential software blockers.
- [ ] [M5.2 · Audio](docs/android-14-audio.md) — AudioFlinger sample delivery reached the software sink. [Music 3.3.6 launched and reference gain changed](docs/android-14-music.md#m52-app-trial). Verify MediaPlayer delivery, app playback, volume and supported callbacks.
- [ ] Resolve guest media extractor failures during the memfd probe and investigate the PackageManager watchdog restart. Check effective READ_MEDIA_AUDIO access and MediaStore publication before the next app trial.
- [ ] M5.3 · Stability — Verify both Zygotes, system_server and essential apps. Classify persistent failures and hardware gaps.
- [ ] M5.4 · Readiness — Build the candidate and perform one targeted integrated cold boot against the [exit criteria](docs/android-14-roadmap.md#m5-priorities-and-exit-criteria).
- [ ] M6 — Complete both-slot identity and bootability evidence and verify independent recovery. Read-only Mac audit recorded on 2026-12-27: **NO-GO** for installation; A has plausible capacity but needs resizing and system_ext_a. Approved ADB recovery/fastbootd entry and return to B passed; both slots report successful and not unbootable. Physical-button entry independent of Android remains untested. Stock OTA/all 25 partitions and the reviewed RGB restore boot are verified locally; cloud M4/staging artifacts are located and verified. The integrated offline candidate replaces the reviewed permissive boot argument with enforcing; runtime enforcement and hardware boot remain unverified.
- [ ] M7 — Obtain explicit authorization before device work and record the hardware trial.
- [ ] M8 — Verify the owner’s Android 14 installation, full RGB Lab, audio, stability and current security coverage against documented evidence.
- [ ] M8 — Produce and validate a reproducible flashable R9 ZIP with safe slot selection, compatibility checks, signing, recovery and distribution review.

## Prototype milestones

- [x] Identify both lighting controls and verify presets 0 through 8 on the knob and strip.
- [x] Demonstrate custom pink through a modified palette on both zones.
- [x] Verify bidirectional slot selection with recovery Fastboot and establish a stock 1.0.6 fallback.
- [x] Build, simulate and independently review dynamic RGB for Android 10 firmware 1.0.6.
- [x] Boot the dynamic build and observe four custom color pairs and a factory preset pair.
- [x] Inspect the November 2024 Android 12 beta offline and identify its distinct driver layout.

## P0 — Reproduce and port the driver

- [x] Import the reviewed source, assembly, tests and build documentation from the private prototype. Exclude vendor binaries, device data and credentials. Confirm the clean checkout can rebuild from a separately supplied stock image and reproduce the reference hash with the documented toolchain.
- [x] Run the existing four test groups from a clean checkout. Add build guards for unknown images and ensure the Android 10 patch rejects the Android 12 input.
- [x] Port the tagged RGB behavior to the exact Android 12 beta offline. Independently locate both paths and compare command order, delays, presets, invalid inputs and image layout. Obtain a second review before proposing a hardware test.
- [x] Document the Android 12 migration, accepted timestamp, app database issues and untested rollback limits in the [installation guide](docs/installation-guide.md).
- [ ] Verify Auto after a normal reboot on Android 12.

## P1 — Prove app access and characterize the lights

- [x] Install RGB Lab 0.1 and verify knob control, disconnected strip and combined writes, and factory preset restoration without an elevated helper.
- [x] Test physical RGB Lab access with Android 12 on one R9.
- [ ] Verify error handling on unsupported firmware.
- [x] Add quick swatches, hex input, channel sliders, zone selection and factory preset controls to RGB Lab.
- [x] Add a continuous color picker alongside the quick swatches.
- [x] Add saved colors and pairs, persistent preferences, optional fades, cancellable visual test sequences and manual local artwork import.
- [x] Test color conversion, palette extraction, saved-entry encoding, transition endpoints, cancellation and replacement on the host.
- [ ] Measure grayscale and individual channel ramps, hue transitions, near-black output, white balance and the two observed color mismatches. Test identical colors on both zones before choosing any calibration correction.
- [ ] Test command latency, simultaneous zone changes, brightness, Rhythm, screen transitions, reboots and extended playback. Record any overwrites before considering service changes.

## P1 — Follow Android media sessions

- [x] Verify RGB Lab 0.4 restores Auto after a normal reboot on Android 10 and updates both zones without reopening the activity.
- [ ] Test recovery after an actual low-memory process eviction.

- [x] Verify media-session covers with Symfonium and Apple Music, including track changes and switching away from a paused player.
- [x] Test stale artwork rejection, priority, manual override and duplicate suppression on the host.
- [ ] Exercise notification-only artwork, missing or delayed covers, permission revocation and reconnection on hardware.
- [x] Support knob only, strip only and both, with separate color choices per zone. See [RGB Lab controls](app/README.md).
- [ ] Compare dominant, vibrant and secondary colors on representative covers.
- [ ] Test background playback and track changes with the screen off. Verify a manual FiiO change persists until the next intentional trigger. Avoid polling and automatic reassertion.

## P2 — Prepare for other R9 owners

- [x] Document Android 12 beta as the only release target, prerequisites, backup and recovery limits, and when to stop on unsupported devices.
- [ ] Verify a stock restoration procedure on approved hardware before recommending distribution. Record compatibility by exact build and test outcome.
- [ ] Review source licensing, third-party redistribution rights and privacy before any public release. Keep the repository private until explicitly approved.
