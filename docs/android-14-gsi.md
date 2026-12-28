# M3 Android 14 GSI reference

The R9 reference uses the unchanged Google ARM64 AOSP UQ1A.231205.015 GSI, the November 2024 R9 Android 12 beta and the [M2 candidate](android-14-candidate.md). The host rebuilds the device staging tree from those inputs. Google supplies the compiled framework. No AOSP source checkout or device connection is required.

**Keep integrated testing on hold.** The staged files are private research inputs. No R9 overlay is applied to the Google image. This build has no installation target.

## Clean offline replay

Supply both [M1 archives](android-14-inventory.md#replay-offline) and [verified Debian secilc](android-14-policy.md#reproduce-the-matrix). The [archive and partition pins](../scripts/r9-inputs.json) identify both builds. The [GSI configuration](../scripts/r9-gsi.json) pins the board, group, M1 inventory, M2 report and audio probe. Use a clean checkout of the same repository revision for each replay.

The measured host was Debian 13.7 amd64, with a 32 GiB workspace, 16 GiB memory limit and four CPUs by quota. The first export started with 8.2 GiB free. The reference used Python 3.12.14, binutils 2.44-3, secilc and libsepol2 3.8.1-1, GNU Make 4.4.1-2 and coreutils 9.7-3. The clean command checks for 7,571,714,048 free bytes in addition to the separately supplied inputs. This covers the extracted images, an independent GSI extraction and 256 MiB of working space. Run sequentially. Temporary images are released after each run.

From the repository root with fresh output paths, run

```sh
python3 -B scripts/r9-gsi.py inbox inbox/gsi-a --compiler inbox/compiler/usr/bin/secilc
make -C inbox/gsi-a verify
python3 -B tests/test-r9-gsi.py inbox/gsi-a
python3 -B scripts/r9-gsi.py inbox inbox/gsi-b --compiler inbox/compiler/usr/bin/secilc
make -C inbox/gsi-b verify
diff -qr inbox/gsi-a inbox/gsi-b
```

To reuse verified M1 images and the M2 staging directory, run

```sh
python3 -B scripts/r9-gsi.py inbox inbox/gsi-c --cache inbox/run1 inbox/candidate1
```

Both paths recheck the archives, extract a fresh system image and verify it against the pin. By default the output keeps only the compact staging tree. Append `--keep-image` to retain an extra unmodified `system.img` in the output. Compare runs using the same options. Keep everything generated under the ignored inbox, including the vendor list, policies, scripts and host makefiles.

## What the builder produces

- `reference.json` records archive identities, hashes, partition geometry, AVB footer and vbmeta fields, the audio probe and open service restrictions. Footer checks cover structure and bounds. They cannot establish signing trust, rollback safety or boot acceptance.
- `device/fiio/r9/` holds the board and product configuration, stock FiiO common and USB init inputs, the M2 service overlay, policy files, context fragments and a path comparison for product and system_ext.
- `vendor/fiio/r9/` contains a host makefile, a conservative list of all 3,725 regular vendor files with SHA-256 digests and a separate map of 262 links. This inventory does not determine licensing. Retain the original vendor partition as a unit.
- The generated host Makefile verifies the staging tree and vendor list. It has no Android source build or flash rules. The [builder](../scripts/r9-gsi.py) also verifies the [audio test binding](../scripts/audio-guest/bindings.py) in temporary storage. The 40 remaps reproduce the known digest. The test copy is discarded. Both core Binder libraries remain unchanged.

## Reference measurements

The stock OTA payload specifies `qti_dynamic_partitions` at 5,314,772,992 bytes. The four expanded reference images total 3,054,870,528 bytes, leaving 2,259,902,464 bytes before customization. This is a size estimate for a possible four-image layout.

| Image | Expanded bytes | Free ext4 bytes | Free inodes |
| --- | ---: | ---: | ---: |
| Google system | 2,059,816,960 | 67,313,664 | 78 |
| R9 product | 218,324,992 | 651,264 | 4 |
| R9 system_ext | 245,915,648 | 741,376 | 2 |
| R9 vendor | 530,812,928 | 1,634,304 | 34 |

Group capacity cannot be used directly inside fixed-size filesystems. Rebuild or resize filesystems deliberately before adding files. Recalculate image metadata and group fit after any change.

The GSI points `/product` and `/system_ext` into system, while stock points the other way. At equivalent paths 49 product entries and 27 system_ext entries have different contents. Among the Google-only paths are 275 entries under `/system_ext/apex/com.android.vndk.v31/`. Blindly substituting the R9 partitions risks hiding the libraries needed by vendor. See the [offline resolution](android-14-resolution.md) for the selected files, VINTF inputs and policy ownership.

## Reproducibility and limits

Two clean exports produced byte-identical compact output trees. The one-command clean replay took 2 minutes 37 seconds on this host. The compact reference contains 2,641,430 bytes of file contents. Its `SHA256SUMS` digest is `0a8583bfa157a2fe819bf40509cd395821ea82ace464a45c067667323fa84a7a`. The unmodified Google image digest is `98fc0b02f5ae9788da0bf4f1a73d472df6d384080a1d323c5878d57a08c6433d`.

The [available R9 sources](../Android%2014%20port/research/01-platform.md#4-sources-and-alternatives) lack a verified matching kernel tree, device build package and FiiO framework audio patches. The GSI route defers a source build. The original six restricted helper paths are retained here as regression controls. Keep source policy validation, linker namespaces, graphics, encryption, key services, storage and migration open under [M2](android-14-roadmap.md#m2--resolve-platform-blockers). No integrated guest or physical test is authorized by this reference.
