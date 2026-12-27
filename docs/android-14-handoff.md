# FiiO R9 Android 14 · Start here on the Mac

**Next decision — Can this R9 recover to its working Android 12 RGB installation if a trial on A fails before Android starts?** The 2026-12-27 read-only audit returns **NO-GO for installation**: independent recovery and image identity remain unverified. A separately approved ADB-to-recovery/fastbootd check confirmed both slots successful and not unbootable, followed by a completed Android 12 B boot. No device write is approved. M5 guest work is paused with open issues. M6 starts with a read-only audit. Do not restart the emulator to begin this phase.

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
| Identity and state | Model, kernel, build, system and vendor patch levels, verified boot, lock state, idle OTA, snapshot state | Android 12 B confirmed; unlocked/orange; updater idle; SELinux Permissive; snapshot state unknown |
| Both slots | Count, suffix mapping, current versus next active, bootable and successful flags for each. Explain missing retry data | fastbootd reports two slots, current B, both successful and not unbootable; retry counts unsupported; no slot selection performed |
| Image identity | Compare like-for-like boot digests with [Android 10](../kernel/android-10/README.md) and [Android 12 stock and RGB](advanced-installation.md) references. Account for partition padding. A boot digest alone cannot identify every logical partition | Boot/recovery and inactive logical blocks unreadable to shell; RGB Lab 0.4 installed; patched boot hash and A firmware unverified |
| Layout | Compare both metadata slots, physical super size, groups, free extents, alignment, snapshots, logical sizes and shared partitions with M4. Check growth of system_ext, product and vendor individually. Protect all B extents and shared firmware | Both metadata copies read; 12 GiB super; group limit matches M4; A needs resizing and system_ext_a; metadata copies differ for B |
| Recovery | Identify dedicated or shared recovery dependencies, verified matching stock restore artifacts and access to fastbootd if Android and ADB fail | Dedicated recovery_a/b present; ADB recovery entry, manual Enter fastboot and return to Android 12 B verified; physical entry, contents, dependencies and restore artifacts unverified |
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

A bounded filename search in Downloads, Documents and the older repository (depth five) found no matching R9 ZIP, boot/recovery image, build.json or SHA256SUMS. This does not prove absence elsewhere on the Mac or a remote build host. The fresh checkout intentionally contains no private firmware or M4 binaries. Matching stock Android 12 restore artifacts and the exact working RGB boot image must be located and hash-verified; the Android 10 fallback artifacts also need verification if relied upon. M4 compatibility here is a comparison with checked-in measurements, not verification of locally supplied candidate bytes.

**NO-GO for the first physical installation.** A is a plausible inactive capacity target, not a verified safe target. Required gates are:

1. ADB recovery entry, fastbootd identity/flags and return have now passed as recorded below. Hardware-button recovery entry independent of Android remains untested and requires a separately coordinated check. Do not repeat the software entry solely to reconfirm unchanged flags. Identify and preserve the complete recovery dependency chain before a trial; healthy-device recovery does not prove recovery after a broken target.
2. Locate and verify matching stock restore material and the working B RGB boot image. Obtain like-for-like image identities and AVB/rollback evidence through an approved available read-only interface; account for partition padding. Do not root merely to fill audit gaps.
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

Installation remains **NO-GO**. Preserve this working B and its recovery dependencies. The smallest remaining recovery question is physical entry without relying on Android; image identification, matching restore files and the reviewed hardware candidate remain parallel prerequisites. This completed approval does not authorize a further reboot or persistent device action.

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
