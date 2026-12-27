# Android 14 candidate AVB and partition review

**NO-GO for installation.** The stock chain cannot authenticate the five changed images in `r9-a14-candidate.1`. The candidate lacks both replacement vbmeta images. The review used the saved [M6 evidence](android-14-handoff.md), the Android 12 restore set and the integrated images from `650ce4d`. It involved no device access.

[Candidate.2](android-14-handoff.md#candidate2-offline-verification) changes system and vendor again. Its boot, product and system_ext images still match candidate.1. Recompute descriptors from the selected images before any future signing work. Neither build includes a replacement top-level chain.

## Descriptor comparison

The pinned avbtool's `info_image` output from the two stock vbmeta images and four candidate logical images matched the retained reports byte for byte. The earlier stock verification covered the chain key and all seven descriptors. Both stock headers have flags zero.

| Stock metadata | Signature and rollback | Covered partitions | Candidate impact |
|---|---|---|---|
| `vbmeta` | SHA256_RSA4096, index 0 at location 0 | boot, dtbo, recovery, vendor and the chain to vbmeta_system | boot hash and vendor tree differ. Preserve the actual A recovery and DTBO identities. |
| `vbmeta_system` | SHA256_RSA2048, index 1644019200 at location **2** per parent chain | system, system_ext, product | All three trees differ. The child's own header location 0 does not override the parent. |

Using the stock boot descriptor's salt followed by the first 17,178,624 candidate bytes yields SHA-256 `baf3cd55807887302c1bf1900ccb4f6d5889c1b7ee876cf419fb6dcc9d0dcc1e`. This matches the candidate's embedded descriptor. The signed stock parent expects `f02d6473f050bc3d4c6b7f713427d2f33ea319a714bbe09ebaa25cf1e0a845e4`. Whole-partition hashes cover different bytes. All four stock logical trees use SHA-1 and two FEC roots. The candidate uses SHA-256 and zero FEC roots. All five embedded candidate structures use algorithm NONE. Their integrity checks alone supply no trusted signing identity.

The boot ramdisk inventory and candidate vendor fstab files retain `avb=vbmeta_system` for system, system_ext and product, and `avb` for vendor. Stock recovery.fstab also declares these first-stage mounts. The system entry lists Q/R/S GSI keys. Their presence establishes no authorization for this rebuilt system. The saved collector queried vbmeta_a/b (65,536 bytes each) but omitted vbmeta_system_a/b. Stock artifact sizes of 8,192 and 4,096 bytes do not establish the chained partition's existence, location or capacity on A.

## Trust and rollback decision

1. Establish the actual per-slot chain, key acceptance policy, stored indexes and update behavior at locations 0 and 2. The observed unlocked/orange state and enforcing verity do not settle these questions. Keep device state unchanged. Stock embedded keys and the RGB APK signer cannot establish device trust.
2. Require a candidate chain covering the exact new descriptors, an accepted root, a matching child key and validated rollback values. Verify its complete chain offline against the intended images, including the exact unchanged DTBO and recovery payloads on A. Their stock descriptors cover 312,826 and 27,873,280 bytes respectively. Unknown live identities block reuse. Do not substitute Android 12 references for historical Android 10 A without proof.
3. Check whether a successful A boot or later reboot could advance a stored floor beyond B's accepted values. The [AOSP AVB A/B guidance](https://android.googlesource.com/platform/external/avb/+/refs/heads/main/README.md) describes success-dependent updates and differences in unlocked behavior. The R9 implementation and actual B values remain unverified. Never derive a rollout value from the candidate's zero footer indexes or a newer patch date. If fallback compatibility cannot be established, stop.

## Allocation and recovery boundaries

The two captured maps agree on A and disagree on B. Their combined B range is [12,583,936, 18,131,672) in 512-byte sectors. Protect the four live B mappings individually, including boundaries, groups and attributes. Treat metadata slot 2, alignment constraints and snapshot state as unresolved. The gap after A can accommodate the candidate using hypothetical 1 MiB start alignment with 235,831,296 bytes left before B. This proves neither allocator placement nor safe metadata publication.

The old and proposed A allocations together would consume 6,203,424,768 bytes, exceeding the A group by 888,651,776. Model a replacement A map. A second full set of entries cannot coexist within that group. Require a reviewed transition with failure recovery and readback at each stage before considering any write. Preserve both recovery partitions, DTBO, B, shared firmware and boot-control dependencies. Never transplant an older B map or replace raw super.

Recovery has its own fstab and describes userdata as `encryptable=footer`. The active candidate vendor entry instead uses shared ext4 with `fileencryption=ice`, `inlinecrypt`, `formattable` and `checkpoint=fs`. The discrepancy leaves recovery decryption and data restoration unproven. Preserve shared metadata and data, and require independent [recovery entry and return](recovery.md) before relying on B.
