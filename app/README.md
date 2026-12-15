# RGB Lab 0.1

A foreground lighting diagnostic for the FiiO R9. The app requests no Android permissions and uses no ADB process, root helper, network or background service. It writes decimal commands directly to the two existing sysfs files from an ordinary app account. The app does not modify firmware or FiiO's saved preferences.

## Try it

1. Open RGB Lab. Select **Apply → Test pink**. Confirm only if the knob actually turns pink. Stock firmware can show Rainbow when given the same command. This visual check applies to the current activity and changes the knob even if you had selected another zone.
2. Tap **Knob**, **Strip** or **Both**. Changing the selection by itself sends nothing.
3. Tap a swatch, drag a slider or enter six hex digits and tap **Apply**. The preview changes during a drag. Releasing the slider sends one command. Leading zeros matter.
4. Choose **Factory presets** to send a preset to the selected zones. Orange / gold is preset 7. For Rainbow the preview retains the last static color.
5. Open **Diagnostics** to check the build, writable files and confirmation state. Writes to Both are sequential. Check each result if only one light changes.

The preview represents a requested color. The device has no reliable color readback. FiiO may later change either light. Closing the app stops user control without sending a reset. The app does not poll the lights or listen to Symfonium yet.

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
