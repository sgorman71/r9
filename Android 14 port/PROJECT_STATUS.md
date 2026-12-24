# FiiO R9 · Android 13 and 14 feasibility

**Checkpoint R9-06 · Real Android 14 hwbinder and FMQ passed with a synthetic service. Hold physical trials.**

[Platform transport results](R9_06.md) · Two processes exchanged R9-shaped requests on an Android 14 x86-64 guest kernel. Fifty streams completed 5,000 writes with stable descriptor counts after initialization. Two additional service exits returned DEAD_OBJECT. The largest remaining transport gap is connecting the target client to the original ARM32 implementation.

[Client, FMQ and PCM evidence](R9_05.md) · Five beta request comparisons matched. The original writer transferred 8,192 stereo frames unchanged. A staged HAL conversion preserved all tested 24-bit values. Nine transport, 16 firmware and nine host tests passed.

[Stream reconstruction](OPEN_STREAM.md) · 16 firmware tests and nine earlier host tests pass. The Android 12 client and service exchange typed requests and replies with simulated transport and audio endpoint.

[HIDL prototype and evidence](HIDL_PROTOTYPE.md) · Nine host tests, ten direct mixer cases and four emulated Device-to-HAL calls passed. Check in regularly to GitHub as each milestone is verified.

[PCM packing verified in emulation](PCM_PACKING.md). The float path retained every normalized 24-bit value at the write boundary. Downstream handling remains open.

The November Android 12 beta contains a modified HIDL 6.0 interface. Both candidate Android releases assign different operations to the same transaction IDs. An unmodified client cannot safely operate this service. No finding yet requires a kernel or primary audio driver rewrite. Reusing both depends on reproducing the control protocol and the framework behaviour.

Start with [test results](TEST_RESULTS.md), [interface map](AUDIO_INTERFACES.md) and [next steps](NEXT_STEPS.md). See also [architecture](ARCHITECTURE.md), [hardware](HARDWARE_MAP.md), [blockers](KNOWN_BLOCKERS.md), [decisions](DECISIONS.md) and [recovery](RECOVERY.md).

Source baseline is the [existing investigation](https://github.com/sgorman71/r9/tree/main/Android%2014%20port). Preserve its README when merging this additive snapshot. No device changes or hardware tests. The offline ID consistency check passes. A host mock exists. The R9-05 freestanding client requires a host bridge. R9-06 runs independently in a minimal Android guest. No ROM has been built. Keep private firmware in the parent workspace.

For each checkpoint, append test inputs, commands, failures and results, revise blockers and decisions, then replace the next experiment and update this status. Preserve the prior evidence.
