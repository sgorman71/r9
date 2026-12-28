# 00 · Coordinating an R9 port

[Port index](README.md) · [Repository agreements](../AGENTS.md) · [Open work](../backlog.md#android-14-port)

## First session

1. Confirm the owner has reopened development. This handoff authorizes no hardware action. Read the agreements and inspect the current branch, status and relevant nested instructions. Preserve local work. The last audit found significant uncommitted audio and UI work. Do not clean or overwrite it to reproduce a clean checkout.
2. Identify the exact artifacts available. Use [01](01-build.md) to compare the tracked implementation with local experiments and [03](03-signing-release.md) to match the private fourth Google build. Mark missing artifacts explicitly. Candidate.2, M4 and the fourth trial are different builds. If the private inputs are absent, work on reproducibility first.
3. Read the [cross-system audit](../docs/android-14-handoff.md#android-14-port-audit--fourth-google-trial) and the following decision table. Ask each specialist for the section they used, the source path and a failing control. Require them to identify which lesson invalidates the obvious shortcut.
4. Before edits, agree on the exact change, affected partitions, tests and risks. Obtain approval per repository rules. Keep code review separate from authorization to test hardware. Use parallel work only within approved scope. One coordinator owns the combined image, trust review and handoff. No specialist independently publishes a partition or touches the R9.

## Decisions that must survive a handoff

| Observation | Consequence for the next change |
|---|---|
| The original [platform](research/01-platform.md) survey described Android 10 A and Android 12 B. A was later resized and overwritten. | Never use the old “return to A” instructions on the experimental unit. Verify actual devices afresh. Retain the Android 12 RGB fallback, both ABIs, VNDK 31, Qualcomm ICE and Android 14 enforcing policy. |
| [A recovery](02-boot-storage.md) displayed Android 10 headers even after A changed. Manual recovery logged a null reason. Automatic recovery logged `init_user0_failed`. | Identify the recovery entry and previous boot. Do not infer the OS from a header or treat recovery bitmap warnings as a diagnosis. |
| DTBO mismatch, data disappearing across checks, and a later restart after the launcher were separate episodes. | Regress all three against the matching artifacts. Repeated resets destroyed evidence. Reaching System UI once cannot close persistence or restart bugs. |
| [ABI and VINTF passed](research/18-vintf.md) while device calls collided. Guest dispatch worked with translation. A later loaded its primary. | Keep the scoped translation in the rebuilt adapter. Retain the original mismatch test. Never infer an audible signal from a service, launcher, counter, relay click or open PCM. |
| A used the fallback XML even with both policy files identical to stock. The stock path contains custom gain, volume, route and rate decisions. | Rebuild the selected policy and existing primary path together. Verify route and protection before level changes. No all-level device sweep. The 605-case test is host-only. |
| The earlier bridge used the wrong index units. A kernel clamp experiment and the second-open approach are superseded. | Use the [corrected stock path](04-audio-controls.md). Exclude the mute-only experiment, extra primary, stale r29 source and diagnostic-only bypasses. Preserve the separate XMOS correction. |
| Fourth Google trial used existing user data. Play sign-in and one install worked. A subsequent return to B required reconfiguration. | Verify clean setup independently. Retain exact package signers and grant decisions. No automatic account operations. Protect both apps and shared data before any future trial. |
| B later ran RGB Lab 0.5 after a signer change. App preferences were reset. | A still needs its own policy, signature, app access and hardware evidence. An idle percentage with the zone unchecked issues no brightness write. |

## Merge sequence

**First deliverable — one reproducible, reviewable offline audio build.** A large source sync or another flash is a poor first test. Run the pinned staging checks, reconcile the uncommitted draft, and settle the four interfaces below before starting a platform build.

| Producer → consumer | Interface the coordinator freezes | Reject if |
|---|---|---|
| Build → all | Source tag, original and modified file hashes, toolchain, partition inputs, build ID, client digest, unchanged files and local-only dependencies | Someone reports success using untracked helpers, a prebuilt library from another build or an unverified stage. |
| Audio controls → UI | One authoritative accepted hardware index 0–120, mode, gain, jack state, mute status and validity. Document namespace, writer, reader, defaults and generation on transitions. | UI derives a level from a key press, multiplies a DAC index by ten, shows stale state or can authorize a raise. |
| Playback → UI | Source format and active output format separately, owner of each value, timing of pause, reroute and teardown. Report unknown when actual output is unobservable. | The display substitutes track metadata for measured hardware or keeps the previous rate. |
| Services → images | Per-package and per-service partition, UID, signer, SELinux label, triggers, permissions, clients and rollback. Include product resources and overlay order. | A broad grant, disabled enforcement, cross-partition allowlist error or copied stock framework masks a missing contract. |

1. **Parallel offline review.** Boot and release owners validate the same base and exclusions. Controls and playback owners review the stock references and propose a single shared policy diff. The UI owner agrees the reporting interface with both. App and networking work can use captured evidence independently.
2. **Single integration.** Build owner stages one r17 tree. Coordinator resolves overlapping AudioService, HAL, SystemUI, vendor policy and system image edits once. Require tests for rejected calls, lost acknowledgement, idle/restart, wrong jack and route changes. Review executable source and resulting binaries, then assemble an offline candidate. No guest binaries, preloads, injected debug keys or temporary diagnostic privileges in a release.
3. **Offline acceptance.** Re-extract the actual image files. Check hashes, ABI and namespace, resource resolution, service and property labels, package policy, startup dependencies, ext4 and the full AVB chain. Compare the protected side byte for byte where supported. Have an independent reviewer reproduce the acceptance and negative tests. An unreadable requirement stays open.
4. **Hardware proposal only.** Identify remaining uncertainty and the smallest observation that resolves it. Give the owner exact image hashes, writes, identity checks, data impact, fallback, power and audio precautions, expected outcome and stop condition. No automatic retry, wipe or slot switch. Prior chats’ authorizations expired with their trials. If trust, readback, return or mute is unresolved, keep the relevant test blocked.
5. **Separate acceptance decisions.** First prove startup, enforcing state, durable data over repeated boots and recovery. Next validate routing and mute without exposing a listener to an unknown level. Only then propose controlled playback and feature checks. A working owner installation and a redistributable ZIP have separate [release requirements](03-signing-release.md).

## What each specialist returns

Copy this into the relevant chapter or linked test record. Keep secrets, account details, raw logs, images and signing material private.

| Field | Required evidence |
|---|---|
| Question and baseline | Section IDs, observed failure, Git revision, image hashes, environment, physical slot and data history if applicable |
| Change | Files, changed interfaces, dependencies, affected partitions, unchanged controls and rejected alternatives |
| Verification | Exact replay, positive and negative results, expected failure signature, missing inputs and unrun tests |
| Scope of claim | Static inspection, host test, guest, physical measurement or owner report. Give duration and restart count for stability. |
| Decision | Pass, fail or unknown **for each requirement**, remaining hazard, next owner and smallest useful next check |

Before merging, reconcile each row with [the specialist index](README.md), the milestone map and the backlog. Replace obsolete next steps. Keep earlier failures as named regression controls with dates or build identifiers. Require a new observation to change a hardware claim.
