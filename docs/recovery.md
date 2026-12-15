# Recovery limits

[Return to slot A with step-by-step checks](advanced-installation.md#return-to-slot-a). The Android 12 upgrade targeted B and the subsequent RGB flash wrote only boot_b. A was previously stock Android 10. Shared data changed and we have not tested returning to A since that upgrade.

**A physical recovery from an unbootable experimental kernel has not been demonstrated.** This record covers successful boots and controlled slot changes only.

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
