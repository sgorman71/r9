# R9 Android 14 component inventory

M1 compares the November 2024 R9 beta with the Google UQ1A.231205.015 ARM64 GSI. The comparison profile uses the Google system image, including its embedded product and system_ext trees, plus stock vendor. It measures what a generic replacement would lose. The final partition layout remains open.

## Replay offline

Use Linux with Python 3.11 or newer and GNU readelf. The reference run used Python 3.12.14 and Debian binutils 2.44. Reserve 15 GiB for both archives and two output directories. No network connection, root privileges, mounts or device access are needed during replay.

Place the unmodified [FiiO beta](https://fiio-test.fiio.net/R9-A12beta-20241105.zip) and [Google ARM64 AOSP GSI](https://dl.google.com/developers/android/udc/images/gsi/aosp_arm64-exp-UQ1A.231205.015-11084887-e291b838.zip) in the ignored `inbox/` directory. Use the exact filenames in the [input manifest](../scripts/r9-inputs.json). Keep the archives, extracted files and generated reports out of Git.

From the checkout root, use fresh output names for each run.

```sh
python3 -B tests/test-r9-inventory.py
python3 -B scripts/r9-inventory.py inbox inbox/run1
python3 -B scripts/r9-inventory.py inbox inbox/run2
python3 -B tests/test-r9-inventory.py inbox/run1
python3 -B tests/test-r9-inventory.py inbox/run2
cmp inbox/run1/components.jsonl inbox/run2/components.jsonl
cmp inbox/run1/gaps.jsonl inbox/run2/gaps.jsonl
sha256sum inbox/run1/*.jsonl
```

The first test command skips five firmware checks. The full suite also checks the Google image against all 36 [guest runtime hashes](../scripts/audio-guest/runtime.sha256). Each full run checks both archive digests before parsing, verifies OTA operation data and reconstructed partition hashes, and compares all images with the manifest. The stock pins come from the pinned OTA's new partition metadata. The Google system hash comes from the verified ZIP member. A failed run leaves no published output. The reader supports only the pinned full OTA operations and extent-based ext4 layouts.

## Reading the results

- `components.jsonl` contains one record per regular file or symbolic link under system, vendor, product and system_ext, plus a whole-image record for each other stock partition. Paths are sorted within source and partition. The SHA-256 of a link covers its target text. The reader never follows a link or executes an extracted program.
- Each record gives a proposed action and a feature based on the path and partition. Review both before selecting files. The Google rows are comparison evidence. Stock vendor and firmware retention means preserving the baseline for review. No output is approved for flashing or distribution.
- ELF dependencies come from DT_NEEDED. Each provider list contains files with the same basename and architecture. Empty lists indicate missing candidates. `unknown` indicates unavailable or unexamined information. The stock audio reference field carries the 213 direct provider entries from the [research appendix](../Android%2014%20port/README.md#data-appendix).
- SELinux labels come from filesystem xattrs. Init fields collect service declarations, classes and explicit starts, restarts and exec triggers. Paths under system_ext and product account for the two layouts. VINTF instances come from manifest XML, with selected executable associations from the research report. These observations do not establish policy acceptance, service activation or registration.
- `gaps.jsonl` records each unresolved ELF dependency per consumer and profile, stock init targets missing from the comparison, and missing selected service instances. Each entry includes a feature and next test. The candidate scan also asks what would happen if each stock consumer were carried forward. Those hypothetical failures include programs slated for replacement. Counts are review items, not a count of boot failures.

The scan does not unpack nested APKs, compressed APEX packages, boot ramdisks or DSP firmware. It includes flattened APEX trees. It does not resolve dynamic loads, symlink aliases for library names, linker namespaces, symbol versions, init conditions or Android permission grants. Continue with the [M2 checks](android-14-roadmap.md#m2--resolve-platform-blockers) before drawing conclusions about core functionality.

## Findings for M2

The two runs cover 25 stock partitions and the Google system image. The 15,381 records include 8,718 stock and 6,663 Google entries. All 15,360 file and link records have SELinux labels. The other 21 entries describe whole images.

| Area | Static finding | Next isolated check |
| --- | --- | --- |
| FiiO startup | Vendor `init.fiio.common.rc` declares `fiio_init_service` in class main and starts it on `fiio.init.service=1`. The Google image lacks `/system/bin/fiio_init`. | Trace script side effects and required labels before recreating startup. |
| USB audio | The same RC starts `fiio_stop_uac` on `fiio.stop.uac.user=0`. Its `/system/bin/fiio_stop_uac2.sh` is absent. | Model start, stop and mode transitions with simulated nodes. |
| Service discovery | QCC and Sigma Miracast lose their framework providers. Quectel remains on vendor while the Google image lacks the stock clients. | Check client timeout and retry paths and the Quectel extension separately. |
| Vendor libraries | The same 21 consumer/library pairs lack candidates in both profiles. Seventeen are Hexagon DSP references. Both ARM widths of the touch companion lack libhbtpclient.so and libhbtpfrmwk.so. | Inspect DSP exports separately and check whether the touch companion is enabled. |
| Audio and controls | The inventory preserves the stock audio dependency evidence, FiiO apps, ModeSelection and framework file hashes. | Validate the scoped audio translation, signing, privileged grants and routing. A matching library name cannot establish Binder compatibility. |

Both runs from a clean index export produced byte-identical reports. The 503 review items comprise 475 ELF references across profiles, 26 missing init target paths and two missing service instances. The same consumer may appear more than once.

| Report | SHA-256 |
| --- | --- |
| components.jsonl | `9d3900b4c26dbcce03d3147b8a557b9094fb846d5870d8662b81bed547837436` |
| gaps.jsonl | `9778296f5f30c3e594f7ae9ed6d9b85265d74dca6d0def0f8a4c792e272920f8` |
