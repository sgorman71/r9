# M6 offline boot and policy review

**NO-GO for candidate `r9-a14-candidate.1` at `650ce4d`.** The boot edit is bounded. The serialized SELinux policy denies LED writes for both modeled Android app identities. The previous access tests used a different security context. No physical boot, Android guest or new policy compilation was performed in this review.

The findings below describe candidate.1. [Candidate.2](android-14-fiio-candidate.md#candidate2-identity-and-led-access) corrects the object classification and build identity. Keep this review and the original compiled policy as the failure control.

## Enforcing RGB access

I read the four serialized filesystems with the [ext4 reader](../scripts/r9-partitions.py) and checked the CIL, app mapping, build properties and init scripts against the [candidate transforms](../scripts/fiio/integrated.py).

1. The candidate DER certificate maps only package `io.github.sgorman71.rgblab` to `r9_rgb` in the inspected signer record. The corresponding `plat_seapp_contexts` rule selects `r9_rgb_app` with `levelFrom=all`. This derives categories from the app and user IDs. The two genfs color targets have level `s0` without categories. The kernel contains both alternate attribute names and the longer underscore guards keep those out of the RGB type.
2. The serialized `plat_sepolicy.cil` file constraint for `write setattr append unlink link rename` requires equal levels, a trusted subject, a trusted object, or an app-data or app-tmpfs target. The subject and target levels differ for a categorized app. Across the inspected CIL, the app lacks `mlstrustedsubject` and the LED type lacks all three target exemptions. Generic `sysfs` belongs to `mlstrustedobject`, but the new `r9_rgb_led` type does not inherit that membership from `sysfs_type`.
3. [Access.allows](../scripts/r9-access.py) defaults to `u:r:r9_rgb_app:s0` for the source. The 15 existing decisions and nine path lookups can therefore all pass while Android denies the actual write. The vendor boot action sets mode 0666 on both nodes. That affects Unix file access only. [Lights.java](../app/src/Lights.java) opens each node for output and needs an effective write grant.

The [MLS regression control](../tests/test-r9-m6-mls.py) queried the pinned compiled policy matching the serialized-image receipt. On the isolated Debian build VM, the default s0 subject passed getattr, open, write and setattr. Both `s0:c0,c256,c512,c768` and `s0:c42,c256,c522,c768` passed getattr and open but failed write and setattr against the s0 LED type. All three passed generic sysfs directory search and lacked generic sysfs file write. These are representative categories. Actual assigned UIDs and runtime contexts remain unobserved.

Run the following in Debian with the reviewed policy and pinned libsepol2. Exit zero reproduces the known failure on candidate.1. A future candidate requires a positive categorized write test before acceptance.

```bash
python3 -B tests/test-r9-m6-mls.py inbox/integration-policy-final/candidate.policy
```

Evaluate restoring the object exemption on only the two guarded color nodes. Preserve app categories and avoid a trusted app domain. Repeat unrelated-app, alternate-node, generic sysfs, block and property denials, light HAL access, vendor-init chmod and neverallow checks against the rebuilt images. Confirm actual seapp selection, labels, enforcement and independent zone operation in a separately approved trial.

## Boot and service dependencies

- Independently parsed the three 67,108,864-byte v2 boot headers with 4,096-byte pages. Candidate SHA-256 is `0b43bf572058e66a8efec1b3aedfa52979864316c73965e16bbcfcdeb0087968`. Against the reviewed RGB image, all bytes outside the two command-line fields and embedded digest matched. The primary field changes permissive to enforcing and trims trailing whitespace. The recomputed salted digest matched. The 15,086,015-byte compressed kernel matches RGB. The ramdisk at byte 15,093,760 and DTB at byte 16,318,464 match both stock and RGB. The separate DTBO and live slot firmware remain unverified.
- The retained kernel configuration enables SELinux and development mode, extends the bootloader command line and does not force a built-in replacement. The image argument alone cannot prove the effective command line, Android policy load or enforcement.
- The boot ramdisk contains the reviewed `fstab.emmc`. First-stage mounts require slot-selected logical system, system_ext and product with `vbmeta_system`, plus vendor with AVB. The system entry lists Q/R/S GSI keys. Their presence supplies no candidate signing evidence. Modem, Bluetooth and DSP mounts also use slot selection. The ramdisk and vendor fstab both mark shared metadata and userdata formattable. Metadata uses wrappedkey and userdata uses inlinecrypt, ICE file encryption and filesystem checkpointing. A failed mount or migration may affect B before a UI appears.
- The serialized system identity has `ro.build.type=user`, `ro.build.tags=release-keys` and `ro.debuggable=0`, while the generated fingerprint ends in `userdebug/dev-keys`. Reconcile the declared identity with the intended build and signing provenance before relying on it for compatibility or update decisions. Do not assume debug access.
- The USB stop trigger references the defined service and an exact property context. The candidate supplies no verified mode-selection producer. Init dispatch, service execution, audio routing and the platform's ability to load this mixed policy remain open. Keep the [candidate evidence and limitations](android-14-fiio-candidate.md#integrated-offline-candidate) with this review.
