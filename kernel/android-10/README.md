# Android 10 RGB builder

Target only FiiO R9 1.0.6, build `eng.FiiO.20260625.025021`. This experiment ran on one R9. The output is an unofficial boot partition image. Never submit it to the local firmware updater. Read the [recovery limits](../../docs/recovery.md) before planning device tests.

## Build and verify

Run from the repository root on macOS with Apple Command Line Tools, Python 3 and gzip. The reference build used Python 3.14.3, zlib 1.2.12 and Apple clang 21.0.0 with `xcrun llvm-objdump`. No additional Python packages are needed.

1. Supply the unmodified boot partition image extracted from the full 1.0.6 OTA separately. Extraction is outside this tool. A ZIP, payload.bin, earlier experimental image or different build will fail the hash check.
2. Create the ignored `inbox/` directory and put the input at `inbox/stock-boot.img`. Confirm its SHA-256 against the stock value below.
3. Run these commands. Choose a fresh output path on subsequent runs and pass the same path to the test runner.

```sh
python3 -B kernel/android-10/build.py inbox/stock-boot.img inbox/rgb-test.img
python3 -B tests/test-rgb.py inbox/stock-boot.img inbox/rgb-test.img
```

The builder refuses to overwrite files. The second command explicitly runs the four test groups, including 2,057 simulated RGB cases. It rebuilds from stock and checks the exact reference hash. Compression can vary with toolchain versions. Investigate any mismatch before device work.

## Reference hashes

    acfb0165873de7ccd66fca055aed90c247d8b12d68b48e14d58c727e38dc12f0  stock-boot.img
    29130624f8d666de8632bc0a8bae2d4a97814dd1f24c9f9372f71e88f56c7a7f  rgb-test.img

## Color interface

Use the existing led_color (knob) and led_2_color (strip) controls under /sys/devices/platform/leds_common_module. Encode a 24-bit RGB color as the decimal text representation of 0x01000000 | (red << 16) | (green << 8) | blue, with each channel between 0 and 255. The high byte 01 is a tag, not alpha. For example, 0x01123456 is decimal 17970262. Tagged black is 16777216. Plain 0 still means red.

The modification uses only the exact 01 tag. Factory values 0 through 7 retain red, blue, cyan, purple, yellow, white, green and orange/gold. Value 8 remains Rainbow. The original negative-input path and fallback for other untagged values are preserved. This replaces the prior pink palette experiment. It adds no UI or service. An accepted driver command can be superseded by a later FiiO command. No polling or automatic reassertion is included.

## Audit scope

The input is pinned because all addresses are specific to this build. Two locations change in the decompressed kernel, the entry instruction at 0xd7a964 and the interval [0xd7aa64, 0xd7aae4). The original palette at 0x16b9228 stays intact. The routine keeps the existing send function and delay arguments. The builder recalculates the boot header ID and embedded hash descriptor. That does not update external verification metadata or guarantee boot acceptance.

Tests interpret the color dispatch instructions from the decompressed image. They mock the hardware calls, check the arguments and delay counts, and compare legacy behavior with stock. They do not run kernel code, measure physical output, test both physical channels, or establish ordinary Android app access. Verify boot, Equalizer, both independent lights, presets, brightness, Rhythm and return to the stock slot separately before considering wider use. Avoid rapid writes until real latency is characterized.
