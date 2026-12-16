# Hardware findings

All physical evidence comes from one FiiO R9. Observations were reported visually. No colorimeter was used.

## Findings that informed the driver

- A stock ADB sweep confirmed the same eight fixed presets on both zones. Values 8–15 on the knob produced a blue-green Rainbow effect. Only value 8 was checked for Rainbow on the strip.
- Changing the strip to blue left the knob red. The first successful palette experiment on 1.0.6 mapped Orange to pink on both lights through native Settings.
- The dynamic experiment preserved preset 7 as gold and changed both lights to different arbitrary colors during a single boot. See the [paired observations](developer-guide.md#what-worked-on-hardware).
- The knob used Constantly on and the strip used Rhythm. FiiO's saved choices remained independent of temporary driver writes. The stock interface does not reliably report the current light color.

## Next measurements

Send identical colors to both zones under matched brightness and working modes. Repeat lime and warm white before adjusting any calibration. Record requested values, observed colors, firmware, zone, mode and brightness. Test slow ramps before increasing update frequency.

## RGB Lab 0.1 on Android 10

The APK ran under its own app UID with no requested Android permissions. With USB connected, ADB operated the UI and the app sent the command that turned only the knob pink. After disconnecting the cable, the user verified that Strip turned turquoise while the knob stayed pink, Both turned both lights lavender, and the Orange / gold factory preset restored both lights. No root helper or host process was needed for these writes.

Only the modified Android 10 build was physically tested. Missing controls and partial failures are covered by host tests. Unsupported firmware behavior still needs device validation.

## RGB Lab 0.2 on Android 10

On the modified 1.0.6 build, the user confirmed the knob followed the wheel independently. Stopping a hue sweep held the last color. The Artwork button opened the Android document picker. No cover was selected for this test, so physical palette application remains unverified. The picker cannot follow the current track. Test Symfonium media artwork separately.

## RGB Lab 0.3 on Android 10

With user-granted notification access, Now Playing displayed a matching Symfonium cover. The user observed a color change on a subsequent track. Switching to Apple Music also updated the lighting. Android showed Apple Music playing while Symfonium was paused. RGB Lab identified both cover sources as media sessions and reported successful knob and strip writes. The notification bitmap fallback was not needed for either player.

These results cover two players on one R9. They do not establish screen-off reliability, other players' metadata quality, or Android 12 behavior. A dominant color close to black can make a selected zone appear off even when its write succeeds.

## RGB Lab 0.4 on Android 10

On firmware 1.0.6, slot B, the user verified pink and enabled Auto for both zones. Android reported the optional foreground service active when enabled. We turned it back off and kept standard battery optimization. A background kill request left the listener process alive, so this did not exercise low-memory recovery.

After a normal reboot Android bound the listener before RGB Lab was opened. With the activity still closed, the user started playback and confirmed both lights changed. Both control timestamps advanced and the crash log showed no RGB Lab crash. This verifies one reboot, not indefinite uptime or recovery from force-stop.

## Stock Android 12 beta migration log

This is one R9's migration from Android 10 firmware 1.0.6 (`eng.FiiO.20260625.025021`). The device was already unlocked. The Android 12 RGB kernel remains untested on hardware. Read the [recovery limits](recovery.md) before planning a migration.

1. **Back up first.** Export an encrypted Symfonium backup using Settings → Backup & restore → Manage. Keep a copy outside the R9 and its removable storage. Retain the password separately. We checked the copied file's SHA-256 and archive integrity. We did not test a restore or copy synced music. Save any irreplaceable FiiO playlists and EQ presets separately before upgrading.
2. **Identify the fallback.** We retained the matching stock firmware and boot image, paused playback and checked both slots in recovery Fastboot. Both had successful boot records. We selected A because it was our previously recorded stock slot, then confirmed the expected Android 10 build and successful boot. Slot letters vary. A successful flag alone cannot identify the firmware. Switching slots does not restore shared data.
3. **Install the original package.** We verified the beta metadata signature with the device updater and compared the full ZIP hash after copying it to internal Download. In FiiO Firmware Upgrade → Local upgrade → Internal Storage → Download, selecting `R9-A12beta-20241105.zip` started installation immediately. Keep power connected. The older build timestamp did not block this migration. The updater reported source A and target B and restarted automatically.
4. **Verify the stock boot.** Android marked B successful on `1.0.6beta20241105`, build `eng.FiiO.20241105.121144`, kernel `4.19.157-perf`. RGB Lab 0.4, Symfonium and Apple Music remained installed. Rollback to A after migration has not been tested.
5. **Check for database errors before clearing anything.** FiiO Music expected database version 26 and found 28. Equalizer expected 2 and found 5. Settings also crashed when querying Equalizer. If these errors occur, clearing storage deletes the affected apps' local data, including preferences, library databases and EQ presets. Clearing cache alone leaves the databases in place.
6. **Remedy used on this device.** With approval, we cleared storage only for FiiO Music and Equalizer, then rebooted. From an authorized ADB connection for Android user 0, the commands were:

   ```sh
   adb -d shell pm clear --user 0 com.fiio.music
   adb -d shell pm clear --user 0 com.fiio.fiioeq
   adb -d reboot
   ```

   Check each clear reports success before continuing. We did not clear Settings or factory reset. After reboot, Settings and Equalizer opened and FiiO Music reached its first-run scan prompt. No database crash recurred during these checks. We did not start a library scan or test audio playback.

### Qualcomm service crash on the stock beta

On both Android 12 boots, Qualcomm's TrustZone access service (`com.qualcomm.qti.qms.service.trustzoneaccess`) failed to load `libnative-api.so`. This preceded any custom Android 12 kernel. The APK contains no native libraries. The requested file was absent from both the service's arm64 directory and `/vendor/lib64`, the two paths reported by Android.

On the second boot, the LTE Broadcast client (`com.qti.ltebc`) requested a license check immediately before the crash and reported a socket timeout one second later. Its APK references this specific service. Android scheduled a restart, but the crash log showed only one occurrence in the first three minutes. We found no evidence of a continuous crash loop.

Leave the Qualcomm packages unchanged. Clearing FiiO app data did not resolve this separate error. No evidence links this event to the LED driver. Extended stability and the effect on other clients remain unverified.

### Stock Android 12 audio baseline

Before any RGB kernel installation, the user heard normal playback from Symfonium. Android reported an active playing session and a 44.1 kHz mixer on the logical wired-headphone route. This identifies the Android route only. It does not establish the physical connector or bit-perfect output.

Five minutes into this boot, the crash log still showed only the single Qualcomm service crash. There were no recorded crashes for Symfonium, FiiO Music, Equalizer or Settings. Android classified the Equalizer process exit as user-requested. Repeat the listening check on the same output after changing the kernel.

### Opening Settings when the launcher has no icon

On the November 2024 Android 12 beta with Niagara, the Settings icon was missing. Android returned no launcher activity for `com.android.settings`. The standard Settings action still opened the homepage and the user confirmed it was visible. With USB debugging enabled and an already authorized computer, run `adb -d shell am start -a android.settings.SETTINGS`. No launcher change or clearing of Settings data was needed.

For persistent launcher access, use the [app installer](developer-guide.md#build-and-install-the-apps) with `--shortcut-only` if RGB Lab is already installed. On this beta, Android registered the standalone gear and launching its explicit component opened the Settings homepage. The user confirmed that tapping **Settings** under S in Niagara worked. The shortcut is a separate app and must be reinstalled after a factory reset.

### Android 12 RGB trial on slot B

On the unlocked R9 with the November 2024 beta already running on B, we paused playback, checked the updater was idle and verified both slots were bootable and marked successful in recovery Fastboot. We rebuilt from the [matching stock image](../kernel/android-12/README.md). The result matched the reviewed RGB candidate byte for byte and all five host test groups passed.

Recovery Fastboot reported a successful 64 MiB write to `boot_b`. We left A untouched. Android completed startup on B with build `eng.FiiO.20241105.121144` and kernel `4.19.157-perf`. No fresh slot-success log line was observed after this reboot. The Qualcomm crash seen on stock recurred.

In RGB Lab 0.4, choose **Verify → Test pink**. Confirm only if the knob turns pink. On this R9 the user confirmed that only the knob turned pink and saved verification. Only the knob control timestamp advanced. This verifies the app can send custom RGB on the patched beta. Restoration of the stock boot image and rollback to Android 10 after migration remain untested.

For the playback check, select **Both** in **Now Playing**, enable **Auto**, start Symfonium on the same output used for the stock baseline and switch albums. The user confirmed normal audio and both lights following the artwork. Android showed Symfonium playing, both LED write timestamps advanced and the crash log showed no RGB Lab crash. Automatic recovery after another reboot remains untested on Android 12.


## Idle sweep CPU trial

These measurements describe the former idle sweep implementation. Idle is now solid-only; Lab calibration sweeps remain. The replacement has not yet been installed or measured on hardware.

On one FiiO R9 running Android 12 build `eng.FiiO.20241105.121144`, active slot B, RGB Lab was updated in place with the 50 ms sweep-pause build. The installed APK SHA-256 matched `65804586df6d6b609e3a33a89e1216c839f67fd59755d5da295fa4f8e37a019e`. The device did not expose an update_engine service or status property. No firmware or slot changes were made.

Both idle zones were enabled: knob Blue / Purple with a 10-second cycle and strip Full spectrum with a 5-second cycle. Auto and foreground monitoring were enabled; the activity was visible and media playback was paused. The strip was switched from solid to sweep for this trial. After the baseline, Auto was restored with both zones sweeping.

Each condition was sampled for about 31 seconds, reading `/proc/<pid>/stat`, `/proc/uptime` and `/proc/stat` every five seconds. `getconf CLK_TCK` reported 100 and eight CPU cores were online. Process start times were checked for restarts. RGB Lab CPU includes its user and kernel time; 100% means one fully occupied core. Device busy is the aggregate across all eight cores, treating idle and iowait as idle. ADB sampling adds some measurement overhead.

| Condition | RGB Lab CPU, one core | Whole-device busy |
|---|---:|---:|
| Previous 100 ms pause, both zones sweeping | 82.39% | 10.98% |
| New 50 ms pause, both zones sweeping | 89.87% | 12.06% |
| New build, Auto off | 0.13% | 0.97% |
| New 50 ms pause, both zones sweeping, repeat | 89.86% | 11.64% |

Almost all sweep CPU time was kernel time (82.33% and 89.87% of one core respectively). This implicates the hardware write path rather than Java color calculation; it does not identify the specific kernel function responsible. The new sweep used about 11.2% of the eight-core aggregate capacity and added about 7.5 percentage points of one core over the old sweep. These percentages are CPU time, not power measurements.

The 50 ms pause is added after hardware writes, so 20 updates per second is an upper bound, not measured physical LED throughput. Host tests check cadence with simulated writes, cancellation, replacement, independent zones and write failures. All host tests, strict Android compilation, APK signature, alignment and permission checks passed. Physical smoothness, screen-off behavior, long-term thermals and audio effects were not measured in this CPU trial.
