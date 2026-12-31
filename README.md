# RGB Lab for the FiiO R9

Match the volume knob and light strip to the album playing on your R9. Give each light a different color, let just one follow the artwork, or save a favorite pair for everyday listening.

<p align="center">
  <a href="https://github.com/sgorman71/r9/releases"><img alt="Latest R9 prerelease" src="https://img.shields.io/github/v/release/sgorman71/r9?include_prereleases&amp;sort=date&amp;label=prerelease&amp;color=e57924"></a>
  <a href="https://github.com/sgorman71/r9/actions/workflows/validate.yml"><img alt="host checks status" src="https://img.shields.io/github/actions/workflow/status/sgorman71/r9/validate.yml?branch=main&amp;label=host%20checks"></a>
  <a href="https://github.com/sgorman71/r9/releases"><img alt="R9 installation kit ZIP downloads across all releases" src="https://img.shields.io/github/downloads/sgorman71/r9/r9-a12-kit.zip?displayAssetName=false&amp;label=kit%20downloads"></a>
  <a href="docs/installation-guide.md"><img alt="device FiiO R9" src="https://img.shields.io/badge/device-FiiO%20R9-007ec6"></a>
  <a href="docs/firmware-compatibility.md"><img alt="installer Android 12 beta Nov 2024" src="https://img.shields.io/badge/installer-Android%2012%20beta%20Nov%202024-e57924"></a>
</p>

**[Installation guide](docs/installation-guide.md)** · [App controls](app/README.md) · [Compatibility](docs/firmware-compatibility.md) · [Developer guide](docs/developer-guide.md)

> **Unofficial project · Use at your own risk.** RGB Lab is an independent community project. It is not affiliated with, sponsored by, endorsed by or supported by FiiO. Product names and trademarks belong to their respective owners.
>
> The RGB installation kit targets only the FiiO R9 running FiiO’s **November 2024 Android 12 beta**. Custom colors require an unlocked device and a modified boot image. Unlocking or flashing can erase your data, prevent the device from starting, damage the device or affect warranty coverage. The manual procedure worked on one R9. The installation scripts have only been tested with simulated devices. Returning to Android 10 after migration remains untested.
>
> Back up your data, check [firmware compatibility](docs/firmware-compatibility.md) and read the [recovery limits](docs/recovery.md) before proceeding. Stop if you cannot verify the build or recover the device. The project carries no warranty. See the [license, exclusions and liability disclaimer](LICENSE.md).

**Android 14 port paused.** [Start with the port guide](Android%2014%20port/README.md) and [integration plan](Android%2014%20port/00-integration.md). A reached the launcher and Play Store, but the owner heard no headphone audio and returned to Android 12 B. Shared data did not provide a clean downgrade. There is no Android 14 installer. See the [evidence map](docs/android-14-roadmap.md) and [recovery limits](docs/recovery.md). The installation links below are for Android 12.

## What the build changes

FiiO’s stock controls give you eight solid colors and Rainbow. The modified kernel keeps those presets and lets RGB Lab send custom red, green and blue values to each light independently. Once installed, the app runs on the R9 with no computer attached.

The first screenshot shows **one cover driving two lights**. With **Dominant** assigned to the knob, RGB Lab picks up the dark brown in the artwork. **Vibrant** picks a brighter gold for the strip. Leave Auto on and the next cover gets its own pair.

| Now Playing | Colors | Lab | Settings |
| :---: | :---: | :---: | :---: |
| [<img src="docs/screenshots/now-playing.png" width="210" alt="Album cover with a brown knob swatch and a gold strip swatch">](docs/screenshots/now-playing.png) | [<img src="docs/screenshots/colors.png" width="210" alt="Manual color wheel, level control and RGB sliders">](docs/screenshots/colors.png) | [<img src="docs/screenshots/lab.png" width="210" alt="Eight-second lighting tests including hue sweep and white balance">](docs/screenshots/lab.png) | [<img src="docs/screenshots/settings.png" width="210" alt="Playback monitoring, neutral color filter and minimum level controls">](docs/screenshots/settings.png) |
| Match a cover | Pick a color | Check the LEDs | Tune Auto |

*RGB Lab 0.4 on the R9 running Android 12. Select a screenshot to open it at full size.*

## Try it your way

- **Keep the knob fixed.** Set the knob to a color you like, then select **Strip** in Now Playing. Only the strip will follow the music.
- **Bring out a second color.** Choose **Both** and tap each swatch to assign Dominant, Vibrant, Secondary or Opposite. Try Secondary when the two lights look too similar.
- **Make dark covers visible.** Switch to Enhanced, filter out near-black and neutral shades, and set a minimum level. Adjust the red, green and blue balance separately for each light.
- **Soften transitions.** Tap **Instant** to choose a fade of up to five seconds. When artwork is missing, keep the last colors or choose a fallback after two seconds.
- **Set the mood between tracks.** In Settings, enable Idle Mode separately for the knob and strip. Choose a separate solid color for each light. Auto switches to idle after playback has paused or stopped for four seconds, avoiding flashes during brief track changes.
- **Use manual controls.** Drag the wheel, enter a hex value or adjust the sliders. Save up to 12 colors or pairs. Run a hue sweep in Lab and tap **Stop** to hold a shade you like.

## Get started

The kit and APK links below point to the **v0.4-kit.4** prerelease. The [app source](app/README.md) is at RGB Lab **0.5.0** (Android version code 5). Check the release notes before comparing a downloaded build with the source.

Choose the download for your task. Extract ZIP files into a new folder and keep their contents together.

