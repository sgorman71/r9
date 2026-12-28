# R9 volume panel investigation

The November 5 Android 12 beta includes a hidden third volume panel. It uses a full-screen S15 landscape view. The proposed Android 16-style slider is still in development and the updater does not install it.

## What the stock code does

Settings hides the third row in `activity_volume_screen_display_mode.xml`. The click handler in `VolumeDiaplayModeActivity` writes the following values to `Settings.System.volume_display_mode`. SystemUI reads this setting when showing the dialog.

| Settings label | Stored integer | FiioMultiVolumeDialogImpl method |
| --- | --- | --- |
| Mode 1 | 0 | initDeskVolumeDialog |
| Mode 2 | 1 | initBarDialog |
| Mode 3 (hidden) | 2 | initS15LandVolumeDialog |

The third view receives the media stream maximum and current level. Its change listener sets the media stream volume. On the inspected R9 the reported range was 0–120. This is static evidence for the third view, pending a hardware test.

## Proposed implementation and checks

Keep the existing controller and the first two modes. Target a right-edge panel with a numeric level, a thin horizontal thumb and light and dark themes. At 1080 × 2160 the panel should be 1620 pixels tall with 270 pixels above and below. Preserve zero for silence and all 120 positive levels.

Before testing, confirm the model, build, active slot and idle update state. Pause playback and disconnect listening equipment. Record the original display setting and media level. Test the stock third view first, restore the original setting and verify both readings. For a custom build, also check knob increments, touch limits, touch lock, dismissal, rotation, both existing modes and rollback.

## Distribution constraint

Settings and SystemUI share the same FiiO signer and use privileged shared UIDs. The updater uses ordinary APK replacement. A locally signed rebuild cannot update these packages that way. Keep the existing update choices independent until a reversible installation method is verified.

## Inspected inputs

Build `eng.FiiO.20241105.121144`, slot B, update engine idle. APKs read from the device under `/system_ext/priv-app/` and inspected offline with Apktool 2.12.1 and JADX 1.5.3. The OTA target fingerprint matched the running build. APK hashes below refer to the device copies.

| APK | SHA-256 |
| --- | --- |
| Settings | `c7deaf7cd73f2af5db85485fa804eae1718101f17ad123cab722c7678a39ee68` |
| SystemUI | `ffaa96460d178011bd8582f69a71c17a2b8e76559b384d5727b8a0cdf389b51f` |
