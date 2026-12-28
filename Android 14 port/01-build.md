# 01 · Reproduce the build without mixing revisions

[Port index](README.md) · [Integration](00-integration.md) · [Manifest and signing](03-signing-release.md) · [Audio controls](04-audio-controls.md)

**Last reproducible result from Git — r17 source staging and host tests.** There is no verified Soong output set for the modified services in the recorded trial, no evidence of those binaries in the fourth boot, and no subsequent listening result. The device ran a modified **prebuilt** GSI. The proposed build changes specific services within that system.

## Select the right experiment

| Input set | Purpose | What it cannot establish |
|---|---|---|
| [Platform survey](research/01-platform.md) and [input pins](../scripts/r9-inputs.json) | Android 12 beta `eng.FiiO.20241105.121144` and Google ARM64 AOSP QPR1 `UQ1A.231205.015`, API 34. Keep ARM32 vendor service, ARM64 client, VNDK 31 and FCM 4. | A matching VINTF matrix or a generic GSI boot cannot establish vendor method compatibility. |
| [Guest](research/15-binder.md#162-offline-replay) and [M1 Mac lab](../docs/android-14-m1-mac.md) | Test malformed calls, cross-process Binder, startup milestones and framework dispatch in isolation. | Recording services, software graphics, KeyMint substitutes, guest policy and synthetic sinks cannot become production components. |
| [M4 images](../docs/android-14-image.md) and [candidate.2](../docs/android-14-fiio-candidate.md) | Reconstruct image ownership, file contexts, initial RGB policy and earlier AVB controls. | Their sizes, preload, keys and recovery assumptions are insufficient for the later A build. |
| [Fourth Google trial](03-signing-release.md#fourth-trial-manifest) | Last identified hardware baseline with the checker, XMOS, cellular overlay, direct binding and Google changes. | Does not contain the r17 stock controller. The private trial is neither a clean-install proof nor a distributable build. |

## Reproduce the tracked stage

Start from a clean, separately reviewed Git snapshot. **Do not reset a dirty tree.** Reference code at `c532a1f` is unchanged at `d4c6359` for this stage. Run from repository root. The owner's private `inbox` paths are examples, absent on GitHub. Use a trusted private copy of the signed trial images, not raw filesystem work files. Check all nine pins in chapter 03 first. The [volume verifier](../scripts/r9-m6-volume.py) also pins the exact bytes of `verified-inputs.json` to SHA-256 `ec49a1746d43bf513fab90886b2bcdd5c581bfa20b19617efa21768f35881fac`. Stop on a missing file or mismatched digest. Do not regenerate a lookalike manifest or change hashes just to pass.

Use original decoded bytes from the [r17 tag](https://android.googlesource.com/platform/manifest/+/refs/tags/android-14.0.0_r17) matching the [GSI build ID](https://source.android.com/docs/setup/reference/build-numbers). Place these files together by basename in `inbox/m6-stock/r17`. Preserve line endings. The [stager](../scripts/r9-m6-stock-audio.py) checks all three hashes and insertion anchors.

| Source path | SHA-256 |
|---|---|
| frameworks/base/services/core/java/com/android/server/audio/AudioService.java | `eb6fc1d44f8c0ba445c8e4c6731eac400947dcc853d5d5b0783e28bc6270afbf` |
| frameworks/av/services/audioflinger/AudioFlinger.cpp | `b8b107554ca40e3ab9ebc81de8337b2db65598047dbe0a3f86001057e53576b1` |
| frameworks/av/media/libaudiohal/impl/DeviceHalHidl.cpp | `5bb010aa87d9ddecc9fe7ee01ab2d36c1f35cbc2f912723641e2f3f9fdd4704b` |

All three r29 files differed even where the anchors matched. r17 uses the `mLock` and `mHardwareLock` pair and a primary pointer. The later atomic-pointer idiom is incompatible. Do not reuse an earlier stage. Use Python 3, JDK 17 with JAVA_HOME set and clang++ with C++17. Choose a new output directory.

```sh
trial="$PWD/inbox/m6-google/fourth"
source_files="$PWD/inbox/m6-stock/r17"
stage="$PWD/inbox/m6-stock/new"
python3 -B tests/test-r9-m6-stock-audio.py "$trial" "$source_files"
python3 -B scripts/r9-m6-stock-audio.py "$trial" "$source_files" "$stage"
```

The [test](../tests/test-r9-m6-stock-audio.py) ran successfully from a clean export of d4c6359 using the private inputs during this documentation audit. It covered repeated source staging, policy checks, Java routes and 605 host DAC/gain combinations with fault injection. It did not move hardware volume. Expect the three edited sources plus `R9StockAudio.java`, `stock-control.h`, `stock-hidl.h` under frameworks and a separate `vendor/etc/audio_policy_configuration.xml`. The build wrapper does **not** install that XML. Verify the fallback selection in [05](05-playback.md) at integration.

## Full platform build

The small guest and the full source build have separate disk and runtime requirements. A private x86-64 Linux VM was prepared on External on an ARM Mac. Source sync and an automatic build were planned there. A disk image or boot log is insufficient proof of a completed checkout. Before resuming, inspect existing checkout, free space, checked-out revision, logs, exit status and artifact hashes. Do not start a duplicate VM or sync over edits. No verified completion record was available for this handoff.

For a **new**, authorized, isolated x86-64 Linux checkout with Repo and host tools already provisioned, use the [recorded synchronization options](../docs/android-14-handoff.md#linux-compilation). Capture the resolved manifest with `repo manifest -r`. Check BUILD_ID before staging. The [wrapper](../scripts/build-r9-audio.sh) writes the six paths after checking all destination preimages. With absolute paths in the variables below, use only a dedicated writable checkout.

```sh
R9_STAGE_ONLY=1 bash "$R9/scripts/build-r9-audio.sh" "$AOSP" "$stage"
bash "$R9/scripts/build-r9-audio.sh" "$AOSP" "$stage"
```

Tracked targets are `aosp_arm64-user`, `services`, `libaudioflinger` and `libaudiohal@6.0`. The wrapper defaults to two jobs and inspects `out-r9-audio/target/product/generic_arm64/system`. Require an intact services.jar, both AArch64 shared libraries, printed hashes and the dependency record in `out-r9-audio/r9-audio-needed.txt`. **Exit 3 is a linkage hold even after compilation.** A zero exit still needs image verification. Review classpath, dexpreopt artifacts, dependent libraries and partition provenance against the GSI before replacement.

## Linkage and drift

1. [§7.2](research/07-audio-interface.md#72-audio-hidl-60-transaction-comparison-failed) found one agreement among 41 standard calls. Preserve eight vendor extensions. [§§15–17](research/15-binder.md) replay the unmodified rejection and translated success. Verify the exact client below.
2. The [old candidate patch](../scripts/r9-m6-audio.py) removed the audioserver preload and redirected one dependency at byte 20330 in **one** pinned adapter. Never apply its offset to a rebuilt binary. The rebuilt adapter must load `/system/lib64/hw/r9.so` directly, without the unmodified device dependency or a process-wide preload. Keep unrelated Binder and HIDL clients unchanged.
3. Compare ELF class, machine, SONAME, all dynamic dependencies, symbols, versions, string sharing, namespaces and actual in-image file labels. Re-extract the translated client and compare digest. Exercise normal, malformed, wrong-backend and service-restart paths. A path string is insufficient without verifying the loaded file.
4. The working tree at the audit differed from main. The draft stager and wrapper expected **12** framework paths, adding SystemUI’s `VolumeDialogImpl.java`, `status_bar.xml`, `volume_dialog_row.xml` and three new helpers `R9Level`, `R9Playback`, `R9Pcm`. Untracked `scripts/r9-m6-audio-link.py` attempted a checked redirect in a separate copy, and `scripts/r9-m6-pcm.py` and new tests examined format reporting. The tracked wrapper has none of these additions. The draft controller also changes the settings namespace. See [the exact differences](04-audio-controls.md#reconcile-the-local-draft-before-merging).
5. If those drafts survive, preserve the owner’s changes, review the complete diff and new files, then test from a clean export before adopting them. If absent, reconstruct against the contracts in chapters 04–06. Do not claim a successful SystemUI build or package a helper just because its standalone test passed.

## Guide regression checks

Run from the repository root. Supply the unmodified GSI system/lib64/android.hardware.audio@6.0.so as `GSI_CLIENT` and an empty private output directory as `CHECK`. The binding builder refuses to overwrite a file.

```sh
python3 -B scripts/audio-guest/methods.py > "$CHECK/methods.txt"
python3 -B scripts/audio-guest/bindings.py "$GSI_CLIENT" "$CHECK/binding.so"
python3 -B -c 'import runpy; rows = runpy.run_path("scripts/r9-inventory.py")["audio_baseline"](); assert len(rows) == 12 and sum(map(len,rows.values())) == 213'
```

Expected input `37979c197873ca7bc95dd0378051660a0b5a084e1671d9377b8a2a0aa26f3afc`. Expect 41 standard and 49 vendor names, 40 changed sites and SHA-256 `5c9908fd2590b901b62eba6f4855f58a61877c3b1f487508b499c5e5ec166e23`. The documentation audit compared the generated method lists and binding bytes with the pre-split checkout. Both matched. For a future guide edit, run the same commands in separate old and new checkouts with the same client and compare both outputs with `cmp`. Compare all six CSV datasets and the complete dispatch table too. A row count alone cannot detect a reordered or corrupted mapping.
