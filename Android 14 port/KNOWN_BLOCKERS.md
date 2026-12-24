# Open issues

| Severity | Finding | Evidence needed to close |
|---|---|---|
| Stop | Standard HIDL client sends different operations | Validate request, reply, callback and error layouts against a mock with independent FiiO evidence |
| Stop | Volume and gain depend on custom calls | Establish mute, units, limits, output-specific gain and startup ordering before any energised testing |
| Stop | No demonstrated failed-boot return | See [recovery](RECOVERY.md) |
| Open | Stream and factory numbers match, types unverified | Compare flags, channel masks, audio formats, structures, shared buffers and effects |
| Open | No complete target validation | Run full VINTF, linker namespace, SELinux and partition checks for one exact image |
| Open | Sample-rate handling and DSP processing unknown | Trace standby and rate change, then independently measure bit accuracy and switching |
| Open | Some names may belong to other FiiO models | Verify each controller and property against a read-only R9 baseline |

## R9-02 · PCM verification

Remaining PCM questions include packed-helper length units, actual route selection and downstream low-word handling. See [PCM report](PCM_PACKING.md).

## R9-03 · HIDL prototype

Partial progress on request shapes and vendor setters. Stop before hardware until nested buffers, callbacks, real limits, route confirmation, mute behaviour and recovery are verified.

## R9-04 · Stream opening

Beta-to-beta request and callback agreement demonstrated offline. The Android 14 client, real Binder fixups, device endpoint, stream lifetime and FMQ remain open. No changes to the recovery or audio safety holds.

## R9-05 · Offline output transport

Selected stream serialization and PCM transfer pass offline. Real handle ownership, VINTF and service discovery, scheduling, concurrent wakeups and teardown remain unverified. The custom IDevice ordering still prevents using the stock proxy unchanged. See [next experiment](NEXT_STEPS.md).

## R9-06 · Android 14 kernel transport

Real hwbinder and FMQ transfer passed between x86-64 processes. Cross-ABI execution with FiiO code, vendor namespaces, policy, real stream state transitions and same-client reconnection are outstanding. The stable service socket observed on first allocation is documented in [R9-06](R9_06.md#stress-and-lifecycle-results).

## R9-07 · Mixed-architecture guest

The ARM64-to-ARM32 stream path now passes through the actual factory and implementation with a synthetic HAL. An oversized frame count narrows at the legacy boundary. The test guard covers it locally. Production client integration, real primary HAL loading, hardware resources, gain safety and recovery are outstanding. Only standby was overlapped with a write. Close during active I/O is untested.

## R9-08 · Original primary HAL

No clean primary-device initialization and release with the original calibration loader. With a modeled card, CVD Version was missing and ACDB failed before the server crashed. Without the loader, initCheck returned OK but release logged an invalid pthread_join. Confirm the physical card profile and reproduce with the correct controls. No defect on a physical R9 is established.

## [R9-09](R9_09.md)

Guest initialization now succeeds with the modeled card. Repeated PCM reopening adds 7,680 zero frames before each 512-frame packet. The speaker extension joins a zero thread ID with beta defaults. Speaker feedback, DSP, clocking and physical routing remain unverified.
