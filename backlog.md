# R9 development backlog

[README.md](README.md) records current evidence. Check an item only after its acceptance criteria have been met. Keep offline results separate from hardware results.

## Android 14 port

**Paused on Android 12 B.** Use the [chapter index](Android%2014%20port/README.md) and [coordinator checklist](Android%2014%20port/00-integration.md). The [milestone map](docs/android-14-roadmap.md) retains earlier inventories, negative controls and guest results. The owner ended the A experiment after silence on PO. No trial authority carries forward.

- [x] Demonstrate Android 14 launcher and enforcing boot on this R9 after the DTBO, scoped audio dependency, ICE checker and XMOS changes. See [boot evidence](Android%2014%20port/02-boot-storage.md).
- [x] Test cellular capability corrections and reach Play sign-in, install and launch once using existing data. Verify the [fourth chain](Android%2014%20port/03-signing-release.md#fourth-trial-manifest) offline.
- [x] Stage the tracked [r17 source changes](Android%2014%20port/01-build.md) and exercise the controller with host doubles.
- [ ] Reconcile the uncommitted UI, linker and controller drafts. Compile one matching r17 platform set and verify the serialized image. Preserve the existing primary and the translated binding.
- [ ] Validate [mute, level, jack and gain](Android%2014%20port/04-audio-controls.md), then [rate, sample integrity and indicators](Android%2014%20port/05-playback.md). The 4.4 mm PO test produced silence.
- [ ] Restore [FiiO services, UI and RGB](Android%2014%20port/06-fiio-experience.md) including gain controls, idle lighting, wallpaper and power-button dream behavior.
- [ ] Resolve [Google crashes, Ethernet and feature gaps](Android%2014%20port/07-google-connectivity.md). Recheck locale, wireless and USB, package dependencies and owner setup separately.
- [ ] Attribute the non-PID-1 abort. Verify repeated encrypted starts, sleep, wake and stability. Establish independent recovery, current readback and backup restoration before another proposal.
- [ ] Complete the [two acceptance decisions](Android%2014%20port/03-signing-release.md#two-separate-deliverables) for the owner's unit and a reusable ZIP, including security, rollback, licensing and update trust.

## Prototype milestones

- [x] Identify both lighting controls and verify presets 0 through 8 on the knob and strip.
- [x] Demonstrate custom pink through a modified palette on both zones.
- [x] Verify bidirectional slot selection with recovery Fastboot and establish a stock 1.0.6 fallback.
- [x] Build, simulate and independently review dynamic RGB for Android 10 firmware 1.0.6.
- [x] Boot the dynamic build and observe four custom color pairs and a factory preset pair.
- [x] Inspect the November 2024 Android 12 beta offline and identify its distinct driver layout.

## P0 — Reproduce and port the driver

- [x] Import the reviewed source, assembly, tests and build documentation from the private prototype. Exclude vendor binaries, device data and credentials. Confirm the clean checkout can rebuild from a separately supplied stock image and reproduce the reference hash with the documented toolchain.
- [x] Run the existing four test groups from a clean checkout. Add build guards for unknown images and ensure the Android 10 patch rejects the Android 12 input.
- [x] Port the tagged RGB behavior to the exact Android 12 beta offline. Independently locate both paths and compare command order, delays, presets, invalid inputs and image layout. Obtain a second review before proposing a hardware test.
- [x] Document the Android 12 migration, accepted timestamp, app database issues and untested rollback limits in the [installation guide](docs/installation-guide.md).
- [ ] Verify Auto after a normal reboot on Android 12.

## P1 — Prove app access and characterize the lights

- [x] Install RGB Lab 0.1 and verify knob control, disconnected strip and combined writes, and factory preset restoration without an elevated helper.
- [x] Test physical RGB Lab access with Android 12 on one R9.
- [ ] Verify error handling on unsupported firmware.
- [x] Add quick swatches, hex input, channel sliders, zone selection and factory preset controls to RGB Lab.
- [x] Add a continuous color picker alongside the quick swatches.
- [x] Add saved colors and pairs, persistent preferences, optional fades, cancellable visual test sequences and manual local artwork import.
- [x] Test color conversion, palette extraction, saved-entry encoding, transition endpoints, cancellation and replacement on the host.
- [ ] Measure grayscale and individual channel ramps, hue transitions, near-black output, white balance and the two observed color mismatches. Test identical colors on both zones before choosing any calibration correction.
- [ ] Test command latency, simultaneous zone changes, brightness, Rhythm, screen transitions, reboots and extended playback. Record any overwrites before considering service changes.

## P1 — Follow Android media sessions

- [x] Verify RGB Lab 0.4 restores Auto after a normal reboot on Android 10 and updates both zones without reopening the activity.
- [ ] Test recovery after an actual low-memory process eviction.

- [x] Verify media-session covers with Symfonium and Apple Music, including track changes and switching away from a paused player.
- [x] Test stale artwork rejection, priority, manual override and duplicate suppression on the host.
- [ ] Exercise notification-only artwork, missing or delayed covers, permission revocation and reconnection on hardware.
- [x] Support knob only, strip only and both, with separate color choices per zone. See [RGB Lab controls](app/README.md).
- [ ] Compare dominant, vibrant and secondary colors on representative covers.
- [ ] Test background playback and track changes with the screen off. Verify a manual FiiO change persists until the next intentional trigger. Avoid polling and automatic reassertion.

## P2 — Prepare for other R9 owners

- [x] Document Android 12 beta as the only release target, prerequisites, backup and recovery limits, and when to stop on unsupported devices.
- [ ] Verify a stock restoration procedure on approved hardware before recommending distribution. Record compatibility by exact build and test outcome.
- [ ] Verify provenance, corresponding source, third-party redistribution rights and privacy for each proposed release. Review the [license exclusions](LICENSE.md) before packaging any component.
