# 03 · Signing, image composition and the ZIP decision

[Port index](README.md) · [Integration](00-integration.md) · [Build](01-build.md) · [Boot and storage](02-boot-storage.md)

**Release blocked.** The fourth Google trial is the last identified Android 14 composition that reached Play Store on A. It includes private diagnostic changes, produced no verified headphone sound and relied on existing app data. It is a comparison fixture. The current daily system returned to Android 12 B. No action against either slot follows from an offline pass.

The release specialist owns the component ledger, dependency checks, reproducible packaging, rejection cases and return rehearsal. The integrator accepts a single complete build. Do not combine outputs solely because they share `r9-a14-candidate.2`, a fingerprint or a nominal OS version.

## Fourth trial manifest

These are whole-file SHA-256 values recomputed from the private Mac working set at `inbox/m6-google/fourth`. Several files are symlinks to earlier experiments. Check the targets and hashes before using the set. A fresh checkout has no private payloads. Preserve references read-only. This is neither raw device readback nor a list of partitions to write.

| Artifact | Bytes | Source of these bytes | SHA-256 |
|---|---:|---|---|
| system.img | 1251303424 | Google trial 3, reused in trial 4 | `982f2665904dd837c8aafe360439c73dbe9d00d696853b3eaecfbda27a6b4e92` |
| system_ext.img | 1420394496 | Google trial 4, Framework permission aligned | `e88061f0bdcc4436e26c6d2d348d18c2374c89c0207bdab02bd433c69cc925dd` |
| product.img | 338198528 | Three-capability cellular overlay | `6b08340231025e5da5958af28589628becc0039f3fae2b4dc20014f5479011eb` |
| vendor.img | 710205440 | Integrated candidate.2 vendor | `e32072feb92b4a9f4f65bec7f2f9af287da08b162dfaf003fe0a6edf4427b8c8` |
| boot.img | 67108864 | Enforcing RGB kernel plus XMOS failed-open fix | `5774687ce7ed5cb702b67c47aacd854b697c593d9213f3f5e9ac4e528b947538` |
| dtbo.img | 8388608 | November 2024 Android 12 reference, also used in A repair | `0ee31c686f8912733cd78bc4c8899eb03c6fde967318689a2f85506e731cb56e` |
| recovery.img | 67108864 | **Android 12 reference only. A recovery displayed Android 10.** | `c47bb9539875844afb600af7537a719344de9678bb42e8bd444a332472a2fb8f` |
| vbmeta.img | 8192 | XMOS parent | `aad47ddcd04b7d35d60739714ef7c3a8674399849043f584053672ae23ff22b2` |
| vbmeta_system.img | 4096 | Google trial 4 child | `590865f5f7bdd9dec54a2161c146cdf6b1d05e5b3deba108f6beabc3341ec3a5` |

The combined AVB digest is `9d5913f1ad17ec2a13ed29df3f264b60cb50e8c4485e562060e1cf99b1428b90`. The physical trial reported that digest with Android 14, enforcing SELinux and inlinecrypt. The digest covers metadata as interpreted by AVB. Hashing the two whole padded files together gives a different result. Neither establishes the installed recovery bytes, accepted trust on locked hardware or the security of the private inputs.

## Read-only verification

Run from the repository root, using only trusted offline inputs. First check the table against all nine files. Require the [pinned avbtool](../scripts/r9-image.py) SHA-256 `1f1fddd2764eba76dc659415406062251edcf2eb6b4e83b0f01d0224cd631281`. Confirm `system.avbpubkey` is present beside the images and its SHA-256 matches the child below. The commands use public data only. No signing key is needed.

```bash
base=inbox/m6-google/fourth
tool=inbox/restore/avbtool.py
shasum -a 256 "$tool" "$base/system.avbpubkey"
shasum -a 256 "$base"/{system,system_ext,product,vendor,boot,dtbo,recovery,vbmeta,vbmeta_system}.img
```

With matching pins, inspect both embedded signing identities and the checker in the final filesystem. Compare the two printed hashes to the reviewed public key blobs. Any discrepancy invalidates this receipt.

```sh
python3 -B - <<'PY'
from pathlib import Path
import hashlib, mmap, runpy
base = Path("inbox/m6-google/fourth")
m = runpy.run_path("scripts/r9-m6-avb.py")
tool = Path("inbox/restore/avbtool.py")
sha, validate, parse = m["sha"], m["validate"], m["parse"]
if sha(tool) != m["AVB"]:
    raise SystemExit("wrong avbtool")
api = runpy.run_path(str(tool))
for name in ("vbmeta", "vbmeta_system"):
    validate(api, base, name)
    path = base / (name + ".img")
    h, _ = parse(api, path)
    off = h.SIZE + h.authentication_data_block_size + h.public_key_offset
    print(name, hashlib.sha256(path.read_bytes()[off:off+h.public_key_size]).hexdigest())
fs = runpy.run_path("scripts/r9-m6-fsck.py")
with (base / "system.img").open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as image:
    locate = fs["locate"]
    _, checker = locate(image)
    if hashlib.sha256(checker).hexdigest() != fs["PATCHED"]:
        raise SystemExit("checker mismatch")
    print("checker OK")
PY
```

| Header | Embedded AVB public key SHA-256 | Binding |
|---|---|---|
| vbmeta | `c48adfe2b16b082688662d0fe05104bdb9f51151168793d24ab37d89a9e6b9c5` | SHA256_RSA4096, flags 0, rollback index 0, location 0 |
| vbmeta_system | `b146df2b9546cdbf84e587e84116baf8e0f4282076f90d88f401b00493494d26` | SHA256_RSA2048, flags 0, rollback index 1644019200, **chain location 2 assigned by parent** |

