# R9 Android 14 milestones and evidence map

**Paused after physical A trials.** Begin with the [current guide](../Android%2014%20port/README.md). The [coordinator](../Android%2014%20port/00-integration.md) owns the merge order. Use this page to find the test that supports a claim or reproduce a failure. Earlier milestone documents describe the inputs and constraints at that time. Their next steps and trial permissions are historical.

## M1 — Catalog the existing system

[Inventory](android-14-inventory.md) and [stock platform evidence](../Android%2014%20port/research/01-platform.md) identify the original binaries, partition origins, VNDK and service promises. A matching name is insufficient. Compare process bitness and link resolution, then the actual [transaction map](../Android%2014%20port/research/07-audio-interface.md) and [payload replay](../Android%2014%20port/research/15-binder.md). Recheck the [stock selector and DAC](../Android%2014%20port/research/08-controls.md) before changing any volume logic.

## M2 — Resolve platform blockers

The [original policy matrix](android-14-policy.md) records failed combinations. The [rebased candidate](android-14-candidate.md) compiled and restored nine service targets in staging. Compare [VINTF negative controls](../Android%2014%20port/research/18-vintf.md) with the [service owners](../Android%2014%20port/06-fiio-experience.md). Validate actual init recipients, private services, SELinux labels, optional provider timeouts and linker namespaces. Preserve enforcing mode. Do not paper over an absent service with a blanket permission grant.

## M3 — Reproduce the GSI reference

The [GSI workflow](android-14-gsi.md) fits the earlier 32 GiB lab budget. [Resolution](android-14-resolution.md) addressed 76 path collisions and six restricted service paths. [Partition reconstruction](android-14-partitions.md) reviewed 974 exclusions and both VNDK architectures. That budget did not include a platform checkout. The [r17 rebuild](../Android%2014%20port/01-build.md) is a separate task.

## M4 — Offline images

[Four reproducible filesystems](android-14-image.md) proved a build method. The [integrated candidate](android-14-fiio-candidate.md) added app identity, policy and boot changes. Keep these as reproducibility controls. The [hardware baseline](../Android%2014%20port/03-signing-release.md#fourth-trial-manifest) has different components and partition sizes.

## M5 priorities and exit criteria

Use the [Mac lab decision guide](android-14-m1-mac.md#decide-what-to-test) to select the smallest discriminating test. Do not repeat a long guest boot to answer a physical signal question.

| Guest evidence | Remaining boundary |
|---|---|
| [Framework profiles](android-14-framework.md), [startup and audio routing](android-14-startup.md) | The guest scoped lookup and primary initialization informed the later direct dependency. Recheck process ownership and recovery on rebuilt services. |
| [Display and VSYNC](android-14-display.md), [permission phases](android-14-permissions.md) | Virtual display, software KeyMint, phase 1000 and Canvas frames allowed app tests. Guest Quickstep focus and real suspend, graphics and keys are separate claims. Physical launcher was observed later. |
| [Service consumers](android-14-fiio-services.md), [Music and USB](android-14-music.md) | A splash or script path cannot prove USB mode switching, CD delivery or playback. Test the owner’s player independently of FiiO Music. |
| [Software audio sink](android-14-audio.md) and [stock rate research](../Android%2014%20port/research/10-playback.md) | A software sink establishes framework sample delivery only. [Hardware controls](../Android%2014%20port/04-audio-controls.md) and [physical playback](../Android%2014%20port/05-playback.md) remain open. |

## M6 and M7 — Hardware investigation

[Boot review](android-14-boot-review.md), [AVB review](android-14-avb-review.md), [data review](android-14-data-review.md) and [Mac audit](android-14-handoff.md#2026-12-27--physical-m6-audit) describe the earlier proposal. [Actual boot attempts](../Android%2014%20port/02-boot-storage.md) progressed through layout, DTBO, direct audio binding, ICE checker and XMOS work. [Google and telephony](../Android%2014%20port/07-google-connectivity.md) followed. Use the [ledger](android-14-handoff.md) for exact trial records. Startup success did not resolve silent audio. The owner returned to B. Safe automatic rollback has not been shown.

## M8 — Owner acceptance and distribution

Both remain blocked. Use [the owner checklist](android-14-handoff.md#owner-acceptance-checklist-for-the-flashable-zip) for feature requests and [chapter 03](../Android%2014%20port/03-signing-release.md#two-separate-deliverables) for the separate release criteria. Keep the [backlog](../backlog.md#android-14-port) synchronized when a gate changes.
