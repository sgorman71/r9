# Install RGB Lab on the FiiO R9

> **AT YOUR OWN RISK.** This unofficial modification uses FiiO’s November 2024 Android 12 **beta**. You could lose data or brick your R9. The author accepts no responsibility for damage or data loss. The manual procedure worked on one R9. The scripts have only been tested with simulated devices. **Rollback remains untested.** Read and save [section 7, Undo and go back](#7-undo-and-go-back) before starting.

**[Download r9-a12-kit.zip (32 MB)](https://github.com/sgorman71/r9/releases/download/v0.4-kit.4/r9-a12-kit.zip)** · [Prerelease notes and checksum](https://github.com/sgorman71/r9/releases/tag/v0.4-kit.4)

Kit 4 includes the four-second idle delay, solid idle colors for both lights, visual color pickers and automatic Platform Tools setup. The **Source code** downloads on GitHub lack the apps and boot images.

## Update RGB Lab only

If the compatible RGB kernel is already installed, download [rgb-lab.apk](https://github.com/sgorman71/r9/releases/download/v0.4-kit.4/rgb-lab.apk). This is the kit 4 app, including separate solid idle colors and visual pickers. Idle colors wait four uninterrupted seconds without playback, keeping brief track changes from flashing the idle color. Resuming playback cancels the pending change. It has no idle sweeps. You do not need to flash or switch slots to update the app.

Connect only the R9 using the rear USB-C data port, enable USB debugging, unlock it and allow this computer. Use [Google Platform Tools](https://developer.android.com/tools/releases/platform-tools) or the tools from your existing kit. Open Terminal (Git Bash on Windows) in the folder containing the downloaded APK with `adb` on PATH. Check `adb devices` for exactly one authorized USB device and run:

```sh
adb -d shell getprop ro.product.model
adb -d shell getprop ro.build.version.incremental
```

Expect `FiiO R9` and the supported Android 12 build `eng.FiiO.20241105.121144`. Stop if either differs. Check the APK against [sha256sums.txt](https://github.com/sgorman71/r9/releases/download/v0.4-kit.4/sha256sums.txt). On macOS use `shasum -a 256 rgb-lab.apk`; on Linux or Git Bash use `sha256sum rgb-lab.apk`. Expect:

```text
5fcc5cffb01bc651255f4ff58fb3fdc866a964cb2f385c791819f1552fe13800  rgb-lab.apk
```

Then install it as an update:

```sh
adb -d install -r rgb-lab.apk
```

Expect `Success`. This preserves app data; stop on a signature conflict and do not uninstall to work around it. Open **RGB Lab → Settings → Idle Mode** and tap either colored swatch for its wheel, brightness, presets and hex input. Idle still requires Auto and RGB verification. The APK was installed as an update on one supported R9; the picker state and output logic passed host tests. Visual picker interactions have not yet been verified on hardware.

## 1. Prepare your computer and R9

**On your computer**

1. [Download **r9-a12-kit.zip** (32 MB)](https://github.com/sgorman71/r9/releases/download/v0.4-kit.4/r9-a12-kit.zip) if you haven’t already. Open your **Downloads** folder and extract the ZIP into a new folder called **r9-a12-kit**.
2. Open that folder. Check that it contains **scripts**, **a12-rgb.img** and **a12-stock-boot.img**. If any are missing, stop.
3. **Windows only** — Install [Git for Windows](https://gitforwindows.org/) in its default location if needed. It includes Git Bash.
4. Check for **install-tools.sh** inside **scripts**. If it’s missing, you have an older kit. Download the ZIP in item 1 and extract it into a fresh folder. Leave **install-tools.sh** alone. The installation script runs it for you.

**On your R9**

1. Open **Settings → About device**. Note the **Android version**, then tap **Build number** repeatedly until developer mode is enabled.
2. Open **Settings → System → Developer options** and turn on **USB debugging**.
3. Connect the **rear USB-C data port** to your computer using a data cable. Disconnect any other Android devices. Unlock the R9 and tap **Allow** if it asks about USB debugging for your computer.

## 2. Determine your Path

**Why the slot matters** — The R9 can store two system installations, one on A and one on B. We recommend keeping the original Android 10 firmware on **A** as a possible fallback and running Android 12 with RGB on **B**. This is the layout we tested. The installation script only flashes B. Both slots share your personal data.

### Check your active slot

**On your computer**, open **r9-a12-kit → scripts**. Follow only the row for your computer.

| Computer | What to do |
|---|---|
| Windows | If the files all say **install**, enable **File name extensions** in File Explorer’s **View** menu (under **Show** on Windows 11). Double-click **install.bat**. Windows needs to recognize the R9 both in Android and in recovery. |
| Mac | Double-click **install.command**. If it won’t open, open **Applications → Utilities → Terminal**. Type `bash`, press **Space**, drag **install.sh** into that window and press **Return**. |
| Linux | Right-click an empty area in the **scripts** folder and choose **Open in Terminal**. Type `bash install.sh` and press **Enter**. |

**First run** — If Google Platform Tools are missing, the script offers to download version 35.0.2. Review [Google’s SDK terms](https://developer.android.com/studio/terms). If you agree, type `Y` and press **Enter** (**Return** on Mac). It checks the download, extracts it into **r9-a12-kit → platform-tools** and continues. Press **Enter** alone to cancel.

**On the R9**, approve USB debugging if asked. If the computer says it stopped, reopen the script. If the cable isn’t detected, check the rear USB-C port and use a data cable.

**On the computer**, read the line showing Android version, active slot and build. For example, `Android 12 | active slot _b | build eng.FiiO.20241105.121144` means Android 12 is running on B. The script rejects a locked bootloader or unsupported build. **Leave the window open and wait before entering CHECK.** The R9 hasn’t restarted yet.

<details>
<summary>Manual Platform Tools setup or independent slot check</summary>

If the automatic download fails, [get Google Platform Tools](https://developer.android.com/tools/releases/platform-tools), extract the ZIP and place the **platform-tools** folder beside **scripts**. Move an incomplete folder aside first. Reopen the installation script.

**On your computer**, open the folder containing ADB, usually **r9-a12-kit → platform-tools**. Use the instructions for your computer to open a terminal in that folder.

- **Windows** — Right-click an empty area inside the folder and select **Open Git Bash here**. On Windows 11, choose **Show more options** first if needed.
- **Mac** — Open **Applications → Utilities → Terminal**. Type `cd`, press **Space**, drag the **platform-tools** folder into the window and press **Return**.
- **Linux** — Right-click inside the folder and select **Open in Terminal**.

Copy each command into that window separately. Press **Enter** (**Return** on Mac) after each one. These checks won’t restart the R9 or change either slot.

| Command | What to look for |
|---|---|
| `./adb devices` | One serial number followed by `device`. If it says `unauthorized`, unlock the R9, tap **Allow** and run this command again. If no device appears, check the USB cable and port. |
| `./adb -d shell getprop ro.boot.flash.locked` | `0` means unlocked. If you see `1` or no result, stop. |
| `./adb -d shell getprop ro.boot.slot_suffix` | `_a` means slot A is running. `_b` means slot B is running. |
| `./adb -d shell getprop ro.build.version.release` | Android version `10` or `12`. |
| `./adb -d shell getprop ro.build.version.incremental` | The full build number. Match it exactly to the table below. |

</details>

### Choose your next step

**The checks identify only the running system.** They can’t tell you what the other slot contains or prove the kernel is original. If RGB is already installed, [update just the apps](advanced-installation.md#7-install-and-test-the-apps).

| Active slot and Android version | Required build and history | Your path |
|---|---|---|
| `_a` and `10` | `eng.FiiO.20260625.025021` — original FiiO 1.0.6 on A. You can erase B. | **Upgrade first.** Follow steps 3 through 6. |
| `_b` and `12` | `eng.FiiO.20241105.121144` — original November 5 beta on B. You know A still holds working stock 1.0.6. | **Install RGB directly.** Follow step 3, then steps 5 and 6. |

**Stop** if you have Android 10 on B, Android 12 on A, a different build, a locked bootloader, missing results or uncertain slot history. Don’t switch slots to make the table match. [Read how the two slots work](advanced-installation.md#what-happens-to-the-two-slots).

Before continuing, back up files, playlists, EQ presets and app settings off the R9. Keep the matching original firmware and boot images. Connect reliable power, pause playback and turn down your amplifier.

- **Upgrade first** — On your computer, download [FiiO’s beta ZIP](https://fiio-test.fiio.net/R9-A12beta-20241105.zip) into **r9-a12-kit**, beside **scripts**. Leave **R9-A12beta-20241105.zip** zipped. Check the R9 has room for the 1.19 GB file and the update. If the script is waiting for the ZIP, press Enter after the download finishes and wait for the checksum check. FiiO’s updater will write to inactive slot B.
- **Install RGB directly** — On the R9, open Settings, Equalizer and FiiO Music. Play a familiar track through your usual output. If an app crashes or audio sounds wrong, [stop and troubleshoot](advanced-installation.md#only-if-you-encounter-the-migration-crashes). Otherwise pause playback and turn down the amplifier again.

## 3. Check your R9 before installation

The installation script checks your R9’s firmware and bootloader. After you enter `CHECK`, it restarts the R9 to check both system slots. This step does not install anything.

**Use the window you opened in step 2.** If you closed it, [open the same script again](#check-your-active-slot).

**Keep the text window on your computer open.** This is the terminal. It shows progress and asks you to confirm each action. Read the summary first. It must match your results from step 2. If the prompts differ or you cannot confirm the slot history, press **Enter** alone at the prompt to stop. Otherwise, when you see this line, type just `CHECK` in that same window and press **Enter** (**Return** on a Mac).

```text
Type CHECK here and press Enter to continue, or press Enter alone to stop:
```

**On your R9**, a recovery menu appears. Leave it alone. Keep the USB cable connected. Follow the path you selected in step 2.

- **Upgrade first** — Expect **Android 10 on A**, then continue to step 4 for `COPY`.
- **Install RGB directly** — If the script confirmed **Android 12 on B**, keep this window open and go straight to [step 5](#5-flash-modified-android-12-kernel-and-install-rgb-lab-apk).

## 4. Update R9 slot B from Android 10 to Android 12

**Upgrade first only.** Continue only if the script confirmed Android 10 on A and you can replace B.

1. **R9** — The script checks both slots and restarts Android automatically. Unlock the screen and tap **Allow** if asked.
2. **Computer** — When the same window asks for `COPY`, type `COPY` and press **Enter**. Wait for **Ready**. The script has checked and copied the ZIP. It has not started the upgrade. You can close this window now.
3. **R9** — Open **Technical Support → Firmware Upgrade → Local upgrade → Internal Storage → Download**. **Selecting the ZIP starts the upgrade immediately and replaces slot B.** Tap **R9-A12beta-20241105.zip**. Keep power connected and wait for the R9 to restart on its own.
4. **R9** — Unlock the screen. If USB debugging prompts you again, tap **Allow** for your computer.

   **Can’t find Settings after the upgrade?** On our R9 with Niagara Launcher, the Settings icon disappeared from the app list, but Settings was still installed. Swipe down twice from the top of the screen and tap the gear. If USB debugging is authorized, you can also [open Settings from your computer](advanced-installation.md#5-prove-stock-android-12-works). Step 5 adds a replacement shortcut if needed.

   Open **Settings → About device** and confirm it shows Android 12. If you still see Android 10, stop.
5. **Computer** — [Reopen the script from step 2](#check-your-active-slot). You should now see `_b`, `12` and `eng.FiiO.20241105.121144`. If any result differs, stop. Do not repeat the upgrade.
6. Follow the **Install RGB directly** path in step 2, including the R9 audio check. [Continue in the same window with step 3](#3-check-your-r9-before-installation). Confirm it says **Android 12 on B**, then type `CHECK` and press **Enter**. Keep this window open for step 5.

## 5. Flash Modified Android 12 kernel and Install RGB Lab APK

**Continue in the same window on your computer where you last typed `CHECK`.** The installation script is still running. Don’t open another window or start the script again.

- **Already on Android 12 when you started?** Use the window you opened in step 2 and kept open through step 3.
- **Just upgraded from Android 10?** Use the window you reopened at the end of step 4. The earlier window where you typed `COPY` has finished its job.

1. **R9** — Leave the recovery menu alone. Keep power and USB connected.
2. **Computer** — Wait for the script to finish checking both slots. Look for this exact prompt in that window.

   ```text
   Type FLASH here and press Enter to continue, or press Enter alone to stop:
   ```

   **Stop if the script reports an error or the window closes.** Don’t type `FLASH` into a blank terminal. It’s an answer to the script’s question.

3. **Computer** — Continue only if you confirmed the supported Android 12 beta on B and know stock Android 10 is preserved on A. Type `FLASH` and press **Enter** (**Return** on Mac). The script writes the modified RGB kernel to slot B and restarts the R9. **Keep this same window open during the restart.**
4. **R9** — Once Android starts, unlock the screen and tap **Allow** if asked.
5. **Computer** — Return to that same window. When the script asks for `APPS`, type `APPS` and press **Enter**. This installs the RGB Lab app (APK) (and adds a Settings shortcut if needed). When you see **Open RGB Lab**, you can close the window and continue to step 6.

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

**On your computer**, open the **platform-tools** folder printed by the script in step 2, usually **r9-a12-kit → platform-tools**. If you cannot find it, use the manual Platform Tools setup in step 2 without starting the script.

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
