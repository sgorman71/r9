# Post Android 12 Beta Fixes

**Experimental app updates for the FiiO R9.** Try Equalizer 2.0 and FiiO Cast 1.9.0 independently of RGB Lab. FiiO Music 3.3.6 is optional. The updater works with the stock or RGB kernel on FiiO’s **November 5, 2024 Android 12 beta** (`eng.FiiO.20241105.121144`). It uses USB debugging. You don’t need to unlock the bootloader, switch slots or flash firmware.

> **Use at your own risk.** We checked the files and simulated installation. We have not tested these app upgrades on a physical R9. Record EQ presets and back up app settings and playlists off the R9 first. An app update can change its database. Returning to an older version can lose settings or leave the app unable to start.

## 1. Prepare your computer

1. [Download the R9 source ZIP](https://github.com/sgorman71/r9/archive/05f7c8f1ddfb4f647868723c2810466127a34400.zip). Extract it, open the folder whose name starts with **r9-05f7c8f**, then open **Post Android 12 Beta Fixes**. If you already have this folder, use it. The older RGB installation kit has a different purpose.
2. Install [Python 3](https://www.python.org/downloads/) if needed. Use a currently supported version, at least 3.9. On Windows keep the Python launcher enabled. On Mac, if you use the python.org installer, run **Install Certificates.command** in its Python folder. No extra Python packages are needed.
3. Download [Google Platform Tools](https://developer.android.com/tools/releases/platform-tools) for your computer and extract the ZIP. Put the whole **platform-tools** folder beside **update.sh**, as shown below. You can reuse the folder from your RGB kit. If `adb` already works in your terminal, you can skip this step.

```text
Post Android 12 Beta Fixes/
├── update.bat
├── update.command
├── update.sh
├── scripts/
│   └── update.py
└── platform-tools/
    └── adb  (adb.exe on Windows)
```

## 2. Connect your R9

1. **On the R9**, pause playback, turn down your amplifier and close the apps you plan to update. Wait for any firmware update to finish.
2. Open **Settings → About device** and tap **Build number** repeatedly until developer mode is enabled. In **Settings → System → Developer options**, enable **USB debugging**.
3. Use the rear USB-C data port and a data cable. Disconnect other Android devices and close emulators. Unlock the R9 and tap **Allow** only for your own computer.

## 3. Choose what to update

**On your computer**, open **Post Android 12 Beta Fixes**. Keep the folder intact.

| Computer | Start here |
|---|---|
| Windows | Double-click **update.bat**. If file extensions are hidden, enable **File name extensions** in File Explorer’s View menu. Git Bash is not required. |
| Mac | Double-click **update.command**. Alternatively, open Terminal, type `sh` followed by a space, drag **update.sh** into the window and press **Return**. |
| Linux | Right-click inside the folder, choose **Open in Terminal**, type `sh update.sh` and press **Enter**. |

The text window checks the device and lists installed versions. If prompted on the R9, approve USB debugging and reopen the updater. Either active slot is acceptable because these are app updates. A slot change will not undo them.

**In that same computer window**, type a number and press **Enter** (Mac **Return**). For a first test, choose **1** and check the sound before trying **2**.

| Enter | Selection |
|---|---|
| 1 | Equalizer only |
| 2 | FiiO Cast only |
| 3 | FiiO Music only |
| 4 | Equalizer and Cast, leaving Music alone |
| 5 | All three, including Music |
| 0 | Exit without installing |

Review the list. Only when ready, type `INSTALL` and press **Enter**. Press **Enter** alone to cancel. Keep USB connected. The updater skips current or newer versions, downloads all selected updates before installing any, and checks the installed version after each one. **Verified** means the expected version is installed. Check its behavior yourself in step 4.

## 4. Test on the R9

- **Equalizer** — Open Settings and Equalizer. At low volume, compare EQ on and off using the same track and output. Check manual PEQ, Auto EQ, saving a preset, and reopening it. Verify your usual player still works.
- **Cast** — Connect your usual remote client. Check playback, track changes and reconnecting after turning off the screen.
- **Music** — Open the library and play a familiar track. Check your playlists and output. If you use another player, confirm it still works too.

Once satisfied, unplug USB and turn off USB debugging if you no longer use it.

### If something goes wrong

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
| FiiO Music | 3.2.1 | 3.2.3 | 3.3.3 | 3.3.6 |

**Equalizer** already exists on the beta. The newer APK contains Auto EQ and preset-sharing features and requests network access. Whether the beta audio stack supports every feature remains unverified.

**Cast** is a candidate for FiiO’s [remote control improvements](https://www.fiio.com/newsinfo/1136390.html). FiiO does not establish that Cast alone provides the entire fix.

**Music** uses [FiiO’s standalone M/R/S player APK](https://forum.fiio.com/note/showNoteContent.do?id=202105071626425774349). The extracted firmware copy failed standalone signature verification. The downloaded 3.3.6 APK passed, and its signer matches the certificate embedded in the beta app. [FiiO cautions that player support is incomplete](https://fiio.com/newsinfo/1154604.html). Leave Music out if you don’t use it.

Equalizer and Cast also passed APK signature checks and matched the respective beta signers. Each target has a higher Android version code and a minimum SDK compatible with Android 12. This is evidence for a trial, not a guarantee. Our [earlier migration](../docs/advanced-installation.md#only-if-you-encounter-the-migration-crashes) exposed database downgrade problems in Equalizer and Music.

The updater leaves Bluetooth, FiiO Market, security patches, the audio drivers and RGB Lab untouched.

### Download and test details

The updater requests only the compressed blocks containing Equalizer and Cast from [FiiO’s 1.0.6 ZIP](https://r9pack.fiio.net/beta/R9-update-1.0.6.zip), about 12 MB combined. It never sends Android 10 firmware to the R9. [Music 3.3.6](https://fiio-file.fiio.net/FiiOMusicAndroidM3.3.6.apk) adds about 127 MB. Downloads are temporary. The repository contains no FiiO APKs.

The byte ranges in [update.py](scripts/update.py) apply only to the 1,061,732,679-byte archive with SHA-256 `94d567c2dbc79443cfc2ccc9d5a831d621d25f273a1a05eba573cf33fe66cd01`. The updater checks the returned ranges and their hashes before XZ decompression, then checks the size and SHA-256 of each APK against the verified sample. Android checks update signatures during installation.

From the repository root, run `python3 -B tests/test-app-updater.py` for offline tests with simulated USB and downloads. The three live downloads were separately checked against local reference APKs. Physical device installs and Windows and Linux execution remain untested.
