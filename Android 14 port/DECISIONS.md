# Decisions · R9-01

1. Keep Android 12 as the working baseline. The prior successful symbol check could not detect different IPC meanings.
2. Do not spend a ROM build on comparing 13 and 14 yet. All six reviewed HIDL files match byte for byte between the two branches. This finding applies to audio 6.0 only.
3. Prefer a device-specific client prototype. Avoid replacing shared Binder or transplanting the entire Android 12 framework. Earlier substitution tests found unresolved imports in newer consumers.
4. Deprioritise fiio_init for DAC bring-up. The inspected shell script conditionally uninstalls factory apps. No DAC initialisation appeared there. USB scripts and vendor init still matter.
5. Reconsider reuse if essential operations cannot be reconstructed safely or if vendor changes prove necessary. Request the exact interface definitions from FiiO before considering a rewrite.

## R9-02 · PCM verification

Keep vendor PCM conversion intact. Add the 24-bit low-word test to future port acceptance checks. No driver rewrite is justified by S16_LE alone.

## R9-03 · HIDL prototype

Keep connector selection separate from standby. Require explicit typed translation. Maintain regular GitHub checkpoints on r9-hidl-offline. Exclude proprietary firmware.

## R9-04 · Stream opening

Require both transport status and an independently validated completion. Refuse a missing callback, unread reply field or mismatch between HAL result and stream presence. Preserve the offline harness as a regression test.

## R9-05 · Offline output transport

Keep the original writer and HAL as reuse candidates. Use the independent client as a compatibility test. Require real Binder, FMQ and lifecycle tests before claiming platform compatibility. The 64 KiB cap and eight-byte alignment are local fixture constraints.

## R9-06 · Android 14 kernel transport

Retain the Android 14 transport and FiiO driver reuse plan. The x86-64 guest demonstrates real Binder and queue mechanics with an instrumented endpoint. Defer production compatibility conclusions until the ARM64 client and original ARM32 code run together.

## R9-07 · Mixed-architecture guest

Continue evaluating the original FiiO HIDL implementation and writer. Retain the R9-specific client order and frame-count guard. The pinned C++ constructor bootstrap is test-only. Focus the next dependency check on the actual primary module. Continue checking in each verified milestone.

## R9-08 · Original primary HAL

Retain the original HAL as the test target. Separate module loading, factory initialization and playback. Preserve calibration support and investigate missing control behavior. Keep the loader-omission case solely as a comparison. Do not infer the real R9 card identity from a candidate string.

## [R9-09](R9_09.md)

Continue testing reuse of the original ARM32 HAL. Require sink-side sample checks, allocation balance and a negative control. Track continuity separately. Leave the beta speaker settings unchanged on hardware. Keep incremental GitHub checkpoints on r9-hidl-offline.