| Goal | Download | Instructions |
|---|---|---|
| Add artwork lighting to the R9 | [RGB installation kit (32 MB)](https://github.com/sgorman71/r9/releases/download/v0.4-kit.4/r9-a12-kit.zip) | [Check compatibility before flashing](docs/installation-guide.md) |
| Update RGB Lab on an R9 with RGB already installed | [RGB Lab APK](https://github.com/sgorman71/r9/releases/download/v0.4-kit.4/rgb-lab.apk) | [Update the app without reflashing](docs/installation-guide.md#update-rgb-lab-only) |
| Update FiiO apps on the supported Android 12 beta | [Current repository ZIP](https://github.com/sgorman71/r9/archive/refs/heads/main.zip) | [Set up Python and choose apps](Post%20Android%2012%20Beta%20Fixes/README.md) |

### Which file do I open?

Open **scripts** inside the RGB kit, or **r9-main → Post Android 12 Beta Fixes** inside the repository ZIP for the app updater. When the guide asks you to start, use the file for your computer.

| Computer | RGB installation | FiiO app updates |
|---|---|---|
| **Mac** | Double-click **install.command** | Double-click **update.command** |
| **Windows** | Double-click **install.bat** (requires Git Bash) | Double-click **update.bat** |
| **Linux** | In a terminal, run `bash install.sh` | In a terminal, run `sh update.sh` |

Both tools look for Google Platform Tools automatically. If prompted, review [Google’s terms](https://developer.android.com/studio/terms). To accept and download, type `Y` in the computer window and press **Enter** (**Return** on Mac). Unlock the R9 and tap **Allow** if it asks about USB debugging.

[Prerelease notes and checksums](https://github.com/sgorman71/r9/releases/tag/v0.4-kit.4) · The RGB installation scripts have been tested with simulated devices only. The manual installation worked on one R9.

Kit 4 adds a four-second idle delay to keep brief track gaps from flashing the idle color, alongside solid idle colors and visual pickers. Already installed the RGB kernel? [Update RGB Lab without reflashing](docs/installation-guide.md#update-rgb-lab-only), or [install the Settings shortcut](docs/advanced-installation.md#7-install-and-test-the-apps).

### After installation

1. **Verify the knob.** Open RGB Lab and tap **Verify → Test pink**. Confirm only if the knob turns pink and the strip stays unchanged.
2. **Follow your player.** Start a track with artwork. In **Now Playing**, enable notification access if you accept Android’s broad permission. Check the cover, select **Knob**, **Strip** or **Both**, then tap **Auto off** to turn it on. Switch albums to test it.

## Optional FiiO app updates

After installing the November 5, 2024 Android 12 beta, run [Post Android 12 Beta Fixes](Post%20Android%2012%20Beta%20Fixes/README.md) whenever you want to check for app updates. It runs on demand, independently of RGB Lab, and never flashes firmware. Use the current repository ZIP above. The older Kit 2 updater only knows Music 3.3.6.

- **3 — Music only.** Check FiiO’s English and Chinese listings for the newest recognized M/R/S player release. Review the result, then type `INSTALL` to proceed or press Enter to cancel.
- **2 — Cast only** offers Cast 1.9.0 from R9 firmware 1.0.6. **4** combines that version with the live Music check.
- **1 — Equalizer only.** Google Play Protect initially blocked Equalizer 2.0 on our test R9. After we chose **Install anyway**, a later scan reported no harmful apps. The reason for the warning remains unknown. Review [the options and risks](Post%20Android%2012%20Beta%20Fixes/README.md#equalizer-and-play-protect) before typing `INSTALL EQ`. The combined update excludes Equalizer and Market.
- **5 — FiiO Market only.** [Review the Market warning and permissions](Post%20Android%2012%20Beta%20Fixes/README.md#fiio-market-and-play-protect) before typing `INSTALL MARKET`. This optional update comes from JM21 firmware 1.1.5. It appears as **Applications** on the R9. Play Protect initially flagged it on our device.

### Volume display mode

Choose **6** in the [same updater](Post%20Android%2012%20Beta%20Fixes/README.md#volume-display-mode) to see the current panel and select the standard dial, side slider or hidden full-screen dial. The choice saves immediately and takes effect the next time the panel opens. Run option 6 again to switch back. No APK, firmware flash or reboot is needed.

## Common questions

**Which players work?** We confirmed Symfonium on the Android 12 beta. Earlier Android 10 testing also covered Apple Music. Other players depend on the artwork they share through Android’s media session or playback notification.

**Do I need to share notifications?** Only for live playback matching. Manual colors and local artwork work without that grant. RGB Lab has no Internet permission and keeps no listening history. See [privacy and background operation](app/README.md#privacy-and-limits).

**Can I still use FiiO’s controls?** Yes. The last command wins. If you choose a factory color, it stays until another command arrives. Turn Auto off to keep a track change from replacing it.

**Will the LEDs look exactly like the preview?** Colors can differ between the screen and the hardware. For example, a lime swatch looked yellow on our test R9. Use **Lab** to compare the two lights and **Settings** to fine-tune artwork colors.

**Does Auto survive a restart?** RGB Lab remembers verification for a matching build and slot when Android exposes both. Automatic recovery worked on Android 10 and still needs a full reboot test on Android 12. See [background recovery](app/README.md#background-recovery) before changing kernels.

## For developers

The [developer guide](docs/developer-guide.md) covers builds, tests, lighting commands, image hashes and hardware observations. See the [architecture](docs/architecture.md) for how playback events become LED updates and the [migration log](docs/hardware-findings.md) for the Android 12 trial.
