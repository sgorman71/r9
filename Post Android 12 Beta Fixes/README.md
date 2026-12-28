# Post Android 12 Beta Fixes

**Experimental app updates for the FiiO R9.** Update FiiO Cast and FiiO Music independently of RGB Lab. Equalizer and FiiO Market are separate experimental options. The updater works with the stock or RGB kernel on FiiO’s **November 5, 2024 Android 12 beta** (`eng.FiiO.20241105.121144`). It uses USB debugging. You don’t need to unlock the bootloader, switch slots or flash firmware.

**To check Music after installation or any time later**, run the launcher below and choose **3**. Each time you choose Music, the updater checks FiiO’s release pages. Nothing runs in the background. Cast and Equalizer use specific versions from R9 firmware 1.0.6. Option **5** offers [FiiO Market 1.11.0 from JM21 firmware 1.1.5](#fiio-market-and-play-protect).

> **Equalizer 2.0 — install at your own risk.** Google Play Protect blocked this APK as potentially harmful on our R9. We extracted it directly from FiiO’s official 1.0.6 firmware and verified its signature against the beta Equalizer. The reason for the detection is unknown. A matching signature does not prove safety. The author accepts no responsibility for damage, data loss or security issues.
>
> **If in doubt, keep your current Equalizer.** Leave Play Protect enabled. [Review the choices on the R9](#equalizer-and-play-protect) before confirming.

We verified that Cast 1.9.0, Equalizer 2.0, Market 1.11.0 and Music 3.3.6 installed on one R9. Newer Music releases may be untested. We haven’t verified all app functions.

Record EQ presets and back up app settings and playlists off the R9 first. An app update can change its database. Returning to an older version can lose settings or leave the app unable to start.

## 1. Prepare your computer

1. [Download the current repository ZIP](https://github.com/sgorman71/r9/archive/refs/heads/main.zip). Extract it and open **r9-main → Post Android 12 Beta Fixes**. You can keep this folder on its own and reuse it. If you have the old Kit 2 updater, replace it with this folder to enable live Music checks. You do not need the RGB kit.
2. Install [Python 3](https://www.python.org/downloads/) if needed. Use a currently supported version, at least 3.9. On Windows keep the Python launcher enabled. On Mac, if you use the python.org installer, run **Install Certificates.command** in its Python folder. No extra Python packages are needed.
3. Keep the **scripts** folder with the three **update** files. You can skip downloading Android tools yourself. The updater checks for ADB on this computer first.

## 2. Connect your R9

1. **On the R9**, pause playback, turn down your amplifier and close the apps you plan to update. Wait for any firmware update to finish.
2. Open **Settings → About device** and tap **Build number** repeatedly until developer mode is enabled. In **Settings → System → Developer options**, enable **USB debugging**.
3. Use the rear USB-C data port and a data cable. Disconnect other Android devices and close emulators. Unlock the R9 and tap **Allow** only for your own computer.

## 3. Choose an app or volume display

**On your computer**, open **Post Android 12 Beta Fixes**. Keep the folder intact. **Mac users should double-click update.command.** It starts the shell script for you.

| Computer | Start here |
|---|---|
| Windows | Double-click **update.bat**. If file extensions are hidden, enable **File name extensions** in File Explorer’s View menu. Git Bash is not required. |
| Mac | Double-click **update.command**. You’ll see a Terminal window with the updater’s questions. |
| Linux | Right-click inside the folder, choose **Open in Terminal**, type `sh update.sh` and press **Enter**. |

**First run on your computer** — If ADB is missing, the window offers to download Google Platform Tools 35.0.2. Review [Google’s SDK terms](https://developer.android.com/studio/terms). If you agree, type `Y` and press **Enter** (Mac **Return**). The updater checks the download, extracts it in the updater folder and continues automatically. Press **Enter** alone to cancel. This step installs nothing on your R9.

**On your R9**, unlock the screen and tap **Allow** if a USB debugging prompt appears. If the computer window says it stopped, reopen the updater. When connected, the window shows each installed version or Android build number. Music says **check FiiO for the newest player release** until you choose it. Either active slot is acceptable because these are app updates. A slot change will not undo them.

Enter a number in the computer window and press **Enter** (Mac **Return**).

| Enter | What the updater checks |
|---|---|
| **3** | FiiO Music only. Look up current player releases on FiiO’s websites. |
| **2** | FiiO Cast only. Compare with Cast 1.9.0. |
| **4** | Check Cast 1.9.0 and look up Music. Leave Equalizer and Market untouched. |
| **1** | Compare with experimental Equalizer 2.0. See the Play Protect warning above. |
| **5** | FiiO Market 1.11.0 only. Review the [Play Protect warning and added permissions](#fiio-market-and-play-protect). |
| **6** | [Volume display mode](#volume-display-mode). View or change the R9’s built-in volume panel. |
| **0** or Enter | Exit without installing. |

### Volume display mode

Choose **6** from the main menu while using the R9 owner profile. Note the current mode. In the second menu, **choosing a number and pressing Enter saves it immediately**. Press **Enter** alone or **0** to cancel.

| Choice | Built-in panel |
|---|---|
| **1** | Standard dial |
| **2** | Side slider |
| **3** | Full-screen dial with the level and gain, normally hidden in R9 Settings |

The updater checks the saved preference. It does not adjust the volume, change gain, install an app or restart Android. The new panel appears the next time Android shows the volume controls. Pause playback and disconnect listening equipment before trying the controls. The knob and touch controls can change the actual level.

To switch back, run **6** again and select your previous mode. If USB disconnects or verification fails, reopen **6** to check the current value before retrying. [Hardware observations and remaining checks](docs/volume-mode-3.md)

### Review and confirm app updates

**To check without installing**, choose **3** and press **Enter** if asked to confirm. If the installed build already meets the known target, the updater exits without a prompt.

**To update**, review the selected versions. Type `INSTALL` to authorize downloading, checking and installing eligible Cast or Music updates. Equalizer requires `INSTALL EQ` and Market requires `INSTALL MARKET`. Read the instructions below before proceeding.

Keep USB connected. The updater checks every selected download before the first installation. It compares Android build numbers and skips equal or older builds. For newly discovered Music releases, the build number is inside the APK, so the updater may need to download a release again to make that comparison. It checks the device, slot and installed build again before each install. **Verified** means the expected build is installed. Test the app in step 4.

### Equalizer and Play Protect

Choose **1** for Equalizer alone. Press **Enter** to cancel or type `INSTALL EQ` to start the installation. Keep Play Protect enabled and watch the R9 screen. The script never selects an option on the R9.

If Play Protect shows **Harmful app blocked** for **Equalizer**, you have two choices.

- **Keep the existing version.** Tap **Got it**. The updater may report that installation failed.
- **Proceed at your own risk.** If you accept the warning, tap **More details → Install anyway** on the R9. If that option is unavailable, stop.

After installation, open **Google Play Store → profile icon → Play Protect → Scan**. Review the result and check the Equalizer version under **Settings → Apps**.

On our R9, Play Protect initially continued to flag Equalizer after installation. A later scan reported **No harmful apps found**, and Equalizer 2.0 remained enabled. We don’t know why the result changed. Another scan may still flag the app, and a clean scan cannot guarantee safety.

### FiiO Market and Play Protect

Choose **5** to update the R9’s existing `com.fiio.market` app, labeled **Applications**. The Android 12 beta ships with version 1.3 (build 3). This option offers version 1.11.0 (build 11) from [FiiO’s JM21 firmware 1.1.5](https://forum.fiio.com/note/showNoteContent.do?id=202412181641298410115&tid=17). It skips build 11 or higher. It never installs JM21 firmware or any catalog apps.

**Google Play Protect flagged Applications as potentially harmful on our R9.** The APK passed signature verification and matched the R9 Market signing certificate. We don’t know what triggered the warning. The new version can see all installed apps (`QUERY_ALL_PACKAGES`) and download without notifications (`DOWNLOAD_WITHOUT_NOTIFICATION`). Android granted both permissions on our R9.

Press **Enter** to keep your current version. If you accept the risks, type `INSTALL MARKET` and review any prompt on the R9. Leave Play Protect enabled. If the warning names **Applications**, choose **Got it** to stop or **More details → Install anyway** to proceed at your own risk if offered. The updater never responds to Play Protect for you. After installation, open **Play Store → profile icon → Play Protect → Scan**.

On our R9 the warning initially remained after installation. A rescan reported **No harmful apps found**, and build 11 stayed enabled. This result may vary and cannot guarantee safety.

### How Music discovery works

The updater compares numeric versions from the [English](https://forum.fiio.com/note/showNoteContent.do?id=202105071626425774349&tid=132) and [Chinese](https://bbs.fiio.com/phoneNote/showNoteContent.do?id=201911191751398473476&tid=5) release pages. It recognizes direct HTTPS links to M/R/S player APKs named like `FiiOMusicAndroidM3.3.6.apk` on known FiiO download hosts. It ignores phone and other player editions. The newest recognized version wins, with the verified 3.3.6 release as a minimum.

The updater retries a timed-out page once. If only one page works, the updater warns that a newer release could be missing. If neither has a recognized link, it stops before installing anything in that selection. You can still choose **2** for Cast alone. A same-version replacement published under the same filename may go undetected.

Google Play can still offer a Music build signed with a different key. Android rejected that update on our R9. You can rerun **3** whenever you want to check FiiO directly.

## 4. Test on the R9

- **Equalizer** — Open Settings and Equalizer. At low volume, compare EQ on and off using the same track and output. Check manual PEQ, Auto EQ, saving a preset, and reopening it. Verify your usual player still works.
- **Market** — Open **Applications** and scroll the catalog. On our R9, FiiO Music showed **Open** and FiiO Control showed **Download**. On that device, Market installed FiiO Control 5.0.0 (build 113) and its main screen opened. Accessory control was not tested.
- **Cast** — Connect your usual remote client. Check playback, track changes and reconnecting after turning off the screen.
- **Music** — Open the library and play a familiar track. Check your playlists and output. If you use another player, confirm it still works too.

Once satisfied, unplug USB and turn off USB debugging if you no longer use it.

### If something goes wrong

- **Manual setup** — If the Google download fails, [download Google Platform Tools](https://developer.android.com/tools/releases/platform-tools) for your computer. Extract the ZIP. Put the **platform-tools** folder containing **adb** (Windows **adb.exe**) inside **Post Android 12 Beta Fixes**, beside **scripts**, then reopen the updater. If an incomplete folder is already there, move it aside first. The updater never replaces it.
- **No device detected** — Try a USB data cable in the R9’s rear USB-C port. Unlock the R9, check USB debugging and close any Android emulators.

- **Wrong device, missing app or busy updater** — Check the exact build and USB connection. Select only apps already installed. Don’t change slots to pass a check.
- **Download or checksum error** — Stop. Check your connection and the project for a revised updater. Never substitute an APK from an unrelated site.
- **Install failed or interrupted** — Note the error and check each app under **Settings → Apps**. Earlier successful updates remain installed. The updater never uninstalls an app, clears data or forces a downgrade.
- **Crashes, missing audio or unexpected gain** — Pause playback and turn down the amplifier. Stop further updates. If Android offers **Uninstall updates** on that app’s information page, review its data-loss warning before deciding. Returning to the factory app may erase data or leave a database unreadable. There is no guaranteed rollback. Avoid clearing data or factory resetting as a first response.

## Why these versions?

[FiiO’s R9 firmware history](https://forum.fiio.com/note/showNoteContent.do?id=202401061433420269244) lists Android 10 releases 1.0.4 (April 2024) and 1.0.6 (June 2026) on either side of the November 2024 Android 12 beta. FiiO mentions 1.0.5, but we could not verify a separate package for it. We compared the APKs bundled in the three available builds. The R9 we inspected still had the beta versions.

| App | 1.0.4 | Android 12 beta | 1.0.6 | Offered here |
|---|---|---|---|---|
| Equalizer | 1.2 | 1.2 | 2.0 | 2.0 |
| FiiO Cast | 1.1 | 1.2 | 1.9.0 | 1.9.0 |
| FiiO Music | 3.2.1 | 3.2.3 | 3.3.3 | Latest recognized player release, minimum 3.3.6 |

**Equalizer** already exists on the beta. The newer APK contains Auto EQ and preset-sharing features and requests network access. Whether the beta audio stack supports every feature remains unverified.

**Cast** is a candidate for FiiO’s [remote control improvements](https://www.fiio.com/newsinfo/1136390.html). FiiO does not establish that Cast alone provides the entire fix.

**Music** uses [FiiO’s standalone M/R/S player APK](https://forum.fiio.com/note/showNoteContent.do?id=202105071626425774349). The extracted firmware copy failed standalone signature verification. The downloaded 3.3.6 APK passed, and its signer matches the certificate embedded in the beta app. [FiiO cautions that player support is incomplete](https://fiio.com/newsinfo/1154604.html). Leave Music out if you don’t use it.

Equalizer and Cast also passed APK signature checks and matched the respective beta signers. Each target has a higher Android version code and a minimum SDK compatible with Android 12. This is evidence for a trial, not a guarantee. Our [earlier migration](https://github.com/sgorman71/r9/blob/main/docs/advanced-installation.md#only-if-you-encounter-the-migration-crashes) exposed database downgrade problems in Equalizer and Music.

The updater leaves Bluetooth, security patches, the audio drivers and RGB Lab untouched.

### Download and test details

The updater requests only the compressed blocks containing Equalizer and Cast from [FiiO’s 1.0.6 ZIP](https://r9pack.fiio.net/beta/R9-update-1.0.6.zip), about 12 MB combined. It never sends Android 10 firmware to the R9. [Music 3.3.6](https://fiio-file.fiio.net/FiiOMusicAndroidM3.3.6.apk) adds about 127 MB. Downloads are temporary. The repository contains no FiiO APKs.

The Equalizer and Cast byte ranges in [update.py](scripts/update.py) apply only to the 1,061,732,679-byte archive with SHA-256 `94d567c2dbc79443cfc2ccc9d5a831d621d25f273a1a05eba573cf33fe66cd01`. The updater checks the returned ranges and their hashes before XZ decompression, then checks Cast and Equalizer against verified APK sizes and SHA-256 hashes. Music 3.3.6 also has a fixed size and SHA-256.

Market uses bytes `388526273–393375480` (about 4.85 MB) from the [JM21 1.1.5 ZIP](https://jm21pack.fiio.net/1.1.3/JM21-update-1.1.5.zip). The updater requires the expected archive size of 1,843,931,964 bytes and verifies the downloaded range and extracted APK against separate SHA-256 hashes. The APK hash is `d0323a0c94b74232fb3289b753c1cdd4d63e168950d6b42ef539efbf275ce178`.

For Music, the updater checks the APK’s package (`com.fiio.music`), version, Android 12 SDK compatibility and embedded APK v2 signing certificate against the known R9 signer. A new release has no pre-recorded file hash. Its SHA-256 is calculated after download and checked again just before installation to detect file changes. Android verifies the actual signature when installing the update. A matching certificate alone cannot establish app safety or full hardware compatibility.

From the repository root, run `python3 -B tests/test-app-updater.py` for offline tests with simulated USB and downloads. All four live downloads were checked against local reference APKs. Market was installed manually over ADB. Option 5 then reproduced the tested APK in a separate download check and skipped the already installed build on the R9. On macOS, the live Music check detected build 120 on an R9 and skipped installation. The download and metadata checks passed on the official 3.3.6 APK. The updater installed Cast 1.9.0 and Equalizer 2.0 on that R9. We simulated newer Music builds and their installation. Windows and Linux execution remain untested.
