# R9 Android 12 beta RGB port

**Unofficial FiiO beta modification.** One R9 booted the image and passed the artwork lighting test. Rollback remains untested. Read the [installation guide](../../docs/installation-guide.md) before making changes. The output is an unofficial boot partition image for one specific build. It cannot upgrade an Android 10 installation to Android 12.

## Reproduce the build

Use macOS with Apple Command Line Tools, Python 3 and gzip. The reference environment used Apple clang 21.0.0, Python 3.14.3 and zlib 1.2.12. No third-party Python dependencies are needed.

Supply the unmodified 64 MiB boot partition image extracted from the R9 Android 12 beta OTA dated November 5, 2024, build `eng.FiiO.20241105.121144`, kernel `4.19.157-perf`. See the installation guide appendix for extraction. Place this image at `inbox/a12-stock-boot.img` in the repository. Keep both images out of Git.

From the repository root, with a fresh output path, run

```sh
python3 -B kernel/android-12/build.py inbox/a12-stock-boot.img inbox/a12-rgb-test.img
python3 -B tests/test-rgb-android-12.py inbox/a12-stock-boot.img inbox/a12-rgb-test.img
```

For an additional cross-version check append `--reject inbox/stock-boot.img` to the test command when the stock Android 10 image is available. The Android 10 test runner accepts the reciprocal option.

| Image | SHA-256 |
| --- | --- |
| Stock | `c8a914959bdaca2b58a8a18391e733c94f7deebde5f5fb770d23e8608a213411` |
| Tested RGB image | `980b74e08bbb486b889b4d83f027fd591f9485b6cdec71130975ebb06ffa176d` |

The builder checks the exact stock hash, palette, original instruction range, boot header and embedded Android Verified Boot (AVB) descriptor. It refuses to overwrite existing files or move the next image component. Compression can differ between toolchains. Investigate any reference hash mismatch.

## Driver review

The [assembly](rgb.s) uses the [same command encoding](../../docs/architecture.md) as Android 10. All offsets below are for this beta's decompressed kernel. They are not file offsets in the ZIP.

- The command selector is in w1. The color path uses w21 for the input. The branch at `0xdab934` routes only the exact 01 high byte to custom color preparation. Other values follow the stock signed comparison.
- The replacement interval is `[0xdaba28, 0xdabaa8)`. Only indices 0–7 can reach the palette at `0x1a4d7b0`. The original final send and epilogue remain in place.
- The simulator checks the send target at `0xdabb0c`, the delay target at `0x1094c1c`, packet order, arguments and wait counts. It does not execute kernel instructions on a device.
- The embedded metadata starts at byte 17178624. The builder recomputes the boot header ID and embedded boot digest. It does not sign the image or update external verification metadata.

The five test groups cover exact reproduction and unchanged regions, invalid inputs, damaged metadata, legacy commands and 2,057 tagged color cases. See [firmware compatibility](../../docs/firmware-compatibility.md) and [recovery limits](../../docs/recovery.md) before considering any hardware trial.
