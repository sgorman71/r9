# FiiO R9 Android 14 · Start here on the Mac

**Next decision — Can this R9 recover to its working Android 12 RGB installation if a trial on A fails before Android starts?** Current answer is unknown. No device write is approved. M5 guest work is paused with open issues. M6 starts with a read-only audit. Do not restart the emulator to begin this phase.

## Fresh session prompt

> Work locally on my Mac in https://github.com/sgorman71/r9 using current main. Read AGENTS.md, README.md, backlog.md and docs/android-14-handoff.md first. Begin M6 with the attached FiiO R9 once I grant read-only USB access. Run the checked-in audit, compare both slots and partition capacity with the pinned inputs, assess recovery independent of Android and report a go/no-go for slot A. Separate live evidence, history and unknowns. Preserve the working Android 12 RGB fallback, VNDK 31 and enforcing SELinux. No reboot, mode or slot change, root, flash, wipe, install or other device changes. Stop on mismatch. Record sanitized findings and the smallest next decision in GitHub. Keep M5 emulation paused unless a result would change a port decision. The goals are a usable Android 14 R9 with full RGB Lab and the latest verifiable security fixes, and a reproducible flashable ZIP for R9 owners. The handoff defines the release criteria. Ask separately before any hardware action beyond the audit.

## Evidence to carry forward

- [Hardware history](hardware-findings.md) and [migration record](advanced-installation.md) support stock Android 10 1.0.6 on A and Android 12 beta `eng.FiiO.20241105.121144` with the RGB boot patch on B. Both slots previously had successful boot records. A has not been boot-tested since migration. Neither the letters nor the flags establish current contents.
- [Recovery evidence](recovery.md) shows userspace Fastboot (fastbootd) accepted slot selection both ways. Bootloader Fastboot rejected slot selection and RAM boot. A successful file transfer proves neither. Recovery after a failed experimental boot remains unproven. The owner accepts possible userdata loss. No wipe is authorized.
- [M4](android-14-image.md) is four offline images totaling 3,720,101,888 bytes against a historical group limit of 5,314,772,992. There is no validated boot image, device trust chain or install package for Android 14. AVB algorithm NONE provides no signing assurance. [Selective FiiO changes](android-14-fiio-candidate.md) are staged separately. Never flash M4 or a guest overlay.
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
| Identity and state | Model, kernel, build, system and vendor patch levels, verified boot, lock state, idle OTA, snapshot state | Pending |
| Both slots | Count, suffix mapping, current versus next active, bootable and successful flags for each. Explain missing retry data | Pending |
| Image identity | Compare like-for-like boot digests with [Android 10](../kernel/android-10/README.md) and [Android 12 stock and RGB](advanced-installation.md) references. Account for partition padding. A boot digest alone cannot identify every logical partition | Pending |
| Layout | Compare both metadata slots, physical super size, groups, free extents, alignment, snapshots, logical sizes and shared partitions with M4. Check growth of system_ext, product and vendor individually. Protect all B extents and shared firmware | Pending |
| Recovery | Identify dedicated or shared recovery dependencies, verified matching stock restore artifacts and access to fastbootd if Android and ADB fail | Pending |
| Decision | GO, NO-GO or insufficient evidence for each prerequisite. State whether A is a possible target and separately whether a trial is safe | **Hold** |

