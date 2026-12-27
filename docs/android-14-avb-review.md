# Android 14 candidate AVB and partition review

**Candidate.2 has a verified development chain. First installation remains NO-GO.** The offline build signs the five candidate payloads and two provisional Android 12 references through two external vbmeta images. The original candidate files and their embedded footers remain unchanged. The R9 has not accepted these keys in a trial. No key enrollment, lock transition, index update or device access occurred.

## Candidate.2 signed development chain

The [builder](../scripts/r9-m6-avb.py) pins the original candidate.2 manifest and verification receipt, rehashes the images, and checks the stock restore inputs. It uses separate private development keys outside the repository. The RGB Lab APK signing key is independent. The following details apply to the retained private Mac output `inbox/avb-reviewed`.

| Metadata | Size | Signature | Reference index and effective location | Payloads |
|---|---:|---|---|---|
| vbmeta.img | 8,192 | SHA256_RSA4096 | 0 at 0 | boot, vendor, reference dtbo and recovery, child key |
| vbmeta_system.img | 4,096 | SHA256_RSA2048 | 1644019200 at 2 | system, product, system_ext |

Both signed headers have flags zero. The parent binds the exact child key and location 2. Each signature was verified using its own expected key. Each payload descriptor matches the pinned source descriptor byte for byte. The verifier checked three salted payload hashes and four complete hash trees. Both metadata images reproduced byte for byte on repeat construction. Development signing does not establish on-device key acceptance. The [AOSP AVB integration guide](https://android.googlesource.com/platform/external/avb/+/refs/heads/main/README.md) allows different behavior when unlocked. Confirm the actual R9 behavior including first-stage mounts and whether a successful A boot can affect B's rollback eligibility.

| Evidence | SHA-256 |
|---|---|
| vbmeta.img | `89b340712bdf01fd5210d27c0e41b9ad8467651bcea38e214682189bab2e805b` |
| vbmeta_system.img | `375e18ef1e4fd2ffe72985b5060b03708e21d6895f77c32153f82056c9a3005f` |
| Combined avbtool vbmeta digest | `80f2c40842dfade426318189aca4c14c59b0a428825b8ada86be793a36c3d3d2` |
| Root AVB public key | `c48adfe2b16b082688662d0fe05104bdb9f51151168793d24ab37d89a9e6b9c5` |
| Child AVB public key | `b146df2b9546cdbf84e587e84116baf8e0f4282076f90d88f401b00493494d26` |

The image properties retain Android 12 boot/vendor and Android 14 system source dates. The indexes reproduce the signed stock reference, without inferring stored values from patch dates. Do not deploy those values on assumption. Compare the A recovery and DTBO covered bytes with the reference salt, digest and length below. A mismatch invalidates this chain for that target. Rebuild against verified compatible A inputs after review. Do not replace recovery or DTBO to force a match.

## Offline replay

Use Python 3.10+ and OpenSSL with the pinned avbtool from the restore audit. The local build used OpenSSL 4.1.1. Supply the approved private directory as AVB_KEYS. Keep its mode 0700 and the two PEM files mode 0600. For an independent development build only, create a fresh directory outside Git with umask 077 and generate root.pem with `openssl genrsa -out root.pem 4096` and system.pem with `openssl genrsa -out system.pem 2048` inside that empty directory. Never overwrite retained keys. Different keys produce different signatures and require fresh trust review.

From the checkout with the saved audit, verified restore set and original candidate.2 evidence, use a fresh output directory. No USB access is needed.

```bash
python3 -B scripts/r9-m6-avb.py inbox/m6-audit.log inbox/candidate2 inbox/restore "$AVB_KEYS" inbox/avb-reviewed
python3 -B tests/test-r9-m6-avb.py inbox/m6-audit.log inbox/candidate2 inbox/restore inbox/avb-reviewed
python3 -B tests/test-r9-m6-layout.py inbox/m6-audit.log
(cd inbox/avb-reviewed && shasum -a 256 -c SHA256SUMS)
```

The output includes both metadata images, public keys, inspection reports, the [Android 12 return kit](recovery.md#candidate2-return-plan), review.json and SHA256SUMS. Payload links are temporary. Keep the original candidate and restore files alongside this evidence. Six AVB and return tests and five layout tests passed, including rejection of damaged authentication data, wrong child key or location, changed flags or index, mismatched boot, changed geometry and B targeting. The review always records NO-GO.

## Original stock comparison

The stock chain cannot authenticate the five changed images in either candidate. Candidate.2 changes system and vendor again. Its boot, product and system_ext images match candidate.1. The comparison below describes the stock inputs.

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
