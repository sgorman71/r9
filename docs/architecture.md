# Lighting architecture

Both zones use the same UM800x color routine with separate state. FiiO Settings selects factory modes. [RGB Lab](../app/README.md) selects one or both zones for manual input. Local album cover import is optional. Now Playing follows Android media sessions.

## Encoder contract

The [developer guide interface table](developer-guide.md#lighting-interface) identifies both sysfs files. Write one decimal integer per command. For custom colors, validate each component as an integer in the inclusive range 0–255. Set the high byte to 1 and pack red, green and blue in descending byte order.

| Meaning | Encoded hex | Decimal text |
| --- | --- | --- |
| Factory red | 0x00000000 | 0 |
| Factory Rainbow | 0x00000008 | 8 |
| Custom black | 0x01000000 | 16777216 |
| Custom #123456 | 0x01123456 | 17970262 |
| Custom white | 0x01FFFFFF | 33554431 |

Only the dynamic driver understands the tag. The OS version alone cannot identify that driver. RGB Lab checks the model and build, then asks the user to visually confirm a pink knob test before allowing general RGB writes. Standard presets remain available without that test.

## Driver and simulation

Each implementation ([Android 10](../kernel/android-10/rgb.s), [Android 12](../kernel/android-12/rgb.s)) routes tagged values around the preset lookup. Untagged values retain the original signed input check and Rainbow fallback. Only indices 0–7 access the stock table. The hardware routine sends a start packet followed by red, green and blue, preserving 80, 30 and 30 delay calls between transfers.

The [shared simulator](../tests/simulator.py) decodes the actual image, models the color path and checks send arguments and wait counts. Its mocked calls invalidate scratch registers used by this path. The simulator does not establish timing, electrical behavior or performance.

## Ownership

Last writer wins. In Auto mode, a track change triggers a write only for enabled zones. A subsequent FiiO command may override it. Disabling automation stops future writes. Investigate actual conflicts before adding background behavior.

## RGB Lab 0.2

[Wheel](../app/src/Wheel.java) maps angle to hue, distance to saturation and the Level slider to HSV value. [Colors](../app/src/Colors.java) interpolates RGB channels, generates calibration samples and encodes saved colors as six hex digits or a knob/strip pair separated by a slash.

Android's document picker grants access to the selected image. The app requests local content and decodes an sRGB preview up to 320 pixels on its longest side off the UI thread. It ignores pixels below half opacity. Dominant is the average of the largest 4-bit-per-channel bin. Vibrant weights chroma by the square root of the bin count. Opposite rotates the dominant hue by 180 degrees, so gray stays gray. The algorithm deliberately allows duplicate colors for monochrome artwork.

[Output](../app/src/Output.java) serializes writes on one worker. A new generation invalidates old frames. Each frame updates only the selected zones, sequentially. A fade starts from the last known app color and uses elapsed time. The worker waits at least 50 ms after a Lab test frame and 100 ms after a manual or artwork frame, skips repeated colors within a sequence and stops a sequence on a reported write failure. Stop cannot undo an in-flight write.


## RGB Lab 0.4 playback

Android binds [Now](../app/src/Now.java) as a notification listener after the user grants access. The listener watches session membership, metadata, playback state and matching media notification changes. It chooses the first playing controller in Android priority order and ignores paused sessions. No package allowlist or polling is needed.

The service checks embedded album art, track art and display icon in order. If unavailable it checks the playing package and session token, plus matching title when available, before loading a notification bitmap. It does not fetch remote artwork. Image scaling and palette analysis run off the UI thread. A 200 ms debounce coalesces callbacks. [Playback](../app/src/Playback.java) invalidates old work on each selection and deduplicates by track and pixel hash. Manual writes suppress automatic updates for the current playback identity. A new track, player switch, resume after pause or explicit re-enable can trigger another write.

The activity and service share one output worker and RGB verification state for the process. Auto is opt-in. Session changes cancel pending automatic frames. Only selected zones receive output. App preferences store zone mappings rather than a track history.

[Startup](../app/src/Startup.java) handles boot and package replacement. [Recovery](../app/src/Recovery.java) checks verification scope and access before resuming Auto. Listener recovery uses bounded retries at delays of 1, 5 and 20 seconds. The optional [Monitor](../app/src/Monitor.java) runs in the foreground during Auto. Android controls process lifetime.

[Tone](../app/src/Tone.java) and [Tuning](../app/src/Tuning.java) support separate artwork outputs for each zone. A delayed fallback is opt-in. Playback changes invalidate stale work.

## Idle lighting

[Idle](../app/src/Idle.java) holds immutable per-zone enable flags and solid colors. Private preferences preserve each zone's enable flag and saved color. Removed sweep, palette and cycle preferences are ignored, so an existing idle-enabled zone now uses its saved solid color (default blue `#0044FF`). Idle remains opt-in.

The Settings picker reuses [Wheel](../app/src/Wheel.java), with preview-only [ColorChoice](../app/src/ColorChoice.java) state independent of manual controls and the other zone. Wheel, brightness, presets and valid hex input update the preview without writes or preference changes. Apply validates hex before saving the zone color and triggering the existing idle update; Cancel discards the draft. Hue and saturation are retained when brightness reaches black so restoring brightness restores the selected hue.

[Now](../app/src/Now.java) enters idle only when Auto, verification and notification access are available and no session has been playing for three uninterrupted seconds. A one-shot Handler callback uses a monotonic [Idle.Delay](../app/src/Idle.java) deadline; duplicate no-playback events do not postpone it. Track gaps hold the previous color, and resumed playback cancels the callback. Duplicate events preserve the completed idle state without another write. Playback transitions, manual output, Auto off and disconnection cancel pending idle output through the shared generation. Manual output suppresses idle for that playback identity. Explicit idle edits or Auto re-enable clear that suppression. Edits to active idle colors apply immediately; edits during the grace period preserve its original deadline. Auto re-enable and recovery without playback begin a new grace period. A playing session without artwork uses the existing artwork fallback policy.

[Output](../app/src/Output.java) sends each enabled zone's solid color once on its existing worker, with no recurring idle frames. Both zones retain independent colors; disabled zones receive no idle writes. Failure stops the request. A cancelled in-flight write can finish. Playback resumes writing only its configured zones, leaving other zones at their last color. Host tests cover eligibility, independent colors, one-shot writes, cancellation, replacement and failure. Lab calibration sweeps retain their existing finite animation and timing. The former idle sweeps were removed after a [CPU trial](hardware-findings.md#idle-sweep-cpu-trial) found substantial kernel CPU use with both zones sweeping. The replacement's physical output and CPU use have not yet been measured on hardware.
