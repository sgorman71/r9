# Install RGB Lab on the FiiO R9

> **AT YOUR OWN RISK.** This unofficial modification uses FiiO’s November 2024 Android 12 **beta**. You could lose data or brick your R9. The author accepts no responsibility for damage or data loss. The manual procedure worked on one R9. The scripts have only been tested with simulated devices. **Rollback remains untested.** Read and save the [section 7, Undo and go back](#7-undo-and-go-back) before starting.

**[Download r9-a12-kit.zip (32 MB)](https://github.com/sgorman71/r9/releases/download/v0.4-kit.1/r9-a12-kit.zip)** · [Prerelease notes and checksum](https://github.com/sgorman71/r9/releases/tag/v0.4-kit.1)

If you already extracted this kit, use the files you have. The **Source code** downloads on GitHub lack the apps and boot images.

## 1. Determine your Path

**On your R9**, open **Settings → About device** and look for **Android version**. 

If Settings is missing from your home screen, swipe down twice from the top and look for the gear. With USB debugging already authorized, you can also [open Settings from your computer](advanced-installation.md#5-prove-stock-android-12-works).

The R9 stores two system installations in areas called slots A and B. Both share your personal data. This procedure keeps A as a possible fallback and replaces software on B. (You won’t see the slot letter in "About device".) If you know the firmware history, follow the row for your Android version. The script checks the active slot, build and bootloader before asking for `CHECK`. It cannot identify the software on the other slot.

| Starting point | Follow these steps |
|---|---|
| Original Android 10 firmware 1.0.6 on A, and you can erase B | Follow steps 2 through 6. |
| FiiO’s original November 5 Android 12 beta on B, with Android 10 1.0.6 preserved on A | Follow steps 2 and 3, skip step 4, then continue at step 5. |
| RGB kernel already installed | [Update just the apps](advanced-installation.md#7-install-and-test-the-apps). |
| Locked bootloader, different firmware or unsure what’s on either slot | **Stop.** Read [how the slots work](advanced-installation.md#what-happens-to-the-two-slots). Don’t guess or switch slots. |

**What to expect on your computer**

- **Android 10** — `CHECK` → `COPY` → upgrade on the R9 → reopen the script → `CHECK` → `FLASH` → `APPS`.
- **Android 12** — `CHECK` → `FLASH` → `APPS`.

**Before continuing**, back up files, playlists, EQ presets and app settings off the R9. Keep the matching original firmware and boot images. Connect reliable power, pause playback and turn down your amplifier.

## 2. Prepare your computer and R9

**On your computer**

1. [Download **r9-a12-kit.zip** (32 MB)](https://github.com/sgorman71/r9/releases/download/v0.4-kit.1/r9-a12-kit.zip) if you haven’t already. Open your **Downloads** folder and extract the ZIP into a new folder called **r9-a12-kit**.
2. Open that folder. Check that it contains **scripts**, **a12-rgb.img** and **a12-stock-boot.img**. If any are missing, stop.
3. Download [Google Platform Tools](https://developer.android.com/tools/releases/platform-tools) for your computer. Extract that ZIP too. Move the **platform-tools** folder into **r9-a12-kit**, alongside **scripts**.
4. **Android 10 only** — Download [FiiO’s beta ZIP](https://fiio-test.fiio.net/R9-A12beta-20241105.zip) into **r9-a12-kit**. Leave this ZIP unopened. Keep its original name. Check the R9 has space for the 1.19 GB file and the update.

Look for these items alongside the other kit files. Windows may show `adb.exe` and `fastboot.exe`.

```text
r9-a12-kit/
├── scripts/
│   ├── install.bat
│   ├── install.command
│   └── install.sh
├── platform-tools/
│   ├── adb
│   └── fastboot
└── R9-A12beta-20241105.zip    (Android 10 only)
```

**On your R9**

1. In **Settings → About device**, tap **Build number** repeatedly until developer mode is enabled.
2. Open **Settings → System → Developer options** and turn on **USB debugging**.
3. **Already on Android 12?** Open Settings, Equalizer and FiiO Music. Play a familiar track through your usual output. If an app crashes or audio sounds wrong, [stop and troubleshoot](advanced-installation.md#only-if-you-encounter-the-migration-crashes). Otherwise pause playback and turn down the amplifier again.
4. Connect the **rear USB-C data port** to your computer using a data cable. Disconnect any other Android devices. Unlock the R9 and tap **Allow** if it asks about USB debugging for your computer.

## 3. Check your R9 before installation

The installation script checks your R9’s firmware and bootloader. After you enter `CHECK`, it restarts the R9 to check both system slots. This step does not install anything.

**On your computer**, open **r9-a12-kit → scripts**. Follow only the row for your computer.

| Computer | What to do |
|---|---|
| Windows | Install [Git for Windows](https://gitforwindows.org/) with its default location if needed. If the files all say **install**, enable **File name extensions** in File Explorer’s **View** menu (under **Show** on Windows 11). Double-click **install.bat**. Windows needs to recognize the R9 both in Android and in recovery. |
| Mac | Double-click **install.command**. If it won’t open, open **Applications → Utilities → Terminal**. Type `bash`, press **Space**, drag **install.sh** into that window and press **Return**. |
| Linux | Right-click an empty area in the **scripts** folder and choose **Open in Terminal**. Type `bash install.sh` and press **Enter**. |

**Keep the text window on your computer open.** This is the terminal. It shows progress and asks you to confirm each action. Read the summary first. Expect **Android 10 on A** or **Android 12 on B**. If the prompts differ or you cannot confirm the slot history, press **Enter** alone at the prompt to stop. Otherwise, when you see this line, type just `CHECK` in that same window and press **Enter** (**Return** on a Mac).

```text
Type CHECK here and press Enter to continue, or press Enter alone to stop:
```

**On your R9**, a recovery menu appears. Leave it alone. Keep the USB cable connected. On Android 10 continue to step 4. On Android 12 skip to step 5.

## 4. Update R9 slot B from Android 10 to Android 12

**Already running the supported Android 12 beta?** Skip to [step 5](#5-flash-modified-android-12-kernel-and-install-rgb-lab-apk).

1. **R9** — The script checks both slots and restarts Android automatically. Unlock the screen and tap **Allow** if asked.
2. **Computer** — When the same window asks for `COPY`, type `COPY` and press **Enter**. Wait for **Ready**. The script has checked and copied the ZIP. It has not started the upgrade. You can close this window now.
3. **R9** — Open **Technical Support → Firmware Upgrade → Local upgrade → Internal Storage → Download**. **Selecting the ZIP starts the upgrade immediately and replaces slot B.** Tap **R9-A12beta-20241105.zip**. Keep power connected and wait for the R9 to restart on its own.
4. **R9** — Unlock the screen and confirm **Settings → About device** shows Android 12. If you still see Android 10, stop. If USB debugging prompts you again, tap **Allow** for your computer.
5. **R9** — Before changing anything else, open Settings, Equalizer and FiiO Music. Play a familiar track through your usual output. If an app crashes or audio sounds wrong, [stop and troubleshoot](advanced-installation.md#only-if-you-encounter-the-migration-crashes). Otherwise pause playback and turn down the amplifier again.
6. **Computer** — [Reopen the same installation script](#3-check-your-r9-before-installation). Type `CHECK` when prompted and press **Enter**.

## 5. Flash Modified Android 12 kernel and Install RGB Lab APK

RGB Lab needs a modified kernel to control the lights. The script first flashes that kernel to slot B, then installs the app after the R9 restarts.

1. **R9** — Leave the recovery menu alone. The R9 waits for you to confirm on the computer.
2. **Computer** — When the window asks for `FLASH`, type `FLASH` and press **Enter**. This replaces the boot image on B. Keep power and USB connected. The script restarts the R9.
3. **R9** — Once Android starts, unlock the screen and tap **Allow** if asked.
4. **Computer** — When prompted, type `APPS` and press **Enter**. Wait until the window tells you to open RGB Lab. The script installs RGB Lab and adds a Settings shortcut if needed.

## 6. Testing

Open **RGB Lab → Verify → Test pink**. Tap **Yes, pink** only if the knob turns pink and the strip stays unchanged. Otherwise leave Auto off and stop.

To match album colors, play a track with artwork. In RGB Lab, open **Now Playing**. Enable notification access if you’re comfortable with Android’s permission prompt. Check the cover, select **Both**, tap **Auto off** to turn it on and switch albums.

**If anything stops unexpectedly**, keep power connected and save the message. Never repeat a failed flash, switch slots blindly or wipe data. If only app installation failed, [retry just the apps](advanced-installation.md#7-install-and-test-the-apps).

## 7. Undo and go back

**Optional. Skip this section if you want to keep using Android 12.** Switching to slot A tells the R9 to start from the system already there. It leaves the RGB installation on B. Both slots share your data, so switching back won’t restore old settings or undo database changes. Android 10 may be unable to read data changed by Android 12.

> **Rollback after the Android 12 upgrade is untested.** Continue only if you know slot A held working, original FiiO 1.0.6 and no later update has overwritten it. If you’re unsure, stop. The checks below cannot identify the firmware on A.

### Before you switch

**If Android won’t start**, skip the Android commands. Read [how to enter recovery with the physical buttons](advanced-installation.md#return-to-slot-a). That route is unverified on a failed boot. Never select **Wipe data/factory reset**.

**On your R9**, back up new files off the device, turn off Auto in RGB Lab, pause playback and turn down the amplifier. Keep power connected. Connect only the R9 to your computer using the rear USB-C data port. Unlock it and allow USB debugging.

**On your computer**, open **r9-a12-kit → platform-tools**. You won’t use the installation script this time.

- **Windows** — Right-click inside the folder and choose **Open Git Bash here**. You may need **Show more options** first.
- **Mac** — Open Terminal, type `cd`, press **Space**, drag the **platform-tools** folder into Terminal and press **Return**.
- **Linux** — Right-click inside the folder and choose **Open in Terminal**.

Enter each command separately in that window. Press **Enter** or **Return** after each one. **Stop if any result is missing or different.**

| Command | Expected result |
|---|---|
| `./adb devices` | One serial number followed by `device` |
| `./adb -d shell getprop ro.product.model` | `FiiO R9` |
| `./adb -d shell getprop ro.boot.slot_suffix` | `_b` — if you see `_a`, you’re already on A. Stop here. |
| `./adb -d shell timeout 2 update_engine_client --follow` | `UPDATE_STATUS_IDLE`. Never switch during an update. |

If all four checks pass, enter `./adb -d reboot fastboot`. Wait for the R9’s recovery menu. Leave the menu alone and continue on your computer.

### Check slot A before selecting it

| Command | Expected result |
|---|---|
| `./fastboot devices` | Exactly one device, your R9 |
| `./fastboot getvar is-userspace` | `yes` |
| `./fastboot getvar product` | `sdm660_64` |
| `./fastboot getvar slot-count` | `2` |
| `./fastboot getvar current-slot` | `b` |
| `./fastboot getvar slot-successful:a` | `yes` |
| `./fastboot getvar slot-unbootable:a` | `no` |

### Switch to A and restart

**Only if every check matches**, enter this command once on your computer. It changes which slot boots next without flashing another image.

```sh
./fastboot --set-active=a
```

Wait for **OKAY**. Then check the selection before restarting.

| Command | Expected result |
|---|---|
| `./fastboot getvar current-slot` | `a` |
| `./fastboot getvar slot-unbootable:a` | `no` |

Only if both results match, enter `./fastboot reboot`.

**On your R9**, wait for Android to start, unlock it and open **Settings → About device**. Expect Android 10. Leave RGB Lab Auto off.

**On your computer**, run `./adb -d shell getprop ro.boot.slot_suffix` again. Expect `_a`. Check `./adb -d shell getprop ro.build.version.incremental` for `eng.FiiO.20260625.025021`. See the [manual boot checks](advanced-installation.md#3-check-both-slots-and-start-the-upgrade-from-a) to confirm Android marked the boot successful.

**If the R9 fails to start, returns to B or asks for a wipe**, stop and save any error messages. Do not repeat the switch, erase data or relock the bootloader. [Review the recovery limits](https://github.com/sgorman71/r9/blob/main/docs/recovery.md) before taking further action.
