# RGB Lab 0.5.0

RGB Lab reads Android media sessions and drives the R9's two LED controls from an ordinary app account. It needs the dynamic RGB driver for custom colors. It has no Internet permission and uses no ADB process or root helper. It does not modify firmware or FiiO's saved preferences.

## Now Playing

1. Start a track with cover art. In **Now Playing**, choose **Enable notification access** and open Android settings. This optional grant lets Android send the app notifications from across the device. Only enable it if you accept that scope. Manual lighting still works without access.
2. Return to the app. Check the player, cover and track. A **Media session** label indicates embedded artwork. **Media notification** means the app used the matched playback notification's bitmap. Both sources depend on what the player publishes.
3. Verify the knob as described below. Choose **Knob**, **Strip** or **Both**. Tap the color beneath each zone to assign Dominant, Vibrant, Secondary or Opposite. Default roles are Vibrant for the knob and Dominant for the strip. Dark covers can yield a nearly black dominant color.
4. **Apply now** sends the selected colors once. **Auto off** enables automatic lighting and applies the current artwork if available. Role and zone edits take effect on the next qualifying playback event or explicit Apply. **Auto on** turns automation off.
5. When enabled, automation can run outside the activity. By default, pause, missing artwork or loss of access leaves the last color in place. Optional Idle Mode replaces that hold on pause or stop. Turning Auto off does not revoke Android access. To revoke it, disable RGB Lab in Android's Notification access settings. The service clears its playback state on disconnection. After reconnection check Auto again.

## Idle Mode

In **Settings → Idle Mode**, enable the volume knob and strip independently. Idle requires Auto, notification access and RGB verification. Each light holds its own **Solid color**. Tap its colored swatch to open a hue/saturation wheel, color value slider, quick color presets and six-digit hex input. The picker only previews changes; **Apply** saves the color and updates idle output, while **Cancel** leaves the saved color and lights unchanged. Invalid hex input stays open for correction. An unchecked light receives no idle commands, regardless of the Now Playing zone selection.

Each **Idle brightness** slider controls a separate hardware level. Leave it at 100% for the previous behavior. A lower percentage scales that light’s saved FiiO maximum, rounded to a whole step with a minimum of 1. For example, 25% of 15 gives 4. The color picker changes RGB values. Moving only the brightness slider leaves those values untouched.

On the November 2024 Android 12 beta, FiiO Settings uses `led_brightness` for the knob and `led_2_brightness` for the strip under `/sys/devices/platform/leds_common_module`. RGB Lab reads `persist.fiio.led_max_brightness` and `persist.fiio.the_second_led_max_brightness` without modifying them. If a saved level is unavailable or outside 1–100, dimming is skipped. On playback, even without artwork, or when leaving idle, the app restores each dimmed zone’s latest valid saved level, falling back to the level read before dimming. A failed restore is flagged in Diagnostics. Other writers can override these levels. If the process is killed while dimmed, reapply brightness in FiiO Settings. The nodes are write-only on the inspected R9. Physical dimming and hue retention still need visual confirmation.

Settings are saved privately and edits apply immediately once idle colors are active. Edits during the initial grace period wait for that period to finish. Previous idle sweep settings are ignored; each light uses its saved solid color, or blue (`#0044FF`) if unchanged. Idle animation, palette and speed controls have been removed.

Idle starts after four uninterrupted seconds with no media session reporting playback, including pause, stop and startup without playback. Brief gaps between tracks hold the previous colors. Resuming playback cancels the pending idle change immediately; repeated no-playback events do not restart the delay. A playing session takes priority even when its artwork is missing; the missing-artwork setting applies then. Playback resumes normal artwork control for its selected zones; other zones hold their last color. Turning Auto off, losing notification access or clearing verification stops idle output. Manual output suspends idle until playback changes, Auto is re-enabled or idle settings are edited. Each enabled light receives its solid color once per idle entry or color change, with no recurring animation frames or color reassertion.

## Background recovery

Auto can resume after a restart when notification access remains enabled and the saved verification matches the build and boot slot. If the app cannot read the slot, verification lasts only for this boot or, without a boot count, this process. **Before replacing a kernel on the same build and slot**, choose **Forget verification & stop Auto** and repeat the pink test after installation. The app cannot detect that replacement.

Settings shows listener status and verification scope. Optional **Foreground monitoring** adds an ongoing notification while Auto runs. **Battery optimization** opens Android settings for you to decide. Neither guarantees uninterrupted operation. After a force-stop, reopen RGB Lab. The manifest requests RECEIVE_BOOT_COMPLETED and FOREGROUND_SERVICE. Notification access is a separate system grant.

## Artwork tuning

**Enhanced** filters near-black and low-saturation colors by default and retains a fallback for neutral covers. Secondary picks a contrasting cluster when available. Adjust saturation and the minimum value (default 20%) before separate RGB gains for each zone. Gains can lower the final output below the minimum. **Original** bypasses enhancement. Use **Apply now** to send a preview immediately. These adjustments leave manual colors and local artwork alone.

Enable **Fallback after 2 seconds** to send a chosen color when a playing track has no cover. The default fallback color is orange (`#FF8000`). Leave the option off to hold the previous color.

