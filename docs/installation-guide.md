# Install RGB Lab on the FiiO R9

> **AT YOUR OWN RISK.** This unofficial project is based on FiiO’s November 2024 Android 12 **beta**. You could lose data or brick your R9. The author accepts no responsibility for damage or data loss. The manual procedure worked on one R9. The new scripts have only been tested with simulated devices. **Rollback remains untested.** Read [recovery instructions](advanced-installation.md#return-to-slot-a) first.

## 1. Check where you’re starting

The R9 has two system slots, A and B. They share your data. This procedure keeps A as a possible fallback. The launcher checks the active slot and both slots’ boot flags. It cannot identify the firmware on the inactive slot.

| Your R9 | What to do |
|---|---|
| Stock Android 10 (1.0.6) on A and B can be erased | Follow all steps. |
| Stock November 5 Android 12 beta on B with stock 1.0.6 preserved on A | Skip the firmware download and step 3. |
| RGB kernel already installed | Skip flashing. See [app installation](advanced-installation.md#7-install-and-test-the-apps). |
| Locked bootloader, different layout or uncertain history | **Stop.** Check the [manual guide](advanced-installation.md#what-happens-to-the-two-slots) before making changes. |

Back up your files, playlists, EQ and app settings **off the R9**. Keep the matching stock images and save the recovery instructions offline. Use reliable power, pause playback and turn down your amplifier.

## 2. Prepare your computer and R9

1. Extract the guided **r9-a12-kit.zip** into a new folder. Check for the three launchers under **scripts**. If [Releases](https://github.com/sgorman71/r9/releases) has no guided kit, use the [manual guide](advanced-installation.md) or wait for a release. GitHub’s source ZIP lacks the images and apps.
2. Extract [Google Platform Tools](https://developer.android.com/tools/releases/platform-tools) for your computer. Put the **platform-tools** folder beside **scripts** inside the kit.
3. **Android 10 only** — Save [FiiO’s original beta ZIP](https://fiio-test.fiio.net/R9-A12beta-20241105.zip) beside **scripts**. Keep the filename and leave it zipped. Make sure the R9 has room for the 1.19 GB file and the update.
4. On the R9, tap **Settings → About device → Build number** repeatedly. Enable **System → Developer options → USB debugging**. Connect only the R9 using its **rear USB-C data port**. Unlock it and tap **Allow** for your computer.

| Computer | Run from the kit’s **scripts** folder |
|---|---|
| Mac | Double-click **install.command**. If needed, open Terminal, type `bash ` with a space, drag **install.sh** into the window and press Return. |
| Windows | Double-click **install.bat**. Requires [Git Bash](https://gitforwindows.org/) in a standard location. Windows must recognize the R9 in both Android and Fastboot. |
| Linux | Open a terminal in **scripts** and run `bash install.sh`. |

## 3. Android 10 only — install FiiO’s beta

Run the launcher. Type **CHECK** when ready to restart. Leave the recovery menu alone. After Android starts, unlock it. Type **COPY** to prepare and verify the ZIP. Wait for **Ready**.

**Selecting the ZIP starts the upgrade immediately and replaces B.** On the R9 open **Technical Support → Firmware Upgrade → Local upgrade → Internal Storage → Download**. Pick **R9-A12beta-20241105.zip**. Keep power connected until the R9 restarts on its own.

## 4. Install RGB on Android 12

Check Settings, Equalizer, FiiO Music and audio playback first. [If an app crashes, stop here](advanced-installation.md#only-if-you-encounter-the-migration-crashes). Confirm Android 12 in About device. If you are still on Android 10, stop. Pause and turn the amp down again.

Run the same launcher. Type **CHECK**. When asked, type **FLASH** once to replace B’s boot image. Wait for Android, unlock it, then type **APPS** to install RGB Lab and a Settings shortcut if needed.

Open **RGB Lab → Verify → Test pink**. Confirm only if the knob alone turns pink. For album colors, open **Now Playing**, enable notification access if comfortable, choose **Both**, turn **Auto** on and switch albums.

**If anything stops unexpectedly**, keep power connected and save the message. Never repeat a failed flash, switch slots blindly or wipe data. If only app installation failed, [retry just the apps](advanced-installation.md#7-install-and-test-the-apps).
