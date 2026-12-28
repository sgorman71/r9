# Recovery limits

**A is no longer the old Android 10 fallback on the experimental R9.** The [historical slot procedure](advanced-installation.md#return-to-slot-a) describes an earlier layout. During the port, A was resized and received experimental Android 14 images. The owner eventually returned to Android 12 B, saw a recovery warning and set up apps again. Do not assume a slot switch preserves user data. See [failure and return history](../Android%2014%20port/02-boot-storage.md#return-and-stop-conditions) and [the fourth trial artifact list](../Android%2014%20port/03-signing-release.md#fourth-trial-manifest).

The candidate.2 plan and dated audits below predate the later trial. The owner reached recovery with the rear button during boot loops. That does not prove recovery from every broken boot chain or establish that the offline recovery image matches the installed one. No past approval covers a new device action.

## Candidate.2 return plan

**NO-GO until safe return is established.** The owner accepts rear-button entry as an assumption. That does not establish that A's recovery will load under the replacement chain. The [signed development chain](android-14-avb-review.md#candidate2-signed-development-chain) uses provisional recovery and DTBO inputs. Leave both slots’ recovery and DTBO partitions unchanged. Preserving B requires its live logical map, its boot and AVB payloads, all firmware dependencies and a working clean provisioning path.

The private kit in `inbox/avb-reviewed/android12-return` contains the pinned Android 12 stock boot, the reviewed RGB boot and the release RGB Lab 0.4 APK. The APK passed apksigner verification with certificate SHA-256 `01761d3bb922f5e3170684a13f9eb8817736e160765c0d30f65a443a8c4ad5ea`. Its file SHA-256 is `5fcc5cffb01bc651255f4ff58fb3fdc866a964cb2f385c791819f1552fe13800`. Keep the full verified 25-partition restore set separately. Never install the candidate APK on B. Neither boot image is part of a normal return to intact B.

The [offline rehearsal](android-14-handoff.md#offline-installation-rehearsal) verifies only a disposable host file. Before any physical staging, require an independent read path for A's signed recovery and DTBO regions, all logical metadata copies, and payload readback. Preserve the original metadata evidence separately. If recovery cannot read these back, do not start. The recorded slot 0 map omits system_ext_b and cannot serve as a rollback copy for B.

| Interruption | Required response under a future authorized procedure |
|---|---|
| Before shared metadata changes | Stop with B active. Check B and snapshot state. No reset is justified by a staging failure alone. |
| During metadata publication or readback | Remain in recovery. Compare all copies against the pre-operation capture and the protected B map. Never choose a stale map or retry blindly. If B's map changed, require a reviewed repair before reboot. |
| Map published, A boot or either vbmeta incomplete | Keep B selected. Stay in recovery until all protected mappings and B eligibility are verified. Never activate a partial chain or infer completion from a successful transfer. |
| Reset started or automatic fallback possible | Treat shared state as changed. Keep Android from starting until the intended clean initialization and slot are verified. If fallback cannot be controlled, do not begin the trial. |
| After A activation, before any Android data access | Verify fastbootd identity, both slots and B eligibility. Return to B only under separate selection authority. Treat uncertain data access as the next case. |
| A started, failed or may have touched data | Reach recovery independently. Follow the [clean-data decision](android-14-data-review.md#clean-data-decision) before B starts. No automatic retry, reset prompt or ordinary bootloader Fastboot is an adequate recovery plan. |
| Missing recovery, rollback rejection or inaccessible B | Stop. The files alone cannot restore access. Do not overwrite B, change lock state or apply an OTA as an improvised repair. |

After an authorized return, require completed Android 12 `eng.FiiO.20241105.121144` on B, successful slot marking, idle updater, functioning storage, Settings, Equalizer and audio. If data was reset, reinstall the verified release APK under separate approval, regrant notification access if desired and physically confirm both independent lighting zones and a factory preset. Recheck after a controlled reboot before declaring B recoverable. None of these steps was carried out in the offline review.

## Read-only M6 audit, 2026-12-27

**[M6 offline review](android-14-handoff.md#m6-offline-review) · NO-GO.** Candidate.2 passes the compiled LED checks for both modeled app identities. Hardware access is unverified. The [signed development chain and A-only plan](android-14-handoff.md#signed-chain-and-a-only-plan) use provisional recovery and DTBO inputs. Device trust, safe metadata publication and clean Android 12 RGB recovery remain unproven.

**Pre-install audit result at that time — NO-GO.** The [physical audit](android-14-handoff.md#2026-12-27--physical-m6-audit) confirmed Android 12 on B and dedicated recovery_a/b partitions, but could not read their contents or boot flags. Independent hardware recovery entry and return were not exercised. A remains a historical Android 10 fallback, not a currently verified one. Matching restore artifacts were not located in the bounded Mac search. Live SELinux is Permissive; this is distinct from the reported enforcing verity mode and must not become the Android 14 policy target.

The next proposed hardware check requires separate approval for power/mode transitions: use FiiO's physical recovery entry, verify userspace Fastboot and read-only identity/slot state, then return without a flash, wipe or slot selection. Do not execute that check under read-only Android inspection authorization. Preserve both recovery partitions and determine their boot dependencies before proposing an A trial.

## Approved recovery check, 2026-12-27

The owner authorized ADB-assisted recovery entry and return. `adb -d reboot recovery` reached Android Recovery; the owner selected **Enter fastboot**. Fastbootd reported `is-userspace=yes`, product `sdm660_64`, two slots and current slot B. Both A and B reported successful=yes and unbootable=no; retry-count variables were unsupported. `fastboot reboot` returned to Android 12 `eng.FiiO.20241105.121144` on B with completed boot and idle updater. No slot-selection, flash, wipe or root command was issued.

This supersedes the initial audit's unknown slot flags and untested software recovery return. Physical-button entry remains untested because the performed entry used ADB. Flags do not identify A's firmware or prove an actual post-migration boot. [Detailed sequence and limits](android-14-handoff.md#2026-12-27--approved-recovery-and-return-check). Installation remains **NO-GO** pending independent recovery, verified restore artifacts and a reviewed hardware candidate.

## Restore artifacts verified, 2026-12-27

The [artifact audit](android-14-handoff.md#2026-12-27--restore-and-candidate-artifact-verification) recovered the exact pinned Android 12 OTA and release kit into the Mac checkout's ignored inbox/restore. All 25 extracted stock partitions matched their size/hash pins; the stock and RGB boot images matched the reviewed references, and a fresh RGB rebuild passed all five test groups. Stock recovery includes recovery and fastbootd. Stock AVB signatures, chained key/location and all seven partition descriptors verified offline. Device trust and stored rollback values remain unknown. These results supersede the initial missing-restore-file finding; they do not prove installed contents or a tested restoration.

Stock boot explicitly requests permissive SELinux. Do not reuse it unchanged as an enforcing Android 14 boot image. Recovery and DTBO artifact sizes are smaller than the live physical partitions; account for padding in any live comparison. No separate Android 10 restore set was located. Physical-button entry, complete recovery dependencies, shared-data/encryption behavior and the exact restore procedure remain open. No device changes occurred during this artifact audit.

## Offline candidate and signing boundary

The [integrated offline candidate](android-14-fiio-candidate.md#integrated-offline-candidate) contains a separately built RGB boot with an enforcing argument and a newly signed RGB Lab APK. It does not replace the pinned Android 12 restore files or the installed app. Keep both signing identities explicit: the candidate cannot update the release APK in place, and shared userdata may retain an incompatible installed APK. No uninstall, wipe or migration is authorized. The separate development AVB chain is verified offline. Device trust remains unknown. Physical recovery, A-only layout, rollback and shared-data review remain prerequisites.

## Observed on the test R9

- Bootloader Fastboot accepted a stock image transfer but rejected RAM boot and slot selection with an unknown-command error.
- Recovery Fastboot reported userspace mode and accepted slot selection in both directions. Selecting a slot cleared its previous successful-boot flag. Android marked it successful after startup.
- Both stock 1.0.6 slots booted before the dynamic trial. The Android 10 trial used stock A and experimental B. Never assume another device or a later session has that layout.
- A full local 1.0.6 update from A replaced B and selected it on restart. An application database shared between slots previously caused Equalizer and Settings crashes under 1.0.4. Moving back to 1.0.6 resolved the observed crashes without clearing app data.

## Before any separate hardware trial

1. Confirm authorization and record the model, build ID, active slot, boot flags and update status. Pause playback and ensure stable power.
2. Verify a stock fallback and matching original image. Back up user data separately. A slot switch cannot reverse application data migrations.
3. Establish a way into recovery independent of Android. Review [FiiO's hardware instructions](https://www.fiio.com/newsinfo/891476.html). The factory reset option erases data. It is not a stock kernel restore.
4. Stop on an identity mismatch, unexpected slot state, failed write or missing recovery route. Do not overwrite the fallback.

After an approved test, verify the actual booted slot and build, Android startup, successful-boot checkpoint, Equalizer, Settings and both lights. Record failures before proposing a recovery action. A successful transfer alone does not prove a successful boot.
