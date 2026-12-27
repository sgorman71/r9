# RGB Lab for the FiiO R9

Match the volume knob and light strip to the album playing on your R9. Give each light a different color, let just one follow the artwork, or save a favorite pair for everyday listening.

**[Installation guide](docs/installation-guide.md)** · [App controls](app/README.md) · [Compatibility](docs/firmware-compatibility.md) · [Developer guide](docs/developer-guide.md)

> **Use at your own risk.** This unofficial build targets only FiiO’s **November 2024 Android 12 beta** for the R9. Custom colors require flashing a modified boot image on an unlocked device. You could lose data or brick the R9. Read the [recovery limits](docs/recovery.md) before you start. Returning to Android 10 after migration remains untested.

**Android 14 hardware trial** — The [offline audio edit and physical results](docs/android-14-handoff.md#physical-audio-binding-trial) cover primary audio initialization and the remaining reboot.

**Android 14 development** — Start with the [M6 Mac audit and release handoff](docs/android-14-handoff.md). See the [ROM roadmap](docs/android-14-roadmap.md), [test results](Android%2014%20port/README.md) and [M1 Mac lab guide](docs/android-14-m1-mac.md). The [integrated offline candidate](docs/android-14-fiio-candidate.md#integrated-offline-candidate) is development-only. The [offline M6 review](docs/android-14-handoff.md#m6-offline-review) documents the candidate.2 RGB fix, layout checker and outstanding recovery risks. The [development AVB chain](docs/android-14-avb-review.md#offline-replay) is verified only against offline inputs. No Android 14 build is available for installation. The [offline installation rehearsal](docs/android-14-handoff.md#offline-installation-rehearsal) verified simulated A and B payloads. Safe publication of the shared partition map remains open.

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

Choose the download for your task. Extract ZIP files into a new folder and keep their contents together.

| Goal | Download | Instructions |
|---|---|---|
| Add artwork lighting to the R9 | [RGB installation kit (32 MB)](https://github.com/sgorman71/r9/releases/download/v0.4-kit.4/r9-a12-kit.zip) | [Check compatibility before flashing](docs/installation-guide.md) |
| Update RGB Lab on an R9 with RGB already installed | [RGB Lab APK](https://github.com/sgorman71/r9/releases/download/v0.4-kit.4/rgb-lab.apk) | [Update the app without reflashing](docs/installation-guide.md#update-rgb-lab-only) |
| Update FiiO apps on the supported Android 12 beta | [App updater](https://github.com/sgorman71/r9/releases/download/v0.4-kit.2/r9-app-updater.zip) | [Set up Python and choose apps](Post%20Android%2012%20Beta%20Fixes/README.md) |

### Which file do I open?

Open **scripts** inside the RGB kit, or **Post Android 12 Beta Fixes** for the app updater. When the guide asks you to start, use the file for your computer.

| Computer | RGB installation | FiiO app updates |
|---|---|---|
| **Mac** | Double-click **install.command** | Double-click **update.command** |
| **Windows** | Double-click **install.bat** (requires Git Bash) | Double-click **update.bat** |
| **Linux** | In a terminal, run `bash install.sh` | In a terminal, run `sh update.sh` |

Both tools look for Google Platform Tools automatically. If prompted, review [Google’s terms](https://developer.android.com/studio/terms). To accept and download, type `Y` in the computer window and press **Enter** (**Return** on Mac). Unlock the R9 and tap **Allow** if it asks about USB debugging.

[Prerelease notes and checksums](https://github.com/sgorman71/r9/releases/tag/v0.4-kit.4) · The RGB installation scripts have been tested with simulated devices only. The manual installation worked on one R9.

Kit 4 adds a four-second idle delay to keep brief track gaps from flashing the idle color, alongside solid idle colors and visual pickers. The separate FiiO app updater remains at kit 2. Already installed the RGB kernel? [Update RGB Lab without reflashing](docs/installation-guide.md#update-rgb-lab-only), or [install the Settings shortcut](docs/advanced-installation.md#7-install-and-test-the-apps).

### After installation

1. **Verify the knob.** Open RGB Lab and tap **Verify → Test pink**. Confirm only if the knob turns pink and the strip stays unchanged.
2. **Follow your player.** Start a track with artwork. In **Now Playing**, enable notification access if you accept Android’s broad permission. Check the cover, select **Knob**, **Strip** or **Both**, then tap **Auto off** to turn it on. Switch albums to test it.

## Optional FiiO app updates

[Post Android 12 Beta Fixes](Post%20Android%2012%20Beta%20Fixes/README.md) offers a separate experimental updater for Equalizer, FiiO Cast and optional FiiO Music. It works independently of RGB Lab and never flashes firmware. Cast and Music installed on one R9. **Google Play Protect blocked Equalizer 2.0 as potentially harmful.** We recommend keeping your current Equalizer. The combined update excludes it.

## Common questions

**Which players work?** We confirmed Symfonium on the Android 12 beta. Earlier Android 10 testing also covered Apple Music. Other players depend on the artwork they share through Android’s media session or playback notification.

**Do I need to share notifications?** Only for live playback matching. Manual colors and local artwork work without that grant. RGB Lab has no Internet permission and keeps no listening history. See [privacy and background operation](app/README.md#privacy-and-limits).

**Can I still use FiiO’s controls?** Yes. The last command wins. If you choose a factory color, it stays until another command arrives. Turn Auto off to keep a track change from replacing it.

**Will the LEDs look exactly like the preview?** Colors can differ between the screen and the hardware. For example, a lime swatch looked yellow on our test R9. Use **Lab** to compare the two lights and **Settings** to fine-tune artwork colors.

**Does Auto survive a restart?** RGB Lab remembers verification for a matching build and slot when Android exposes both. Automatic recovery worked on Android 10 and still needs a full reboot test on Android 12. See [background recovery](app/README.md#background-recovery) before changing kernels.

## For developers

The [developer guide](docs/developer-guide.md) covers builds, tests, lighting commands, image hashes and hardware observations. See the [architecture](docs/architecture.md) for how playback events become LED updates and the [migration log](docs/hardware-findings.md) for the Android 12 trial.
