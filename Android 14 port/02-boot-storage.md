# 02 · Boot, storage, diagnostics and return to Android 12

[Port index](README.md) · [Integration](00-integration.md) · [Signing and release](03-signing-release.md)

**Start offline.** The owner ended the Android 14 trial and returned to Android 12 beta on B. The last observed B build was `eng.FiiO.20241105.121144`. Treat A as experimental and unverified until inspected again. Never apply the earlier “next boot” instructions or infer permission from the historical trials. Read [the working agreements](../AGENTS.md) before proposing any test.

The platform specialist owns the boot baseline, encrypted storage regression and recovery evidence. Hand the integrator the exact artifact identities, observed and unknown slot state, failure signatures, test results and stop conditions. Only the integrator coordinates authorized device actions. Keep B firmware intact, Android 14 SELinux enforcing, Qualcomm ICE and authenticated USB. The Android 12 beta's permissive SELinux is a property of the fallback. Verity and SELinux are separate checks.

## Identify the failure before changing the build

| Observation | First check | Evidence boundary |
|---|---|---|
| FiiO splash, no Android animation, automatic slot fallback | Base DTB and selected DTBO, AVB, remaining retries, live firmware identities | Pairing failure reproduced offline. Initial A failure cause unconfirmed. |
| Recovery says Android cannot load | Photograph `reason is` below `stage is` near the first 10% of the log and the following `Command` line | A manually entered recovery log can say `[(null)]`. Bitmap warnings and the recovery version do not diagnose the installed system. |
| `init_user0_failed`, disappearing synced directories | Read the vold error, actual mount, affected inode/link counts and checker hash | The checker fix addressed repeat-start directory loss. It cannot recover damaged data. |
| Primary loads, Activity Manager ready, then reboot around 30 seconds | Compare boot IDs, kernel XMOS version work and serial-open failure path | A visible launcher or a successful slot flag alone proved insufficient. |
| Boot holds, playback counter moves, PO silent | Hand off to the audio specialists | Boot success does not establish valid routing, gain or audible output. Do not raise volume as a diagnostic. |

## Layout and ownership

This unit originally had Android 10 on A. The resize and later writes destroyed that fallback. B was preserved. **Do not replay the resize.** The saved post-resize map supersedes the hypothetical placement used by the [layout model](../scripts/r9-m6-layout.py) and [host rehearsal](../scripts/r9-m6-rehearse.py). Both scripts are useful historical controls. Neither verifies the later layout or performs a safe publication of super metadata.

The observed super partition spans 12,884,901,888 bytes. Each QTI dynamic group had a 5,314,772,992-byte ceiling. A's four expanded images total 3,720,101,888 bytes. The observed allocation below uses 512-byte sectors relative to super, in logical order, with exclusive ends. Preserve the groups, flags, extent order and all B mappings. A slot label alone never establishes ownership.

| Partition | A bytes | A extents | B bytes |
|---|---:|---|---:|
| system | 1,251,303,424 | [2048,2446000) | 1,845,387,264 |
| product | 338,198,528 | [3280208,3871936), [2446000,2514816) | 218,324,992 |
| vendor | 710,205,440 | [3871936,4852288), [2514816,2921584) | 530,812,928 |
| system_ext | 1,420,394,496 | [2921584,3280208), [4852288,7267872) | 245,915,648 |

