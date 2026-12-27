# FiiO R9 Android 14 development plan

**[M6 offline review](android-14-handoff.md#m6-offline-review) · NO-GO.** Candidate.2 passes the compiled LED checks for both modeled app identities. Hardware access is unverified. The [signed development chain and A-only plan](android-14-handoff.md#signed-chain-and-a-only-plan) use provisional recovery and DTBO inputs. Device trust, safe metadata publication and clean Android 12 RGB recovery remain unproven. The [offline installation rehearsal](android-14-handoff.md#offline-installation-rehearsal) verified simulated A and B payloads. Safe publication of the shared partition map remains open.

**[M6 physical audit](android-14-handoff.md#2026-12-27--physical-m6-audit) returns NO-GO for installation.** Android 12 B and both slots' successful/not-unbootable flags are confirmed. The [approved ADB recovery/fastbootd check](android-14-handoff.md#2026-12-27--approved-recovery-and-return-check) returned successfully to B. The [artifact audit](android-14-handoff.md#2026-12-27--restore-and-candidate-artifact-verification) verified stock restore files locally and M4 on the retained cloud host. The [integrated offline candidate](android-14-fiio-candidate.md#integrated-offline-candidate) includes enforcing boot configuration, candidate-signed RGB Lab and reviewed FiiO changes. Runtime enforcement remains unverified. Physical-button entry independent of Android, live A identity, trust/rollback and physical candidate compatibility remain open. Capacity is plausible but A needs logical layout changes. M5.2 is paused with open issues. [AudioFlinger playback](android-14-audio.md) reached the guest software sink. [FiiO Music 3.3.6](android-14-music.md#m52-app-trial) installed and launched. Speaker gain changed at verified indices 5 and 10 for the reference stream. Guest media extractor crashes and framework restarts remain open. M5.1 service verification remains open. The [software Canvas guest](android-14-display.md#graphics-results) reached phase 1000 and unlocked user 0 with VNDK 31. Settings and System UI posted frames. The guest suspended before a focused home screen was verified. M4 remains an offline image. Device changes and boot trials remain on hold.

[Research and test results](../Android%2014%20port/README.md) · [Guest code](../scripts/audio-guest/) · [Project backlog](../backlog.md) · [Recovery limits](recovery.md)

## Handover

Use the current main branch for implementation. The original research checkpoint is [1114be5](https://github.com/sgorman71/r9/commit/1114be5). Preserve the working Android 12 beta `eng.FiiO.20241105.121144` and its separate [RGB build](../kernel/android-12/README.md). The port targets ARM64 AOSP with 32-bit vendor support, the existing R9 vendor stack and the 4.19.157 kernel family. Keep stock and RGB kernel results separate. The Google UQ1A.231205.015 GSI is the comparison fixture. The GSI route pins the Google binary. Choose a source revision independently if a source build becomes necessary.

| Question settled offline | Evidence | Remaining limit |
|---|---|---|
| Why does generic audio fail? | [Device dispatch](../Android%2014%20port/README.md#72-audio-hidl-60-transaction-comparison-failed) agrees on only 1 of 41 standard IDs. | A matching HIDL version alone cannot establish compatibility. |
| Can the IDs be translated? | [Scoped shim](../Android%2014%20port/README.md#152-test-a-scoped-transaction-shim) maps 41/41 and avoids eight FiiO extensions. | The private test binding is tied to one image. Keep the system Binder libraries intact. |
| Does the translation survive IPC? | [Guest tests](../Android%2014%20port/README.md#16-isolated-android-14-binder-guest) exercised real Binder, typed controls and service restart. [Generated clients](../Android%2014%20port/README.md#17-generated-audio-bindings-in-the-guest) discovered a mock factory, queried and closed both streams. | The [integrated guest](android-14-audio.md) delivered the sample at 24 bits. FiiO Music and the device HAL remain open. |
| Do the declared interfaces fit? | [VINTF](../Android%2014%20port/README.md#181-guest-matrix-tests) passed both ways with system_ext. [Kernel checks](../Android%2014%20port/README.md#182-kernel-requirements) matched all 227 applicable settings. | Keep FCM 4 and the VNDK 31 declaration. These checks do not compile SELinux policy or validate boot. |

The [guest replay](../Android%2014%20port/README.md#162-offline-replay), [binding controls](../Android%2014%20port/README.md#173-replay-and-limitations) and [VINTF profiles](../Android%2014%20port/README.md#184-replay-and-next-test) are regression tests. Rerun them when changing inputs or integration code. Defer more DSP and FPGA tracing until a specific playback failure needs it.

## M1 — Catalog the existing system

- [x] Record the [pinned inputs](../Android%2014%20port/README.md#71-input-and-baseline-checks), partition origins and hashes in a machine-readable manifest. Add an offline extractor and verifier under `scripts/`. Reject unknown inputs and keep archives, binaries, keys and local outputs out of Git.
- [x] Generate a sorted component inventory. Include partition, path, SHA-256, architecture, dependencies, provider, init service and trigger, VINTF instance, SELinux label, proposed action, test status and evidence. Mark unknown fields explicitly. Classify components as retain, rebuild, replace, omit or investigate.
- [x] Start with [FiiO system integrations](../Android%2014%20port/README.md#3-what-a-generic-system-image-would-change), especially `init.fiio.common.rc`, `fiio_init`, USB mode scripts, audio controls and privileged apps. Reuse the [dependency tables](../Android%2014%20port/README.md#data-appendix). Include graphics, storage, power, connectivity and firmware.
- [x] Recreate the inventory twice from verified inputs and compare outputs. Track every missing provider with its affected feature and next test. A clean checkout must be sufficient apart from documented tools and separately supplied inputs.

## M2 — Resolve platform blockers

The [rebased offline candidate](android-14-candidate.md) compiles and restores the nine missing FiiO service targets in private staging. The [original matrix](android-14-policy.md) remains a failure control. The [six helper replacements](android-14-resolution.md) passed host tests. Validate final file contexts and persistence before integrated guest testing.

- [x] Compile the combined Android 14 platform and R9 vendor SELinux policy. Record exact compiler inputs, mappings, service labels, conflicts and results. Preserve enforcement and neverallow checks in the candidate.
- [ ] Validate init triggers, executable paths, linker namespaces and ABI-specific dependencies. Test missing-service behavior for [QCC, Sigma Miracast and Quectel](../Android%2014%20port/README.md#183-other-services-and-feature-risks). Distinguish optional feature loss from a boot dependency.
- [ ] Check graphics startup, storage mounts, file-based encryption, key services and data migration. Record a disposition for every critical failure before promotion to an integrated build.

## M3 — Reproduce the GSI reference

The selected [32 GiB GSI workflow](android-14-gsi.md) uses the prebuilt Google platform. A full AOSP source build is deferred. Its former 400 GB disk estimate applies only to that separate route.

- [x] Pin the GSI, stock OTA, M1 and M2 inputs, host tools and offline build commands. Record measured capacity and reference partition sizes.
- [x] Generate the host product and board configuration, init, overlay and policy staging tree under `device/fiio/r9/` and the vendor file and link lists under `vendor/fiio/r9/`.
- [x] Reproduce the unchanged GSI and staging tree in separate clean workspaces. Document source gaps and conflicting embedded partition paths.
- [x] Resolve the [76 path collisions and six restricted service paths](android-14-resolution.md) in private staging. Retain both VNDK 31 architectures.
- [x] [Rebuild product and system_ext, review all 974 exclusions and exercise six scripts in an isolated ARM64 guest](android-14-partitions.md). Framework integration remains open.

## M5 priorities and exit criteria

These are deferred guest checks. They do not block the read-only M6 audit. Keep guest work isolated within 32 GiB. Preserve VNDK 31, both Android ABIs, enforcing SELinux and the stock fallback. Before a test, identify the port decision, the cheapest evidence that could change it and the stop condition. Follow the [test selection guide](android-14-m1-mac.md#decide-what-to-test).

| Stage | Work | Evidence needed to advance |
|---|---|---|
| [M5.1 · FiiO services](android-14-fiio-services.md) · Critical | Trace the six replacement services from init properties through executable dependencies and Binder consumers. Distinguish image behavior from guest overrides. | Account for each required action, demonstrate safe framework dispatch and resolve essential software dependencies. Record any hardware-only gaps. |
| [M5.2 · Audio](android-14-audio.md) · Critical | Follow playback from AudioFlinger through the scoped adapter. Check volume mapping, routing, queue transfers, callbacks, close, failure and reopen. | A known sample reaches the software sink intact through the intended path. Confirm callback and cleanup behavior, FiiO playback and volume response. Leave the physical DAC and output levels unverified. |
| M5.3 · Stability and apps · High | Check both Zygotes, system_server and essential app startup. Classify GateKeeper, Bluetooth, phone and launcher failures by impact and cause. | No unresolved critical software crash attributable to the port. Report missing evidence separately from confirmed emulator limits. |
| M5.4 · Readiness · Critical | Integrate validated changes into a reproducible offline candidate. Review image hashes, guest-only substitutions, open risks and regressions. | One targeted cold boot of the candidate with service, app and audio evidence. Record a decision on entering recovery review. Repeat only for a defined uncertainty. |

Keep home rendering open. Spend time on a compositor, virtual peripherals or suspend behavior only when it unlocks a specific app or service decision. A software guest cannot certify hardware functionality.

## M4–M8 — Delivery gates

| Milestone | Evidence needed to finish |
|---|---|
| [M4 · First offline ROM](android-14-image.md) · Verified | Build an ext4 system image with the scoped audio integration. Record hashes, build logs, AVB metadata and expanded sizes for every partition in the dynamic group. Verify against the [R9 limits](../Android%2014%20port/README.md#1-platform-checks). Repeat the build and explain any differences. |
| [M5 · Integrated guest](android-14-display.md) · Paused | Boot a full Android framework where emulation permits. Verify service discovery, graphics, app startup, audio callbacks, queues, cleanup and failure handling. List hardware-only gaps and persistent crashes. |
| [M6 · Recovery review](android-14-handoff.md) | Verify stock artifacts, image trust and rollback constraints. Document a recovery path independent of Android and ADB. Record a go/no-go decision against the [trial prerequisites](../Android%2014%20port/README.md#6-trial-prerequisites). Treat post-migration slot fallback as unverified. |
| M7 · Approved hardware trials | Requires separate explicit authorization. Establish boot, display, touch, storage, networking and a safe return path first. Obtain separate approval for controlled audio tests with output safety checks. |
| M8 · Owner installation and reusable ZIP | Compare gain, routing, native rates, USB DAC, digital outputs, controls, RGB, FiiO apps, thermals and stability against the Android 12 baseline. Verify [security coverage and ZIP installation](android-14-handoff.md) across supported layouts. Review licensing and privacy before any distribution. |

## Keep the handover current

For each verified step, commit the source or test, record the exact inputs, result, limitations and next action, and update the [backlog](../backlog.md). Link the evidence from the relevant milestone. Keep host, guest and physical results distinct. Push each checkpoint to GitHub so work can resume without the prior chat.
