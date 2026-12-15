# R9 development backlog

[README.md](README.md) records current evidence. Check an item only after its acceptance criteria have been met. Keep offline results separate from hardware results.

## Completed outside this repository

- [x] Identify both lighting controls and verify presets 0 through 8 on the knob and strip.
- [x] Demonstrate custom pink through a modified palette on both zones.
- [x] Verify bidirectional slot selection with recovery Fastboot and establish a stock 1.0.6 fallback.
- [x] Build, simulate and independently review dynamic RGB for Android 10 firmware 1.0.6.
- [x] Boot the dynamic build and observe four custom color pairs and a factory preset pair.
- [x] Inspect the November 2024 Android 12 beta offline and identify its distinct driver layout.

## P0 — Reproduce and port the driver

- [ ] Import the reviewed source, assembly, tests and build documentation from the private prototype. Exclude vendor binaries, device data and credentials. Confirm the clean checkout can rebuild from a separately supplied stock image and reproduce the reference hash with the documented toolchain.
- [ ] Run the existing four test groups from a clean checkout. Add build guards for unknown images and ensure the Android 10 patch rejects the Android 12 input.
- [ ] Port the tagged RGB behavior to the exact Android 12 beta offline. Independently locate both paths and compare command order, delays, presets, invalid inputs and image layout. Obtain a second review before proposing a hardware test.
- [ ] Document Android 12 migration and recovery constraints. Resolve the older update timestamp, shared data compatibility and availability of a verified fallback before any installation decision.

## P1 — Prove app access and characterize the lights

- [ ] Build a minimal sideloaded diagnostic app. With USB disconnected and no elevated helper, verify independent knob, strip and combined writes, preset restoration and clear errors on unsupported firmware.
- [ ] Build RGB Lab with a color picker, hex input, channel sliders, zone selection and factory preset controls. Retain the user's unselected zone.
- [ ] Measure grayscale and individual channel ramps, hue transitions, near-black output, white balance and the two observed color mismatches. Test identical colors on both zones before choosing any calibration correction.
- [ ] Test command latency, simultaneous zone changes, brightness, Rhythm, screen transitions, reboots and extended playback. Record any overwrites before considering service changes.

## P1 — Match Symfonium artwork

- [ ] Verify artwork availability from the Android media session or notification with user-granted access. Handle missing art, delayed updates and permission revocation.
- [ ] Compare dominant, vibrant and secondary colors on representative covers. Support knob only, strip only and both, with separate color choices per zone.
- [ ] Test background playback and track changes with the screen off. Verify a manual FiiO change persists until the next intentional trigger. Avoid polling and automatic reassertion.

## P2 — Prepare for other R9 owners

- [ ] Document supported builds, reproducible installation prerequisites, backup and recovery limits, and how to identify unsupported configurations.
- [ ] Verify a stock restoration procedure on approved hardware before recommending distribution. Record compatibility by exact build and test outcome.
- [ ] Review source licensing, third-party redistribution rights and privacy before any public release. Keep the repository private until explicitly approved.