```sh
python3 -B "$tool" verify_image --image "$base/vbmeta.img" \
  --follow_chain_partitions \
  --expected_chain_partition "vbmeta_system:2:$base/system.avbpubkey"
python3 -B "$tool" calculate_vbmeta_digest --image "$base/vbmeta.img" --hash_algorithm sha256
```

The documentation review replayed both signatures, the child binding, flags, rollback fields, all seven descriptors and the checker identity on the available files. The combined digest matched the fourth trial. AVB authenticated 17,178,624 bytes of boot, 312,826 of DTBO and 27,873,280 of the reference recovery. Hashtrees covered system 1,241,513,984 bytes, system_ext 1,409,286,144, product 335,544,320 and vendor 704,643,072. Distinguish these lengths from whole-file and physical partition capacities. Both physical vbmeta partitions were measured at 65,536 bytes each per slot.

## Rebuild contract

1. **Start from known inputs.** Record the repository commit, dirty paths, tools, host, source revisions, stock OTA hashes, Google reference and final enabled features. Begin with the [integrated candidate](../docs/android-14-fiio-candidate.md) and [build chapter](01-build.md). Trace each later change explicitly. Rebuilding only candidate.2 loses the later fixes. A modified guest source, local staged file or successful test fixture proves no installation.
2. **Review the final payload tree.** Preserve the direct audio dependency instead of the earlier preload, ICE-compatible checker and XMOS fix. Reconcile the Android 14 audio policy selection with the stock path. Keep cellular capabilities and Google changes as separate, reviewable layers. See [audio binding](../scripts/r9-m6-audio.py), [checker](../scripts/r9-m6-fsck.py), [XMOS](../scripts/r9-m6-xmos.py), [overlay](../scripts/r9-m6-telephony.py) and [Google staging](../scripts/r9-m6-google.py). Some helpers require exact private intermediate images. Build a reviewed composition step before claiming reproducibility. Never relax input pins to force an unrelated image through.
3. **Remove experimental access.** Eliminate development host authorization in `/adb_keys`, private recorder and reader changes, altered recovery prompt behavior and diagnostic `ro.logd.kernel=true` override. Confirm normal init, authenticated ADB, no injected host trust, `ro.debuggable=0`, SELinux enforcing, ICE and runtime labels. Keep mute-only kernels, incomplete audio experiments, app data and logs out of the build. Do not allow a debug image to become the release base by omission.
4. **Freeze raw filesystems.** Compare the final inventory against the approved deltas, including hard links, owners, modes, capabilities, symlinks and SELinux attributes. On unmounted disposable raw images run read-only forced filesystem checks. Re-extract and test critical binaries, policy and APKs from serialized output. Check expanded geometry and actual groups. Reject overflow, wrong alignment, unexpected partitions or changes outside the approved set. Record all raw digests and signed image digests separately.
5. **Regenerate dependent metadata.** The [AVB helper](../scripts/r9-m6-avb.py) CLI pins the earlier candidate.2 experiment. Its descriptor checks and signing functions illustrate the chain. It does not assemble trial 4 or a release. The development logical images used SHA-256 trees and no FEC. Stock used SHA-1 and two FEC roots. Embedded structures with algorithm NONE do not establish signing trust. Rebuild a changed logical tree before signing its owner. Changes to system, system_ext or product require the child. Boot, DTBO, recovery or vendor changes require the parent. Rotating the child key or changing its chain binding also requires the parent. Never use a previous metadata file with a newly changed covered image.
6. **Repeat verification.** Validate intended keys independently from the images, compare every descriptor and partition name, recompute the AVB digest, and reject wrong keys, damaged signatures and old payloads paired with new metadata. Repeat builds from clean inputs and account for any nondeterminism. Check actual anti-rollback floors, key acceptance and effects on fallback separately. The [historical AVB review](../docs/android-14-avb-review.md) documents the differences from stock. Observing one unlocked boot does not establish a production trust chain.
7. **Return a single integration receipt.** Include input and tool hashes, component provenance, build commands, artifact table, changed descriptors, expected digest, independent review, negative tests, hardware evidence by boot ID, unverified assumptions and reversal prerequisites. Keep device identifiers, keys and raw logs out of Git. A new composition needs a new receipt.

## Two separate deliverables

**Owner image.** Demonstrate stable repeated boots and unlock, recovery entry and safe return, storage persistence, hardware audio and controls, networking and display, application compatibility and the owner's acceptance checks on a clean installation. Exercise the same signed image that passed offline review. B's eventual return required reprovisioning. A clean-data result and an in-place migration are different claims. Never silently erase data or assume old app permissions and signatures survived.

**Reusable ZIP.** There is no validated installable Android 14 ZIP. A host flashing directory is insufficient. Establish the accepted installer channel and signing identity separately from AVB. For each supported model revision, starting build and lock state, resolve the inactive slot dynamically and reject active updates, unknown snapshot status, incompatible metadata, recovery mismatch, untrusted keys and rollback conflicts before writes. Rehearse interruption recovery, preserve the working slot and avoid unit-specific calibration and persistent firmware partitions. Test both slot orientations, first boot, update and rollback under separate approvals. The historical [simulation](../scripts/r9-m6-rehearse.py) used file-backed **reference** B data and hypothetical placements. It never serialized a real metadata transition or proved power-loss recovery.

Before distribution, resolve Google and FiiO redistribution rights and kernel/source obligations. Establish signing custody and an update plan. Review current security fixes across system, vendor, kernel and firmware with a dated evidence ledger. The December 2023 GSI baseline and older vendor patch level are historical. Changing a displayed date cannot supply the fixes. Require a supported-device matrix, verified package hashes and signatures, installation and recovery documentation, known limitations, explicit data-loss warnings and owner approval. Until these gates pass, keep artifacts private.
