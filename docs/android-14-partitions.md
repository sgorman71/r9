# M3 partition rebuild and ARM64 service tests

The [M3 resolution](android-14-resolution.md) supplies the ownership decisions and service replacements. Both filesystems and the guest are private lab artifacts. The [M4 image report](android-14-image.md) covers subsequent assembly and the remaining integration gaps.

## Filesystem evidence

| Unsigned ext4 | Capacity | Free bytes | SHA-256 for this run |
| --- | ---: | ---: | --- |
| product | 320 MiB | 32,849,920 | `054f188f9ce7f3c37462d07c143f11ef13c6c12bfafc267f4325a242e48deb76` |
| system_ext | 1,344 MiB | 135,892,992 | `efe96654dd131eb44edd6881fc44f090e0cc5560fd5caca1ddb04de6ff657d6b` |

The [builder](../scripts/r9-partitions.py) uses new 4 KiB ext4 filesystems. The selected sizes leave room for filesystem overhead and growth. Both passed read-only e2fsck. Readback matched 3,388 Google entries and four additional policy and mapping files. It also checked directory and file modes, ownership, links and security attributes. The four new files use root ownership, mode 0644 and system_file labels. Final Android context generation remains open. Filesystem UUIDs and timestamps can vary between builds.

The packaged VNDK 31 APEX and the flattened runtime remain present. The guest found 134 ARM and 134 ARM64 libraries. Adding these image sizes to the unchanged Google system and R9 vendor sizes leaves 979,312,640 bytes in the 5,314,772,992-byte group before further changes. This conservative estimate counts the original embedded trees twice. Final system assembly, mount aliases, AVB and group verification remain open. Neither image is ready to flash.

## Stock exclusions

The [review](../scripts/r9-review.py) records one disposition, digest, dependencies, service, link target and potential native consumers and providers per path. Two M1 inventories gave identical reports. All 974 paths stay outside these images. Preserve the originals for follow-up.

| Paths | Disposition |
| ---: | --- |
| 336 | Leave optional connectivity components out pending feature evidence |
| 294 | Discard Android 12 precompiled code from this assembly |
| 138 | Isolate native extensions pending ABI and linker tests |
| 59 | Hold display and trusted service components for integration |
| 40 | Hold audio, Bluetooth and peripheral components, including audiosphere and Bluetooth configuration |
| 31 | Hold Qualcomm components including QCC and performance clients |
| 31 | Exclude platform-specific apps, overlays and framework additions pending compatibility review |
| 23 | Regenerate policy or filesystem metadata |
| 9 | Exclude configuration without a confirmed consumer |
| 8 | Isolate bt_logger, dpmd, perfservice and qccsyshalservice with their init files |
| 3 | Leave stock utilities out |
| 2 | Retain notices with corresponding components |

These are rule-based path categories. The native scan found 215 excluded library paths with matching DT_NEEDED consumers, all on vendor. Each has a same-name vendor candidate for the same architecture. No Google consumer matched. Names alone cannot establish symbol or namespace compatibility. Dynamic loading, Java dependencies, service discovery and proprietary app behavior need separate checks. Keep the three JNI links with their excluded IMS and systemhelper packages.

## Guest evidence

Two fresh ARM64 QEMU boots passed the six scripts using the rebuilt partitions read-only. QEMU used TCG, no network, no hardware passthrough and a Debian 6.12.117 kernel. The guest loaded Bionic from system_ext. Android sh, cmd, dumpsys, toybox, toolbox, logcat and vendor sh and toolbox were checked against M3 bindings. The [recorder](../scripts/service-guest/recorder.c) provides private Binder endpoints and property and logging sockets. The guest starts the scripts directly as root. Linux Binder transports the actual Android client transactions.

- The two restart scripts each sent the expected action.
- The factory probe rejected a symlink. A regular marker alone caused no package operations before boot completion. After simulated boot the recorder received exactly six uninstall and six clear requests for the expected packages and user. No packages changed.
- The log service received two fixture dumps and a filtered main-buffer record. All three files had mode 0600.
- A synthetic sg1 character node triggered initialization, the nine-second wait and insertion. A duplicate start produced no extra insertion. Removal triggered ejection and cleared aggregate state.

The guest ran without Android init, enforcing Android policy, production property contexts, real framework receivers, package manager, logd or audio HAL. The linker warned about the missing generated linker configuration. The lab supplies library paths explicitly. Verify production namespaces, labels, property triggers, permission checks and service effects in integrated testing. No physical tests were performed.

## Replay on the 32 GiB host

Use a fresh output directory for each build and guest. Allow 4 GiB free beyond the existing inputs and tools. Use the [resolution inputs](android-14-resolution.md#replay) and a local Debian package cache matching the [pins](../scripts/r9-lab.sha256). The host has libLLVM 19, Python 3.11 or later, dpkg-deb and xz. Keep the package cache, extracted tools, images, reports, guest and logs under the ignored inbox. Use a Bash shell with the repository as working directory.

```bash
set -euo pipefail
umask 077
mkdir inbox/lab-tools
while read -r digest path; do
    deb="inbox/cache/${path##*/}"
    printf '%s  %s\n' "$digest" "$deb" | sha256sum -c -
    dpkg-deb -x "$deb" inbox/lab-tools
done < scripts/r9-lab.sha256
python3 -B scripts/r9-partitions.py inbox/run1 inbox/resolved-a inbox/lab-tools inbox/parts > inbox/parts.log 2>&1
python3 -B scripts/r9-review.py inbox/run1 inbox/resolved-a inbox/parts/review.json
bash scripts/service-guest/run.sh inbox/run1 inbox/resolved-a inbox/parts inbox/lab-tools inbox/service-run
python3 -B tests/test-r9-partitions.py inbox/resolved-a inbox/parts inbox/service-run
```

The [guest runner](../scripts/service-guest/run.sh) checks the image hashes before and after execution. The [acceptance tests](../tests/test-r9-partitions.py) verify the image contents, review coverage and exact Binder calls. Run the guest init script only inside the generated initramfs.
