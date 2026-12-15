# RGB Lab 0.2

A foreground lighting diagnostic for the FiiO R9. The app requests no Android permissions and uses no ADB process, root helper, network or background service. It writes decimal commands directly to the two existing sysfs files from an ordinary app account. The app does not modify firmware or FiiO's saved preferences.

## Try it

1. Tap **Verify → Test pink**. Confirm only if the knob turns pink. The test changes only the knob. It runs once per activity because a stock kernel can have the same Android build ID. On stock firmware the test may trigger Rainbow. Factory presets work without confirmation.
2. Choose **Knob**, **Strip** or **Both**. Switching zones or tabs cancels pending output and sends no new color.
3. **Colors** supports dragging the hue/saturation wheel and the Level and RGB sliders. Scroll for hex input, Apply and factory presets. Level changes RGB value, leaving the hardware brightness setting alone. The preview shows the requested color. LED color readback is unavailable.
4. Tap **Instant** to set a fade of 0–5 seconds. Swatches, Apply and artwork use the selected duration. Drags, tests and factory presets use direct updates. Fades use the last color sent by the app for each zone. The first write to an unknown zone is immediate. External changes may leave the starting estimate stale.
5. **Artwork** opens the Android document picker for a local image. Choose **Both** to send two different colors. Tap the knob or strip preview to assign a palette color, the Colors preview or the other zone's color. Apply sends only to the selected zones. Selecting a file never writes to the lights.
6. **Save color** and **Save pair** share a list of up to 12 unique entries, newest first. Saving a thirteenth evicts the oldest. Loading an entry only previews it. Zone, fade, last preview and favorites are stored privately on the R9. Artwork and file locations are not saved.
7. **Lab** provides eight-second visual checks for hue, grayscale, individual channels, near-black levels, white balance and the lime/warm-white mismatch. These are visual tests, without automatic correction. **Stop** cancels pending frames and holds the last sent color. An in-progress hardware write can finish. Open Diagnostics to inspect build and file access.

The app does not poll or restore colors on exit. It stops sending when paused. FiiO may overwrite any command. Symfonium playback monitoring is outside this version.

Only the R9 build IDs listed in [firmware compatibility](../docs/firmware-compatibility.md) for Android 10 1.0.6 and the November 2024 Android 12 beta are allowed. A matching ID does not prove the RGB kernel is installed. Android 12 operation is unverified.

## Build on macOS

Use Temurin JDK 17.0.21.1+2, Android SDK Platform 35 revision 2 and Android Build Tools 35.0.0. Also needed are the system bash, zip, openssl and shasum. No Gradle or third-party libraries are used. From the repository root, supply absolute paths for your local tools.

```sh
export JAVA_HOME=/path/to/jdk/Contents/Home
export ANDROID_JAR=/path/to/sdk/platforms/android-35/android.jar
export BUILD_TOOLS=/path/to/sdk/build-tools/35.0.0
export LAB_KEYS=/private/path/outside/the/repository/rgb-lab-signing
bash scripts/build-lab.sh --test
bash scripts/build-lab.sh
```

The test mode runs host tests against temporary files and compiles Android sources with warnings treated as errors. A full build also packages the app, verifies the APK signature and alignment, checks for requested permissions and writes `app/build/rgb-lab.apk`. The script never installs anything.

On first full build the script creates a local development signing key and a random password file in LAB_KEYS. Keep this directory private and reuse it for updates to the same installation. Do not distribute those files. The APK is for development testing.

## Acceptance check

After installation, disconnect the USB data cable. Verify pink on the knob alone, turquoise on the strip alone, lavender on both and then a factory preset. Confirm the unselected zone stays unchanged at each single-zone step. Record the build ID, physical observations and any errors. See [hardware findings](../docs/hardware-findings.md).
