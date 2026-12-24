# Proposed architecture

Keep the R9 kernel, DSP firmware, vendor partition, 32-bit vendor audio service, FiiO HIDL implementation, audio.primary.sdm660.so and libfiioaqm.so together. The vendor manifest declares audio 6.0 over hwbinder. The implementation exports the extra device methods on Device and PrimaryDevice.

On the framework side, retain the target Android release's Binder, AudioFlinger and policy infrastructure. Evaluate a device-specific audio client built against the exact FiiO interface, isolated from stock definitions with the same name. Preserve the on-wire descriptors. Verify factory, device, primary, stream and effect interfaces separately. Avoid loading two incompatible definitions in the same process.

Add only the controls required by measured behaviour. The Java volume path, gain on output change and USB attach logic span multiple processes. An adapter alone will not supply them. Verify permissions, audio policy, native loading and SELinux on the chosen image. No new driver is proposed.

## R9-02 · PCM verification

Preserve the vendor conversion. Supply ordinary stereo float when targeting this route. The HAL creates the four-slot container internally. Do not double-pack in a new client.

## R9-03 · HIDL prototype

The host adapter separates typed client operations and service dispatch. The native probe bridges selected payloads into actual ARM implementations. Binder, nested buffers and stream transport remain outside this model.

## R9-04 · Stream opening

The ARM64 beta proxy connects through simulated Parcel operations to the ARM32 onTransact entry. The original client and service closures run around a synthetic endpoint. Keep the stream data path as a separate milestone.

## R9-05 · Offline output transport

[R9-05](R9_05.md) connects an independent ARM64 C core to ARM32 stub code via typed operations. Two emulators share anonymous pages. The native writer runs one request at a time. A separate VM checks the HAL float path. Preserve this split as a regression harness when introducing actual Android transport.

## R9-06 · Android 14 kernel transport

The [minimal guest](R9_06.md) provides a real kernel boundary and native Android platform libraries for regression tests. A local BHwBinder service owns the context object. Each returned stream owns synchronized queues and a writer thread. Continue isolating the R9 method numbering from stock proxies.

## R9-07 · Mixed-architecture guest

[Final guest architecture](R9_07.md#final-factory-run) pairs Android 14 ARM64 platform libraries with the beta ARM32 runtime. The guest host installs the original factory as its isolated hwbinder context object. The factory opens a separately built primary HAL test module. Actual service-manager registration and vendor namespace rules remain untested.

## R9-08 · Original primary HAL

The [real module guest](R9_08.md) retains the R9-07 ARM64 client and ARM32 factory architecture with a startup-only client. The factory resolves the pinned primary module. The only modeled card uses QEMU USB with a name adapter. Real vendor namespaces, policy and the DSP remain outside this test.

## [R9-09](R9_09.md)

ARM64 API 34 client → hwbinder and FMQ → ARM32 beta HIDL service → original primary HAL and tinyalsa → simulated ALSA ioctls. Original ACDB files and loader use memory-backed guest allocations. A private binder context and absent power service limit conclusions about platform integration.
