# M4 · First offline Android 14 image

The [builder](../scripts/r9-image.py) produced four raw ext4 images from the November 2024 R9 Android 12 beta vendor image, Google UQ1A.231205.015 ARM64 GSI and [M3 resolution](android-14-resolution.md). These contain proprietary firmware. Keep them in the private inbox. **Do not flash them.** The lab has no device signing keys, trusted vbmeta chain, boot image, super image or update package.

## Measured result

Each partition was built twice in separate fresh directories. Both the raw filesystem and the complete image including its AVB footer matched byte for byte. Each passed read-only e2fsck, full content and metadata readback, and avbtool verification. The sizes below include the SHA-256 hashtree, vbmeta and footer. AVB uses algorithm NONE, zero flags and no FEC. This checks integrity against the recorded hashes without establishing device trust.

| Partition | Ext4 MiB | Expanded bytes | Complete image SHA-256 |
| --- | ---: | ---: | --- |
| system | 1,184 | 1,251,303,424 | `0c5788d616ac5b331dde61ec83012050e31f3a7b07ea0926ba5011d658069f56` |
| system_ext | 1,344 | 1,420,394,496 | `07de5b06e9fcf0c4587dc335e884c3f02c0123f88262268aa3c44a0e3ed6d930` |
| vendor | 672 | 710,205,440 | `95648afc998c3af8233b4732f2079d329a64638174612365714763ea2de97f17` |
| product | 320 | 338,198,528 | `844067638a718bbd4968f9dbd0f42f19c88e6023e54a4174f7ca27f697f16a25` |

The images use 3,720,101,888 of 5,314,772,992 bytes in the [R9 dynamic partition group](../Android%2014%20port/README.md#1-platform-checks). That leaves 1,594,671,104 bytes before any future layout, signing or recovery changes. The rebuilt vendor filesystem expands shared content into separate extents. The system image now has root mount points and links from `/system/product` and `/system/system_ext`. The separate partitions retain all 3,388 selected entries, including the VNDK 31 APEX, 134 ARM and 134 ARM64 libraries and the framework declaration. The [974 reviewed exclusions](android-14-partitions.md#stock-exclusions) remain excluded.

The platform and vendor context files include the M3 fragments. The builder assigns executable modes and labels to the FiiO services and omits stale stock precompiled policy files. Recompiling the CIL extracted from all four images reproduced the M3 policy digest `eb257a8d5d7c707fa375d7353d81015216ad2c03b54d31dc719c22f5ea0df8b0`. Android boot-time compilation, context validation and enforcement remain open.

## Audio and guest evidence

The pinned R9 vendor image identifies the intended backend at build time. The Android 14 ARM64 client has 40 remapped call sites in a private copy under `/system/lib64/r9/`. Only the audioserver init stanza requests that copy via LD_PRELOAD. The generic client and platform Binder libraries retain their original digests. Do not pair this configuration with any other vendor build. Runtime backend detection remains open.

The [service guest](../scripts/service-guest/run.sh) mounted all four images read-only in ARM64 QEMU with networking and passthrough disabled. A loader probe requested the audio utility library and inspected its process maps. The scoped probe loaded only the private client and the control loaded only the standard client. The guest exercised all six FiiO scripts from the mounted images against the [private test endpoints](android-14-partitions.md#guest-evidence). Image checksums matched before and after shutdown.

Separate Binder regressions used the packaged runtime. The generic control reached the wrong volume handler. The verified private variant passed factory discovery, device opening and stream operations against the recording service. The VINTF profiles exercised the packaged XML, stock comparisons, 227 applicable kernel configuration checks and negative controls.

**M5 remains open.** The test kernel booted an isolated initramfs. The probe supplied its library search path and read the preload setting from the image. Android init, production linker namespaces, enforcing SELinux, audioserver, the FiiO HAL and the full framework have yet to run together. The guest reported missing generated linker configuration. Verify these first, then graphics, storage, app startup, audio queues, failure handling and optional vendor dependencies. No audio playback or physical tests occurred.

## Replay

Use the [pinned M3 tools](android-14-partitions.md#replay-on-the-32-gib-host), [M1 inputs](android-14-inventory.md) and [M3 stage](android-14-resolution.md#replay). The replay below uses the private workspace names. Use fresh output paths. Allow 5.5 GiB free before assembly. The builder processes one pair at a time, retains the first pass measurements and keeps only the second image. Filesystem UUIDs, directory hash seeds, timestamps and AVB salts are deterministic. Obtain [Android 14 avbtool.py](https://android.googlesource.com/platform/external/avb/+/refs/tags/android-14.0.0_r1/avbtool.py) as decoded Python source. The builder checks SHA-256 `1f1fddd2764eba76dc659415406062251edcf2eb6b4e83b0f01d0224cd631281` before use.

```bash
set -euo pipefail
umask 077
python3 -B scripts/r9-image.py inbox/run1 inbox/final-a inbox/lab/tools inbox/avbtool.py inbox/m4 >inbox/m4.log 2>&1
python3 -B tests/test-r9-image.py inbox/run1 inbox/final-a inbox/m4 inbox/m2-tools/usr/bin/secilc inbox/avbtool.py
bash scripts/service-guest/run.sh inbox/run1 inbox/final-a inbox/m4 inbox/lab/tools inbox/m4-guest-a image
```

The [image checks](../tests/test-r9-image.py) compare source inventories, policy, labels, partition sizes and replay evidence. Keep `build.json`, `SHA256SUMS`, per-partition first pass JSON and AVB reports with the images. Retain the build log and guest serial logs privately.

For Binder and VINTF regressions, also extract the pinned [libc++-19-dev package](../scripts/audio-guest/packages.sha256) into the same tools directory. The [staging script](../scripts/audio-guest/image.py) checks the runtime hashes and reads the stock comparison inputs. Run from the repository root.

```bash
set -euo pipefail
python3 -B scripts/audio-guest/image.py inbox/run1 inbox/m4 inbox/lab/tools inbox/m4-controls
run=$PWD/scripts/audio-guest/run.sh
cd inbox/m4-controls
export TMPDIR="$PWD"
for profile in baseline control bindings; do
    bash "$run" "$profile" > "$profile.log" 2>&1
done
for profile in gsi stock mixed kernel no-ext missing-hal bad-policy bad-kernel; do
    bash "$run" vintf "$PWD/inputs" "$profile" > "$profile.log" 2>&1
done
```
