# M3 partition and service resolution

The [pinned GSI reference](android-14-gsi.md) remains the comparison control. The [resolver](../scripts/r9-resolve.py) generates a separate offline staging directory. It does not build a filesystem, boot a guest or change a device.

See the [partition rebuild, stock review and guest results](android-14-partitions.md) for follow-up evidence.

## Replay

Use the M1 images, M2 candidate, compact M3 reference and pinned Debian compiler from the [candidate guide](android-14-candidate.md#replay). Keep every generated file under the ignored inbox. The result includes proprietary files. Reserve 500 MiB per run.

```sh
python3 -B scripts/r9-resolve.py inbox/run1 inbox/candidate1 inbox/gsi-a inbox/compiler/usr/bin/secilc inbox/resolved-a
python3 -B tests/test-r9-resolve.py inbox/resolved-a
python3 -B scripts/r9-resolve.py inbox/run2 inbox/candidate2 inbox/gsi-b inbox/compiler/usr/bin/secilc inbox/resolved-b
diff -qr inbox/resolved-a inbox/resolved-b
```

Two independent runs produced byte-identical output. The SHA-256 digest of `SHA256SUMS` was `91e5de3b8ba4d2265aa94ca8ef2414362a73128fe80097d5ff9da7e62c15368a`.

## Partition ownership

Both R9 fstab variants declare separate ext4 product and system_ext mounts with slot selection, logical partitioning and vbmeta_system verification. Preserve those entries. Replace the GSI root aliases with mount points and make `/system/product` and `/system/system_ext` point to the corresponding mounts. The resolver records links in `links.json` without creating host symlinks.

- `owners.json` selects the 3,388 Google entries at their normalized paths. Keep each Android 14 APK with its own libraries, optimized code, permissions, resources and framework configuration. The resolver reads and hashes the contents of every selected entry. Unchanged files can be sourced from the pinned GSI at assembly time.
- `conflicts.json` records both input digests and the decision for each of 49 product and 27 system_ext collisions. Regular files for these paths are in the overlay. The JNI links resolve through the new aliases. Never combine Android 12 optimized code with an Android 14 APK.
- The resolver stages all 275 flattened VNDK 31 entries, the packaged APEX and the Google framework extension manifest. Tests inspect ARM and ARM64 ELF headers for 134 libraries each. All 37 VINTF inputs match the [known passing GSI profile](../Android%2014%20port/research/18-vintf.md#181-guest-matrix-tests). The guest was not rerun.
- `excluded-stock.json` records 974 stock-only paths outside this selection. These remain available in the stock images for individual review, including QCC, perfservice and other device additions. Do not copy the stock trees wholesale. The selected device policy and version mappings are staged separately.

The selected regular file contents, rounded up individually to 4 KiB, use 301,068,288 bytes for product and 1,294,028,800 for system_ext. Both exceed their stock image sizes. These estimates omit directory blocks, extended attributes, metadata, deduplication and AVB. Rebuild and measure the partitions before making any fit claim. Do not write into the stock filesystems in place.

## Six service paths

The [replacement generator](../scripts/r9-services.py) retains service names, property triggers and process labels. The overlay uses copies of the verified Google cmd and dumpsys executables at private paths with separate file types. The command arguments are fixed by the scripts. The executable copies themselves still implement the Android tools' full interfaces. Review their Binder permissions and callers before deployment.

| Service | Offline resolution | Limit |
| --- | --- | --- |
| fiio_init_service | A vendor probe checks the regular factory marker without reading the file and sets one boolean. The system script requires that flag and completed boot, then uses the stock six-package list for user 0. | Tests intercept every package operation. A real factory run could uninstall packages and clear data. Confirm the mount label and factory lifecycle first. |
| output_logs | Collect two time-limited audio dumps and a bounded audio log in a private directory with restrictive modes. | Deliberately omits broad system and kernel log export to shared storage. Check Android logging and dump permissions. |
| fiio_restart_wifi and fiio_restart_bt | Invoke the activity service using their original fixed broadcast actions. | Confirm that the intended Android receiver exists and accepts each action. |
| usbin_ctrl and usbout_ctrl | Move the CD branches to dedicated system scripts. Track sg0 through sg2 independently, debounce insertion, preserve insert and eject broadcasts and maintain aggregate state. Keep performance modes on vendor. | Only metadata access to the device nodes is allowed. No wildcard mode or ownership changes. Confirm event timing, late device enumeration and separate player access. |

The SELinux compiler checks neverallow assertions. The host queries 299 access decisions, including 40 expected denials. Tests cover helper execution, service transitions, property separation and rejection of generic system command execution. Mock tests exercise the scripts with a private working directory, no external command lookup and stand-ins for device nodes, sleeps, broadcasts, package operations, logging and properties.

The [M4 build](android-14-image.md) merged the fragments and checked the executable labels. Verify runtime context loading, init ordering, actual service discovery and linker namespaces before integrated testing. Remaining M2 checks include optional service behavior, graphics, encryption, key storage and migration. The private overlay has no executable installation modes. There is no flashable artifact.
