# Manual installation on Mac · Android 12 beta only

> **AT YOUR OWN RISK.** This procedure was tested on one unlocked R9. The author accepts no responsibility if you brick your device, lose data or otherwise damage it using this software or these instructions. An interrupted flash or incompatible image can leave the R9 unable to boot. A factory reset erases data and does not restore a stock kernel. Read [Return to slot A](#return-to-slot-a) before starting. **Rollback after this upgrade has not been tested.**

**This is an unofficial modification of FiiO’s November 5, 2024 Android 12 beta.** FiiO supplied the original beta. This project adds the RGB kernel and apps. The only release target is R9 build `eng.FiiO.20241105.121144`. Android 10 appears here only as the starting point and possible fallback.

We chose Android 12 for its newer Android platform and newer security patch level (February 2022 versus August 2020 on our Android 10 unit). The beta itself predates the June 2026 build of firmware 1.0.6. Neither patch level is current. [R9 owners reported successful beta installations](https://www.reddit.com/r/FiiO/comments/1hwkqd6/r9_android_update/), including Qobuz streaming. Those reports concern FiiO’s beta. Our own test confirmed Symfonium playback and artwork-driven lighting on one modified R9.

## Before you touch the device

Use a Mac, one USB-connected FiiO R9, reliable power and a USB data cable. Keep the amplifier muted or turned down for restarts. Do not begin with an update in progress. This guide assumes the bootloader is already unlocked. **Stop on a locked device.** We did not test an unlocking procedure.

1. Back up playlists, EQ presets, local files and app settings off the R9. In Symfonium use **Settings → Backup & restore**, include your providers, choose a strong password and use **Manage → Export**. Copy the export to your Mac. Keep the password separately. A backup inside the app alone can disappear with its data. [Symfonium instructions](https://support.symfonium.app/t/settings-backup-restore/1884).
2. Keep the original [FiiO 1.0.6 firmware](https://forum.fiio.com/phoneNote/showNoteContent.do?id=202401061433420269244) and a matching stock boot image separately. Keep the Android 12 stock boot image from the kit or [source build](#build-the-android-12-image-from-source). An image alone does not guarantee recovery. Do not install 1.0.6 over Android 12 as an improvised rollback.
3. Save this guide offline. Verify you can identify the recovery controls. If you cannot establish a recovery route, stop. Do not experiment with slot commands to identify unknown firmware.

### What happens to the two slots?

Think of A and B as two sets of system partitions sharing the same user data. A normal reboot generally stays on the selected slot. A full [A/B update](https://source.android.com/docs/core/ota/ab) writes the inactive slot and normally selects it for the next boot. This does not protect shared files, databases or all firmware components.

| Stage on our R9 | Slot A | Slot B |
| --- | --- | --- |
| Before migration | Known stock Android 10 1.0.6 | Running our Android 10 experiment |
| Before selecting the beta ZIP | Running stock 1.0.6 | Inactive, about to be replaced |
| After FiiO’s local upgrade | Preserved as a possible fallback | Running stock Android 12 beta |
| After the RGB flash | Left untouched by the boot image write | Running Android 12 with RGB |

**Slot letters do not identify firmware.** This walkthrough deliberately requires known stock A and a replaceable B. If your arrangement is reversed or unknown, stop. Do not swap letters throughout the guide. If you already have the exact stock beta running on B with documented stock A, skip the Android 10 migration and follow the stock beta checks in step 5.

## 1. Prepare the Mac

Download [Google Platform Tools for Mac](https://developer.android.com/tools/releases/platform-tools). Unzip it in Downloads so the folder is named `platform-tools`. Open **Applications → Utilities → Terminal**. Run computer commands in that window, one line at a time unless told to paste a block. Press Return after each command. If a result differs, stop before the next write. Repeat this block whenever you reopen Terminal.

```sh
export PATH="$HOME/Downloads/platform-tools:$PATH"
mkdir -p "$HOME/Downloads/r9-install"
cd "$HOME/Downloads/r9-install"
adb version
fastboot --version
```

Both tools should print versions. If either says command not found, check the folder name and location. Put the prebuilt `r9-a12-kit.zip` in Downloads and extract it once from Terminal. If you have source instead, see [the source build](#build-the-android-12-image-from-source).

```sh
unzip -n "$HOME/Downloads/r9-a12-kit.zip"
```

Download the [original FiiO beta ZIP](https://fiio-test.fiio.net/R9-A12beta-20241105.zip) into `r9-install` without unpacking it. Alternatively use the command below in that folder. If you already have the exact ZIP, keep it and skip the download.

```sh
curl --fail --location --proto '=https' -o R9-A12beta-20241105.zip https://fiio-test.fiio.net/R9-A12beta-20241105.zip
```

Paste the **whole block** to verify the firmware files. The stock ZIP updates Android. The two images are separate boot partitions. Do not select an image in FiiO’s updater.

```sh
shasum -a 256 -c <<'HASHES'
c99afd1758cb18f042b32329d5d80162d7d1646317f37b29d9a18594b234f10a  R9-A12beta-20241105.zip
c8a914959bdaca2b58a8a18391e733c94f7deebde5f5fb770d23e8608a213411  a12-stock-boot.img
980b74e08bbb486b889b4d83f027fd591f9485b6cdec71130975ebb06ffa176d  a12-rgb.img
HASHES
```

Require **three OK results**. If FiiO’s link disappears, use only a trusted saved copy with the same hash. Never substitute an R7 image, another beta or a renamed ZIP.

## 2. Connect the R9

On the R9 open **Settings → About device** and tap **Build number** repeatedly until developer mode is enabled. Use the build number, not Android version. Open **System → Developer options**, enable **USB debugging**, connect the rear USB-C data port and unlock the screen. Tap **Allow** for your own computer.

```sh
adb devices
adb -d shell getprop ro.product.model
adb -d shell getprop ro.boot.flash.locked
adb -d shell getprop ro.boot.slot_suffix
adb -d shell getprop ro.build.version.incremental
adb -d shell 'timeout 2 update_engine_client --follow 2>&1 | head -1'
adb -d shell df -h /data
```

Expect one serial followed by `device`, model `FiiO R9`, lock flag `0`, slot `_a` or `_b`, and `UPDATE_STATUS_IDLE`. The status query stops after two seconds. Our starting build was `eng.FiiO.20260625.025021`. Record these values. Check for ample free space for the 1.19 GB ZIP and update work. If unauthorized, unlock and approve the USB prompt. If absent, check the cable and port. Stop on another model, build, lock state or ongoing update.

## 3. Check both slots and start the upgrade from A

Pause playback. In Terminal enter [recovery Fastboot](https://source.android.com/docs/core/architecture/bootloader/fastbootd). Use `adb reboot fastboot` with the USB device selector as shown. The ordinary bootloader menu rejected slot changes on our R9.

```sh
adb -d reboot fastboot
```

Wait for the Fastboot screen. Run this **slot check** every time you enter Fastboot. Run the first command alone and require exactly one device before continuing.

```sh
fastboot devices
fastboot getvar is-userspace
fastboot getvar product
fastboot getvar current-slot
fastboot getvar slot-count
fastboot getvar slot-successful:a
fastboot getvar slot-unbootable:a
fastboot getvar slot-successful:b
fastboot getvar slot-unbootable:b
```

Expect `yes`, `sdm660_64`, the letter matching the earlier check, then `2`. For this planned installation both slots must show successful `yes` and unbootable `no`. These flags cannot tell you what is installed. A missing device, unknown slot history, or `is-userspace: no` means stop.

**If A is already active**, skip the selection command. **Only if B is active and you have independently established A is stock 1.0.6**, select A as we did.

```sh
fastboot --set-active=a
```

Require `OKAY`. Selection can clear A’s successful flag until Android boots. For both paths check A, then reboot only if the answers are `a` and `no`.

```sh
fastboot getvar current-slot
fastboot getvar slot-unbootable:a
fastboot reboot
```

Wait for the home screen and unlock. Use this **boot check** after each reboot.

```sh
adb -d shell getprop sys.boot_completed
adb -d shell getprop ro.boot.slot_suffix
adb -d shell getprop ro.build.version.release
adb -d shell getprop ro.build.version.incremental
adb -d shell uname -r
adb -d shell 'logcat -b all -d | grep -i "marked slot" | tail -1'
adb -d shell 'timeout 2 update_engine_client --follow 2>&1 | head -1'
```

Here require `1`, `_a`, `10`, `eng.FiiO.20260625.025021`, `4.14.163-perf` and an idle updater. Open Settings and check normal operation. A build ID alone cannot prove the kernel is stock. Look for “Marked slot as booted successfully.” If missing after a slot switch, verify the successful flag in recovery Fastboot before continuing. Do not select A again just to check it.

## 4. Install FiiO’s stock Android 12 beta from A

First verify the signed metadata. Paste this block in Terminal from `r9-install`. It reads the metadata from the verified ZIP, transfers just that range to a temporary file and asks the updater to check applicability.

```sh
unzip -p R9-A12beta-20241105.zip payload.bin | head -c 88405 > a12-metadata.bin
wc -c a12-metadata.bin
```

Expect `88405` bytes. Run these lines in the same Terminal window. Check that the first two lines give a unique path beginning with `/data/local/tmp/r9-check.` before proceeding.

```sh
checkfile=$(adb -d shell mktemp /data/local/tmp/r9-check.XXXXXX)
echo "$checkfile"
adb -d push a12-metadata.bin "$checkfile"
adb -d shell chmod 644 "$checkfile"
adb -d shell update_engine_client --verify --metadata="$checkfile"
adb -d shell rm "$checkfile"
```

Require `Payload is applicable.` The last line removes only that temporary file. Verification does not guarantee a successful update. If rejected, stop. Do not bypass the updater. Transfer the **original ZIP** to internal storage. If that name already exists, verify the existing file before deciding whether to replace it.

```sh
adb -d push R9-A12beta-20241105.zip /sdcard/Download/R9-A12beta-20241105.zip
adb -d shell sha256sum /sdcard/Download/R9-A12beta-20241105.zip
```

Match the first hash in step 1. Confirm once more that `adb -d shell getprop ro.boot.slot_suffix` returns `_a`. **The next action replaces the inactive system on B.** Keep power connected. On the R9 open **Technical Support → Firmware Upgrade → Local upgrade → Internal Storage → Download**. Select **R9-A12beta-20241105.zip**. On our device installation started immediately.

If you need to open FiiO’s updater from Terminal, use `adb -d shell am start -n com.android.fiioupdate/.activity.OtaUpdateActivity`. During installation these optional read-only checks show the planned slots and progress.

```sh
adb -d shell 'logcat -d -s update_engine | grep "source_slot:" | tail -1'
adb -d shell 'timeout 3 update_engine_client --follow 2>&1 | head -1'
```

We saw `source_slot: A, target_slot: B`, then downloading from local storage, finalizing and `UPDATED_NEED_REBOOT`. The R9 restarted automatically. USB drops during reboot. Do not interrupt power or force a slot change during an update. On an error, record it and stop further steps. If a reset is requested, stop and reassess your backups.

## 5. Prove stock Android 12 works

Run the **boot check** in step 3. Expect `1`, `_b`, `12`, `eng.FiiO.20241105.121144`, `4.19.157-perf` and an idle updater. Verify successful boot before the kernel write. If you arrived here with the beta already installed, repeat steps 1 and 2 for file and device checks. You must know A is preserved and B contains this exact beta.

Open Settings, Equalizer and FiiO Music. With Niagara, Settings may have no icon. These commands open the native apps in order. Run one, check the screen, then run the next.

```sh
adb -d shell am start -a android.settings.SETTINGS
adb -d shell am start -n com.fiio.fiioeq/.eq.activity.MainActivity
adb -d shell am start -n com.fiio.music/.activity.SplashActivity
adb -d shell 'logcat -b crash -d | grep -E "Process:|SQLiteException|UnsatisfiedLinkError" | tail -24'
```

### Only if you encounter the migration crashes

**Skip this section when the apps work.** FiiO’s older beta apps could not open two newer databases. Settings crashed while reading Equalizer. The following commands **erase app data**, including preferences, local library databases and EQ presets. Confirm you have backups and `adb -d shell am get-current-user` returns `0`. Use only the command matching the actual crash and require `Success`.

FiiO Music reported `Can't downgrade database from version 28 to 26`.

```sh
adb -d shell pm clear --user 0 com.fiio.music
```

Equalizer reported `Can't downgrade database from version 5 to 2`. Settings showed the same error in `setSystemEq`.

```sh
adb -d shell pm clear --user 0 com.fiio.fiioeq
```

If you cleared either app, pause playback, run `adb -d reboot`, repeat the boot check and reopen the apps. We cleared both, left Settings alone and did not factory reset. FiiO Music returned to its first-run screen. A separate Qualcomm service error mentioning `libnative-api.so` also occurred on stock Android 12. Leave that service unchanged. Repeated crashes or broken audio warrant stopping here.

**Baseline test:** Play a familiar track through your usual output. Confirm normal audio, then pause and turn down your amplifier. If RGB Lab previously verified a kernel on this build and slot, choose **RGB Lab → Settings → Forget verification & stop Auto** before changing the kernel.

## 6. Flash only the Android 12 RGB boot image

**Do not continue from Android 10, from slot A, or from a different beta.** Run the step 1 checksum block again. Verify the device is still on B and the update engine is idle. Run `adb -d reboot fastboot`. Wait for the menu and repeat the entire **slot check** in step 3. Require userspace `yes`, product `sdm660_64`, current slot `b`, two successful, bootable slots and one USB device.

```sh
fastboot getvar partition-size:boot_b
```

Require `0x4000000` (64 MiB). Only then run the following **single write**. It replaces B’s stock boot image. It does not select another slot.

```sh
fastboot flash boot_b a12-rgb.img
```

Require `OKAY` for **both** sending and writing. If either fails, leave the device in Fastboot, save the error and seek help. Never retry against A. Check the target again.

```sh
fastboot getvar current-slot
fastboot getvar slot-unbootable:b
```

Require `b` and `no`. Run `fastboot reboot`. Repeat the step 3 boot check and compare with step 5. The kernel version string stays the same. We saw Android complete startup on B without a fresh slot-success log line for this particular reboot. The pink test below distinguishes RGB behavior from the stock kernel.

## 7. Install and test the apps

To update RGB Lab on an R9 with RGB already installed, use the [direct APK update instructions](installation-guide.md#update-rgb-lab-only). This keeps app data and does not reflash the kernel. Kit 3 contains the same current APK. If using a kit for the commands below, download a fresh [kit 3](https://github.com/sgorman71/r9/releases/download/v0.4-kit.3/r9-a12-kit.zip); older extracted kits still contain their original APK.

**If you used the guided kit** and only the apps failed, confirm the R9 is running the expected Android 12 beta on B. Unlock it and approve USB debugging. On your computer, open Terminal (Git Bash on Windows), type `cd` followed by a space, drag the extracted **r9-a12-kit** folder into the window and press Enter. Run this line from that folder, which contains both **platform-tools** and **scripts**.

```sh
PATH="$PWD/platform-tools:$PATH" MSYS_NO_PATHCONV=1 bash scripts/install-apps.sh
```

**If you followed the manual Mac steps**, run this from `r9-install` once Android is running and USB debugging is authorized.

```sh
bash scripts/install-apps.sh
```

Expect `Success` for each installed APK or a message that Android already provides a Settings icon. The installer installs RGB Lab and conditionally adds a separate Settings gear. It does not flash firmware. Our RGB Lab 0.4 installation survived migration, so we used `bash scripts/install-apps.sh --shortcut-only`. Use that variant only if RGB Lab is already present. If signatures conflict, stop before uninstalling anything. Uninstalling erases app preferences.

1. Open **Settings** under S in Niagara. The shortcut opens Android’s own homepage. The command in step 5 remains available with authorized ADB.
2. Open **RGB Lab → Verify → Test pink**. Confirm **Yes, pink** only if the knob alone turns pink. If you see Rainbow, the wrong zone changes or nothing happens, leave Auto off and recheck the build, slot and image.
3. In **Now Playing**, choose **Enable notification access → Open settings**. Grant RGB Lab access only if comfortable with Android’s broad notification visibility. It uses this to follow music sessions. Manual control works without access.
4. Choose **Both** and tap **Auto off** to turn it on. Start Symfonium, check the cover and switch albums. Listen through the same output as in step 5. Both lights followed the artwork on our R9. Check **Knob** and **Strip** independently if desired.
5. Optional follow-up: pause, turn down the amp and reboot normally. Leave RGB Lab closed and start playback. Check whether the lights follow the next album. We verified automatic recovery on Android 10 only. A normal restart should keep B selected. Recheck if anything differs.

## Return to slot A

> **Last resort, not a guaranteed undo.** We successfully switched between slots while both ran Android 10. We have **not** tested booting A after migrating B to Android 12, or recovery from an unbootable RGB kernel. Android 10 may reject migrated data. A slot switch cannot restore user data or reverse changes to shared firmware. Never switch during an update or select an unknown, unbootable or overwritten slot.

**If Android still works**, back up any new files, stop Auto, pause audio, confirm the updater is idle and run `adb -d reboot fastboot`.

**If Android will not boot**, use [FiiO’s recovery entry instructions](https://www.fiio.com/newsinfo/891476.html). With the R9 off, connect USB. Hold the lower recessed button in the upper-left area of the rear panel while pressing power. If recovery offers **Enter fastboot**, select it. Do **not** choose Wipe data/factory reset. If you only have bootloader Fastboot, `fastboot reboot fastboot` requests userspace Fastboot on supported devices. This route from a failed boot is unverified on our R9. If unavailable, stop and contact FiiO. Do not rely on ADB when Android cannot start.

**From recovery Fastboot**, run these individually. If already on A, do not reselect it. Investigate the failure before writing anything.

```sh
fastboot devices
fastboot getvar is-userspace
fastboot getvar product
fastboot getvar slot-count
fastboot getvar current-slot
fastboot getvar slot-successful:a
fastboot getvar slot-unbootable:a
```

Require exactly one device, `yes`, `sdm660_64`, `2`, `b`, `yes`, `no` in order **and your record that A held working stock 1.0.6 before the upgrade**. If any check fails or a later update might have overwritten A, stop. The following changes the selected boot slot without flashing an image.

```sh
fastboot --set-active=a
```

Require `OKAY`. Check the selection before rebooting.

```sh
fastboot getvar current-slot
fastboot getvar slot-unbootable:a
```

Only if you see `a` and `no`, run `fastboot reboot`. Wait for Android to finish booting. Run the step 3 boot check. Look for `_a`, Android `10`, `eng.FiiO.20260625.025021` and a successful boot checkpoint. Leave RGB Lab Auto off on stock firmware. If A fails to start, returns to B or requests a wipe, stop. Do not erase data, overwrite either slot or relock the bootloader as a troubleshooting step.

## Build the Android 12 image from source

Skip this if the kit passed step 1. Use the project checkout on a Mac with Apple Command Line Tools and Python 3.11 or later including lzma. Our reference used Apple clang 21.0.0 and Python 3.14.3. Use the same ZIP from step 1. In a second Terminal window change to the project root (type `cd `, drag the project folder into Terminal and press Return). Use a fresh checkout with no existing output files.

```sh
mkdir -p inbox
cp "$HOME/Downloads/r9-install/R9-A12beta-20241105.zip" inbox/
```

Paste this entire block. It verifies the exact ZIP before reconstructing its boot image from the raw, XZ and bzip2 blocks in the beta payload. The offsets only apply to this one file. It refuses to replace existing extracted files.

```sh
python3 - <<'PY'
import bz2, hashlib, lzma, pathlib, zipfile
root = pathlib.Path("inbox")
src = root / "R9-A12beta-20241105.zip"
with src.open("rb") as f:
    if hashlib.file_digest(f, "sha256").hexdigest() != "c99afd1758cb18f042b32329d5d80162d7d1646317f37b29d9a18594b234f10a":
        raise SystemExit("STOP: wrong ZIP")
with zipfile.ZipFile(src) as z, z.open("payload.bin") as f:
    meta = f.read(88405)
    chunks = [lzma.decompress(f.read(2093728)), f.read(3 * 2097152)]
    for size in (2096476, 2077996, 2071764, 1656564, 59080):
        chunks.append(lzma.decompress(f.read(size)))
    for size in [48] * 22 + [80]:
        chunks.append(bz2.decompress(f.read(size)))
image = b"".join(chunks)
if hashlib.sha256(image).hexdigest() != "c8a914959bdaca2b58a8a18391e733c94f7deebde5f5fb770d23e8608a213411":
    raise SystemExit("STOP: unexpected stock boot image")
for name, data in (("a12-stock-boot.img", image), ("a12-metadata.bin", meta)):
    with (root / name).open("xb") as f:
        f.write(data)
print("Verified stock boot image and extracted metadata")
PY
```

Require the verified image message. Build and test from the same project root.

```sh
python3 -B kernel/android-12/build.py inbox/a12-stock-boot.img inbox/a12-rgb-test.img
python3 -B tests/test-rgb-android-12.py inbox/a12-stock-boot.img inbox/a12-rgb-test.img
```

Require five passing test groups and the exact RGB hash in step 1. Use the signed app bundle or follow the repository’s app build instructions. With the signed bundle in Downloads, stage these files and resume at the checksum block in step 1 in the original Terminal.

```sh
cp -n inbox/a12-stock-boot.img "$HOME/Downloads/r9-install/"
cp -n inbox/a12-rgb-test.img "$HOME/Downloads/r9-install/a12-rgb.img"
unzip -n "$HOME/Downloads/r9-apps.zip" -d "$HOME/Downloads/r9-install"
```
