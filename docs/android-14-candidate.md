# M2 combined policy and FiiO service staging

The offline candidate compiles with the Google Android 14 platform, R9 system_ext, product and vendor policies after rebasing. Both verified M1 extractions produced the same policy SHA-256, `502d418fd462dc66cb680d22e39d3ac4a1c767d2df4137abdf1f2838c767aad6`. The [original combinations](android-14-policy.md) remain failure controls.

**Hold integrated guest testing.** The [M3 follow-up](android-14-resolution.md) addresses the six command restrictions in a separate offline staging tree. The output is an offline policy experiment and a private staging directory. The files have no executable mode. The context fragments have yet to be merged into Android's partition-specific context databases or applied to built images. Only the four reviewed USB scripts run in the host simulation, with a shell function recording mixer arguments and external command lookup disabled. No Android binary, startup script or hardware interface runs.

## Replay

Use the [M1 images](android-14-inventory.md), GNU readelf 2.44 and the [pinned Debian compiler and libsepol](android-14-policy.md#reproduce-the-matrix) on Debian 13 amd64. From the checkout root, choose fresh output paths under the ignored inbox.

```sh
python3 -B scripts/r9-candidate.py inbox/run1 inbox/compiler/usr/bin/secilc inbox/candidate1
python3 -B scripts/r9-candidate.py inbox/run2 inbox/compiler/usr/bin/secilc inbox/candidate2
cmp inbox/candidate1/candidate.policy inbox/candidate2/candidate.policy
python3 -B tests/test-r9-candidate.py inbox/candidate1 inbox/compiler/usr/bin/secilc
python3 -B tests/test-r9-candidate.py inbox/candidate2
```

The [builder](../scripts/r9-candidate.py) checks the five filesystem images, compiler and host policy library. It records the ordered compiler inputs, digests, changed grants, service paths, triggers, helper checks, native import counts and individual access decisions in `report.json`. Keep the entire output out of Git. The [test suite](../tests/test-r9-candidate.py) runs a negative control when given the compiler. Restoring the forbidden atfwd default property grant must fail a neverallow check. The [libsepol checks](../scripts/r9-access.py) query a private in-memory policy database. They never load the candidate into the host kernel.

## Policy decisions

- Android 14 owns the platform policy. Its platform CIL, 31.0 mapping and compatibility file are unchanged. The Android 12 versioned public file contains a second platform rule set. The candidate replaces it with API declarations and generated sets referenced by vendor, plus the two device-specific Quectel and Mango mappings. Android 12 public grants and assertions remain in the stock control. They are not loaded as a second platform in the Android 14 build.
- The extension and product CIL files contain expanded platform attribute lists. Subtract inherited positive members against their original parent and retain device additions. Namespace generated extension sets to avoid collisions with unrelated Android 14 sets of the same number. Carry the Android 12 domain-except-system_server expression referenced by system_ext. The obsolete platform domains no longer require dummy definitions.
- Preserve the 4,932 Android 14 platform assertions and 189 stock system_ext, product and vendor assertions, including extended permissions. The compiler uses MLS and policy version 30. The tests check assertion preservation after renaming. No permissive domain or neverallow bypass is introduced.
- Remove four atfwd grants for generic property access, system data and the absent Mango socket. Constrain Bluetooth and proc writes to the original concrete targets so newer mappings cannot extend access to media user directories or proc_bpf. Assign the health HAL to bpfdomain for the Android 14 health BPF rule. Give Quectel its own protected hardware service label. Review health privileges and the impact on optional AT commands in source policy.
- The nine system service domains use core domains and system executable types. The four vendor control services retain separate process labels and share a single script label. USB stop gets a dedicated mixer executable type and audio device access. Review these grants against source policy and actual file contexts before promotion. A successful host compile does not establish Treble compliance, enforcement at boot or runtime registration.

## Service results

All 13 declarations in `init.fiio.common.rc` resolve to staged files. The nine previously missing paths are restored from verified stock. The shared vendor control script is retained. The staged `fiio_uninit` uses the system shell for its system domain. Two USB scripts receive argument checks. Other file bytes are unchanged. The staging tree also contains tinymix and the three related UAC2 scripts. All 73 strong imports from logsystem and 38 from tinymix have matching names and requested versions among direct ARM64 providers. Linker namespace and runtime relocation checks remain open.

The [USB replay](../tests/test-r9-candidate.py) pins each staged script by digest before passing it to the host shell. Stock can request mixer enable after an invalid rate or format. Staged parameter and full scripts now validate argument counts and the eleven supported rates. The full script accepts the six previously observed selectors and limits card indices to decimal 0 through 31 as a conservative offline bound. All eleven malformed cases exited with status 2 before any mixer call. The mock card index is 2. Neither the range nor the mock identifies the R9 card.

The 166 access checks cover init transitions, entrypoint files, shell execution, USB mixer execution, audio access and negative controls. The helper list is curated for the pinned scripts. It checks the specified system command paths, including Toybox links. It does not model PATH order, all argument branches, Binder permissions or the effects of running a command.

| Path | Result and remaining work |
| --- | --- |
| USB stop | The interpreter, mixer, direct native imports and selected audio device permissions pass. The mock mixer matched all 79 expected sequences, including the stock DSD rate adjustment. No output has been energized. |
| Factory startup and reset | Stock fiio_init can clear application data. Generic execution of pm and cmd remains denied. The identity check can request debugging. Writes to system_prop and vendor_usb_prop remain denied. Separate factory behavior from normal startup and verify persistence requirements. |
| Wi-Fi and Bluetooth restart | The factory broadcast scripts are present. Direct am and cmd execution is blocked. Validate a scoped broadcast provider before enabling these optional paths. |
| Logging and file copy | Logsystem imports resolve. The export script lacks dumpsys and logcat execution. Stock demonstration media is excluded. Check storage and log access separately. |
| Performance and USB control | The shared entrypoint passes. Performance branches write governor nodes. External CD branches use system commands and request broad device mode changes. Do not grant generic shell or device permissions. Review a constrained implementation and vendor command paths. |

Separate M2 checks remain for optional QCC and Sigma services, Quectel registration, graphics, storage, key management and migration. Keep device testing on hold.