If Android cannot establish independent recovery, report the gap. Propose a separately approved, non-writing recovery-entry check using [FiiO's instructions](https://www.fiio.com/newsinfo/891476.html) and the [recorded Fastboot checks](advanced-installation.md). Do not execute the installation walkthrough. Check userspace mode, correct product, slot count, current slot, both sets of flags and an exit path without changing slots. Recovery from a healthy device is weaker evidence than recovery independent of a broken target. Never rely on automatic rollback, ordinary bootloader Fastboot, a factory reset or a working ADB session as the sole fallback.

Before recommending a trial, establish that recovery and the preserved slot remain reachable with the proposed writes, verify matching stock files and restoration steps, and review exact target partitions, AVB descriptors, signing trust, rollback indexes, compatible kernel, ramdisk, DTBO, encryption and shared data risks. Resolve every safety-critical unknown or return NO-GO. Record any further permission required. A favorable audit authorizes no action.

## M7 · First approved boot

Build from [pinned inputs](../scripts/r9-inputs.json) and the [offline recipe](android-14-image.md), keeping the 32 GiB lab limit. Private inputs must be supplied separately. Keep both ABIs, VNDK 31, FCM 4, the scoped audio integration and enforcing SELinux. Verify the actual candidate includes reviewed FiiO changes. Exclude guest HALs, fake GateKeeper, software KeyMint, display, power, test storage, audio sink and timing overrides. Revalidate all version-specific bindings after any platform change.

Present the exact candidate hashes, write set, fallback, abort conditions and recovery procedure for approval. Obtain separate explicit approval for each flash, slot change and other persistent modification. Recheck identity, OTA and slot state immediately beforehand. Preserve B on the audited layout. Never rewrite shared bootloader or security firmware as part of a trial. First establish startup, display, touch, home, storage, networking, reboot stability and recovery. Stop on repeated resets, loss of recovery access or unexpected slot changes. Defer powered audio tests until separately authorized with safe loads and conservative gain.

## M8 · Two deliverables

### Owner's working R9

- Demonstrate repeatable cold and warm boots, usable launcher and Settings, sleep and wake, networking, storage, thermal stability, reliable FiiO services and real FiiO Music playback. Compare DAC routing, safe mute and gain, knob volume, sample rates, USB DAC and digital outputs against Android 12. Record gaps and regressions.
- Port the [RGB Lab app](../app/README.md) and required kernel support to the exact candidate. Follow the [RGB baseline](../kernel/android-12/README.md) and independent review requirement. Never transplant offsets blindly. Verify stock presets, independent knob and strip, automatic artwork colors, last-writer behavior, restart and disable/restore. Verify APK signing continuity and permissions.
- At build and release time review the latest applicable [Android Security Bulletins](https://source.android.com/docs/security/bulletin), upstream Android 14 revisions, kernel fixes and available FiiO/Qualcomm updates. The pinned UQ1A.231205.015 GSI is an old comparison fixture. Maintain a dated ledger of applicable fixes, source revisions, tests, actual system/vendor/kernel/firmware coverage and unresolved vulnerabilities. Changing a patch date does not apply fixes. Recheck VINTF, policy, audio, RGB and boot after rebasing. If current coverage cannot be demonstrated, report the shortfall and keep the security goal open.

### Reusable R9 flashable ZIP

Target one artifact for every compatible FiiO R9. Establish the actual supported model revisions, stock starting builds, lock states and installation channel first. Verify installer trust separately from AVB. Determine whether a signed A/B OTA can be accepted by the intended updater or recovery. If unavailable, document the limitation and seek a decision on alternatives. A folder of images or a host flashing kit does not satisfy this deliverable.

1. Generate a versioned, reproducible package with the same tested Android 14, security fixes and RGB functionality. Resolve the inactive slot at runtime. Never hard-code A. Reject wrong products, unsupported builds, unsafe layouts, active updates and rollback conflicts before writes. Preserve recovery and the working slot. Exclude device identifiers, calibration, user data, private keys and unit-specific partitions.
2. Test preflight rejection offline. With separate hardware approvals validate actual ZIP installation, first boot, recovery, update and rollback across supported configurations including reversed slot layouts. Compare installed contents and acceptance results with the owner's build. One unit cannot establish universal compatibility.
3. Before distribution verify redistribution rights for firmware, proprietary apps and libraries, meet source and license obligations, and establish protected signing and future update key custody. If blocked, keep artifacts private and document the gap. Publish only after approval with hashes, signature verification, build manifest, supported-device matrix, installation and recovery instructions, data-loss warning, known limitations and patch coverage. Document how to rebuild and retest each security update.