The first three A entries are readonly in `qti_dynamic_partitions_a`. **system_ext_a was created in default with no attributes.** Resolve that discrepancy before designing an installer. Original metadata copies disagreed about B. After resizing, copies 0 and 1 agreed except for slot number and preserved the working B map from copy 1. Slot 2 was unavailable. Compare with [the captured section hashes](../docs/android-14-handoff.md#physical-stage-3-checkpoint--2026-12-27) using the same section boundaries. A stale map can damage B. No raw partition readback was available on this unit.

[Factory capacity](https://www.fiio.com/r9_parameters) is 64 GB internal. The saved userdata count of 93,145,055 sectors gives 47.69 GB or 44.42 GiB before filesystem overhead. This is distinct from free space, removable storage and super. Do not resize userdata to address a “64 GB” display.

## Boot pairing

Use the pinned November 2024 [Android 12 boot inputs](../kernel/android-12/README.md), [enforcing transform](../scripts/r9-boot.py) and [XMOS builder](../scripts/r9-m6-xmos.py). The loader, modem, DSP and Bluetooth firmware remain dependencies. Do not transplant Android 10 offsets or flash bootloaders to resolve an unproven mismatch.

The working B reported SDM660, DTB index 1, DTBO index 7. With DTC 1.8.1, overlay 7 from Android 10 failed on the Android 12 base with `FDT_ERR_NOTFOUND`. Fragment 69 referenced the missing `rmnet_ipa` symbol. The Android 12 overlay passed on that base. Both overlays passed on the Android 10 base at index 8. After replacing only A's DTBO with the pinned Android 12 image, startup advanced to Android animation and recovery. Neither the original A bytes nor its exact bootloader decision was captured.

A recovery still displayed Android 10 `QKQ1.200920.002/FiiO06250250`. The offline chain uses an Android 12 recovery reference. Resolve this mismatch before relying on recovery or claiming complete AVB coverage of the installed unit. The [signing chapter](03-signing-release.md) identifies both the reference and the signed trial images.

## Encrypted directory loss

Userdata and metadata are unslotted. Both OS versions depend on them. [Stock fstab evidence](../docs/android-14-data-review.md) includes ext4, inlinecrypt, check, formattable, `fileencryption=ice` and `checkpoint=fs`. The checkpoint setting on ext4 has no demonstrated rollback guarantee here. Secure key versions may also change. Preserve the stock rows and normal checking.

1. A failed boot supplied `--reason=init_user0_failed`. The bounded reader ran `vdc --wait cryptfs init_user0`. Vold recovered from a policy conflict on `/data/data` but failed on `/data/system_de/0`. The mounted volume was mmcblk0p71. A denial involving p46 concerned another device.
2. Synced markers disappeared despite stable parent inode and device key reference. A diagnostic reader skipped only seven child creation commands under `/data/local`. The parent had two links before recreation, and lost+found had 614. No readable repair transcript linked those trees to the missing markers. The reader intentionally stopped before normal startup.
3. On this SDHCI device the kernel adds flag 0x10 when inheriting a v1 ICE context and ignores that flag during the relevant comparison. Android 14 e2fsck 1.46.6 treated parent and child as different. With synthetic ICE trees, dirty or forced checks detached three children, changing parent links from five to two. A clean unforced check masked the fault. Stock 1.45.4 kept the tree.
4. The [checker builder](../scripts/r9-m6-fsck.py) pins the private M6 direct-audio source. Eight instructions at checker offset `0x441f4` normalize only the comparison header `01 7f 04 10` to `01 7f 04 00` after version and length checks. The eight descriptor bytes and on-disk contexts are untouched. The expected patched executable SHA-256 is `1d27bede5af4fbd1cc9f5e300349feafbc762a469ffd6668c9fefc7bb7e88936`. Integrate at the file level in a future builder and validate that exact executable. Never apply the historical raw filesystem offset to a repacked image.
5. Replay [the fixture and ARM64 guest](../docs/android-14-handoff.md#repeat-the-arm64-checks) with [the test helper](../tests/test-r9-m6-fsck.py) and [guest init](../tests/r9-m6-fsck-guest.sh) on disposable images. Require clean, dirty and forced cases for the three checkers. All four compatible policy pairs must survive and all seven mismatches must still be detected, including descriptor, flag, mode, AES and v2 controls. Never use repair fixtures on user storage.
6. After the fix, two physical starts retained `/data/local` inode 1391281 with five links and `tmp` inode 1391282. A 925,696-byte recorder file survived, was retrieved and matched its device hash. The prior system_de failure did not recur. This demonstrates specific directory persistence. Still test credential-encrypted app data after unlock, clean setup, cold and warm boots, and an authorized return plan. Do not infer that changing encryption or disabling fsck is needed.

## The separate XMOS reboot

Earlier logs ended near 29.64–29.66 seconds despite varying Activity Manager ready times. A retained log stopped even earlier. The kernel has PRINTK and no PSTORE. After a private `ro.logd.kernel=true` override on a non-debuggable build, authenticated capture showed `xmos_read_version_work`, ttyHS2 open denial (−13), power-on return and version retries. A previous start had already reached `sys.boot_completed=1` at 27.89 s before restarting. Preserve timestamps, boot IDs and process IDs across USB reconnects. An empty log tag on open failure makes tag-only filters incomplete. The [capture notes](../docs/android-14-handoff.md#offline-kernel-logging-and-xmos-checks) include the narrow monotonic logcat filter. Keep all logs and developer trust private.

The stock kernel stored an error pointer before testing the open result. A nonzero check could pass that value to close during shutdown without receiving serial data. A separate 3500 ms connection event was not proof of a read. The fix leaves the handle empty on failure and stores only on success. The three decompressed ARM64 sites are `0xd8ce64`, `0xd8cea8` and `0xd8ceb4`. Rebuild from pinned stock, review the RGB and enforcing baseline and run [the native fixture](../tests/test-r9-m6-xmos.py) and [boot tests](../tests/test-r9-boot.py) per [the exact replay](../docs/android-14-handoff.md#offline-xmos-failed-open-fix). Require nine changed kernel bytes across the three instructions versus the enforcing RGB baseline, unchanged following sections, valid boot header ID and embedded digest, and a matching signed parent. Inspect all 4,095 error returns, boundary, NULL, cached and valid handles and retry after failure. No policy relaxation or new serial access.

On the physical trial the denial remained. Ten retries ran, the empty-handle close branch logged at +4.061 s and work finished 5 ms later. A reached 950.33 seconds with stable system server, launcher, System UI and audioserver PIDs across 20 samples. This supports the diagnosis without proving a prior panic, working serial communication or audio. A distinct process named init aborted near 24.5 s while PID 1 survived. The missing qti-testscripts product script and possible SELinux execution-context failure are leads only. Capture a PID-to-service association before changing policy. Repeated phone ANRs were a separate telephony issue.

## Return and stop conditions

- **Protect the current installation.** After the port was abandoned, returning to B produced the Android cannot load warning. The owner reported no data to save, then reported the device back. Later checks confirmed Android 12 B and reprovisioning. Treat the return as data-destructive. The transcript does not establish a successful in-place downgrade or a verified mechanism for preserving user data. Complete off-device backups and test restoration before proposing new work.
- [The Mac audit](../scripts/r9-m6-audit.sh) is hard-coded for an authorized, booted, unlocked B on this beta with an idle updater. It reads only part of the required state. On any separately authorized check establish model, build, actual slot, success and eligibility, retries, OTA and snapshot state, lock and trust state, partition sizes and mappings. Recheck after every transport transition. A missing updater client, denied query or timeout is unknown. Never infer idle or retry count.
- Green START is bootloader Fastboot. Userspace fastbootd is different and can enumerate under a different USB identity. The former rejected a boot write after accepting the transfer. A's older fastbootd lacked snapshot and retry information. Once, USB reboot timed out but green START appeared anyway. Reidentify the transport before deciding what happened. Do not blindly retry.
- The owner previously caught full recovery by holding the lower rear button through a FiiO splash and used **Reboot to bootloader**. This is observed behavior on one unit. A two-option warning is a stop point. Do not select either option without a new decision. Automatic restarts consumed retries and once marked A unbootable. A fallback may touch shared data before the UI appears.
- Stop on any identity, capacity, descriptor, key, storage, boot-loop or recovery mismatch. Escalate to the integrator with evidence. No resizes, slot changes, reset, host trust injection, logging image, write, reboot or release is authorized by this chapter.
