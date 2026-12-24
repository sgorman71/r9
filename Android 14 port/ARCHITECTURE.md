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