## Privacy and limits

Android grants broad notification visibility. RGB Lab filters by the current playing package and media session token before using a notification title and bitmap for fallback. Artwork and track information stay in memory. The app keeps no listening history. Zone, color mapping, fade and manually saved color preferences stay in private app storage. Auto, verification scope and tuning settings also persist locally. Symfonium playback was verified on one modified R9 running the November 2024 Android 12 beta.

## Manual controls

1. Tap **Verify → Test pink**. Confirm only if the knob turns pink. The test changes only the knob. Check the verification scope in Settings before relying on automatic recovery. On stock firmware the test may trigger Rainbow. Factory presets work without confirmation.
2. Choose **Knob**, **Strip** or **Both**. Switching zones or tabs cancels pending manual output and sends no new color.
3. **Colors** supports dragging the hue/saturation wheel and the Level and RGB sliders. Scroll for hex input, Apply and factory presets. Level changes RGB value, leaving the hardware brightness setting alone. The preview shows the requested color. LED color readback is unavailable.
4. Tap **Instant** to set a fade of 0–5 seconds. Swatches, Apply and artwork use the selected duration. Drags, tests and factory presets use direct updates. Fades use the last color sent by the app for each zone. The first write to an unknown zone is immediate. External changes may leave the starting estimate stale.
5. **Now Playing → Manual artwork & saved pairs → Choose local artwork** opens the Android document picker for a local image. Choose **Both** to send two different colors. Tap the knob or strip preview to assign a palette color, the Colors preview or the other zone's color. Apply sends only to the selected zones. Selecting a file never writes to the lights.
6. **Save color** and **Save pair** share a list of up to 12 unique entries, newest first. Saving a thirteenth evicts the oldest. Loading an entry only previews it. Zone, fade, last preview and favorites are stored privately on the R9. Artwork and file locations are not saved.
7. **Lab** provides eight-second visual checks for hue, grayscale, individual channels, near-black levels, white balance and the lime/warm-white mismatch. These are visual tests, without automatic correction. **Stop** cancels pending frames and holds the last sent color. An in-progress hardware write can finish. Open Diagnostics to inspect build and file access.

The app does not poll playback or restore colors on exit. Idle colors are sent once. Lab calibration sequences pause 50 ms after each frame (up to 20 updates per second, fewer when hardware writes take time). Manual sweeps stop when the activity pauses. FiiO may overwrite any command. RGB Lab does not continually reassert the artwork color.

Released firmware support is limited to the R9 build IDs listed in [firmware compatibility](../docs/firmware-compatibility.md) for Android 10 1.0.6 and the November 2024 Android 12 beta. The separate offline candidate path below requires an additional exact system marker. A matching ID does not prove the RGB kernel is installed. For the release target see the [Android 12 installation guide](../docs/installation-guide.md).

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

The test mode checks recovery, tuning, media event handling, color selection, idle eligibility, independent solid colors, one-shot idle output, independent hardware brightness, cancellation during brightness reads, restoration, idle delay and duplicate-event handling, picker color state and invalid input, Lab timing, cancellation and writes against temporary files and compiles Android sources with warnings treated as errors. A full build also packages the app, verifies the APK signature and alignment, checks for requested permissions and writes `app/build/rgb-lab.apk`. The script never installs anything.

On first full build the script creates a local development signing key and a random password file in LAB_KEYS. Keep this directory private and reuse it for updates to the same installation. Do not distribute those files. The APK is for development testing.

## Android 14 offline candidate

The production manifest remains unchanged. `bash scripts/build-lab.sh --candidate` generates a separate manifest with Android 14 specialUse foreground monitoring and its normal type-specific permission, then writes `app/build/rgb-lab-candidate.apk`. `--candidate --test` checks compilation and manifest generation without signing. The candidate still has no Internet permission. ZIP timestamps are normalized before alignment/signing for reproducibility with the same key and pinned tools.

Use a separately approved private candidate LAB_KEYS directory outside Git. The current candidate key differs from the Android 12 release key; its APK cannot update that installation in place. Never solve this by clearing app data, uninstalling or wiping without separate device approval. No key is included in the ROM bundle. See [candidate integration and signing limits](../docs/android-14-fiio-candidate.md) for the policy and packaging evidence.

The additional compatibility path requires FiiO R9, exact build `r9-a14-candidate.2` and its exact read-only system marker. It does not allow generic GSIs and does not prove an RGB kernel is installed. The ROM binds LED permissions to this package and its candidate signer. Hardware verification and background recovery on Android 14 remain untested; ordinary Android 10/12 paths retain their existing checks.

## Acceptance check

After installation, disconnect the USB data cable. Verify pink on the knob alone, turquoise on the strip alone, lavender on both and then a factory preset. Confirm the unselected zone stays unchanged at each single-zone step. Record the build ID, physical observations and any errors. See [hardware findings](../docs/hardware-findings.md).


For live playback, test two players separately, a paused player alongside a playing one, different covers while the app is in the background, screen-off behavior and revocation of notification access. Player support depends on usable metadata. A successful write is not physical LED readback.
