# M2 offline SELinux checks

**Original failure controls.** The [rebased candidate](android-14-candidate.md) now compiles. Integrated testing remains on hold. The Android 12 stock control compiles. All three Android 14 combinations fail with the shipped CIL inputs. This experiment checks the published policies together on a Linux host. It cannot establish how an Android init process would load policy or which services would run.

## Reproduce the matrix

Start with either output directory from the [M1 inventory](android-14-inventory.md). Use Debian 13 amd64 with Python 3.12, dpkg-deb and libsepol2 3.8.1-1. Supply [Debian secilc 3.8.1-1](https://deb.debian.org/debian/pool/main/s/secilc/secilc_3.8.1-1_amd64.deb) under `inbox/`. The reference run verified the package against the signed trixie index and unpacked it locally. No installation, device connection or network access is required during replay.

```sh
echo '6654e0322d678e51cb2ce0d741c3feac44fe38c234a567a7cbb3c1ccc838dc5a  inbox/secilc_3.8.1-1_amd64.deb' | sha256sum -c -
echo 'e7d3980298e4c1375f17b987d98006d6969c1a439d4e3ead74ac3c1276493b9c  /usr/lib/x86_64-linux-gnu/libsepol.so.2' | sha256sum -c -
dpkg-deb -x inbox/secilc_3.8.1-1_amd64.deb inbox/compiler
python3 -B scripts/r9-policy.py inbox/run1 inbox/compiler/usr/bin/secilc inbox/policy
```

Use a fresh output directory. The [runner](../scripts/r9-policy.py) verifies the compiler and five M1 image hashes. It extracts policy and service inputs directly from the images. It returns **1** when any profile fails. Keep the output private. Inspect each compiler log and `report.json` for ordered arguments, SHA-256 values, exit codes, labels and conflict counts. The [regression checks](../tests/test-r9-policy.py) verify the observed failures as well as the stock success.

```sh
python3 -B tests/test-r9-policy.py inbox/policy
```

## Compilation results

All profiles use `secilc -m -M true -G -c 30` with neverallow checks enabled. Policy version 30 matches the header of the stock precompiled policy. The vendor mapping version comes from `plat_sepolicy_vers.txt`. Each profile uses the corresponding platform policy and 31.0 mapping, followed by the listed extensions and their 31.0 mappings, then the stock vendor versioned public and vendor CIL files. Google profiles also include 31.0.compat.cil. The stock control checks compilation only. Its binary differs from the shipped precompiled policy.

| Profile | Platform | Stock extensions | Outcome |
| --- | --- | --- | --- |
| stock | R9 Android 12 | system_ext and product | Compiled |
| gsi | Android 14 | None | 127 neverallow diagnostics in Google platform policy and 34 in stock versioned public policy |
| gsi-ext | Android 14 | system_ext | Domain attribute resolution failed on line 2 |
| gsi-ext-product | Android 14 | system_ext and product | Same failure before assertion checks |

The 161 diagnostics count failed assertions. One assertion can cite multiple allow rules. For example, stock versioned public line 10803 conflicts with the Google platform rule allowing domains to connect to prng_seeder. The mixed profiles reference `mediaserverwrapper`, `remote_prov_app` and `virtmanager` on line 2 of system_ext policy. All three names have stock platform declarations and lack declarations in the mixed inputs. This static comparison identifies candidates for the first error. Further errors may follow.

## Service evidence and next checks

- The vendor FiiO common RC declares 13 services with explicit process labels. Nine point to missing Google system paths. Four share the retained vendor control script. The stock `fiio_init` script carries `system_file` while the direct vendor entrypoint rule names `fiio_init_service_exec`. Resolve effective attribute grants, script interpreter behavior and init transitions before inferring a denial. The script is a main-class service with an explicit property start. USB stop is disabled until started explicitly.
- The audio factory has an explicit `hal_audio_hwservice` mapping in all profiles. QCC and Sigma Miracast have explicit labels only with stock system_ext. Quectel has no exact entry in the examined hwservice context files. Check wildcard handling and registration separately. Label presence does not validate Binder behavior.
- Next, trace the conflicts to source policy and rebuild extension policy against Android 14. Preserve enforcement and neverallow checks. Recheck the stock control and mixed profiles before guest startup. Missing-service behavior, linker namespaces, graphics, storage, encryption and migration remain open in the [roadmap](android-14-roadmap.md#m2--resolve-platform-blockers).
