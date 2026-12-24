# R9-10 · Investigate playback continuity offline

1. Trace the channel field at offset 0x78 used by the HAL at 0x4584c. Compare the low-latency speaker fixture with supported primary and headphone configurations. Record both logical channels and PCM channels. Preserve the [R9-09 regression matrix](R9_09.md#controls-and-regression-tests).
2. Require multiple contiguous writes without unsolicited reopening or repeated priming. Implement PCM timing, explicit standby and restart checks, and a missing-endpoint control. Keep numeric comparison at the ALSA boundary.
3. Investigate speaker thread lifetime and feedback devices 37c and 0p separately. Keep the beta defaults as a reference and record unresolved errors.
4. Defer physical tests. When ready, compare a read-only capture with the model before trusting routing or gain. Keep checkpoint commits on GitHub as work progresses.

# R9-09 · Model the observed sound card and calibration interface

1. Establish the actual R9 card name, codec, selected platform XML and mixer metadata from read-only evidence. Keep the Tavil identity explicitly provisional. Avoid writing mixer, DAC or gain settings.
2. Extend the [R9-08 guest](R9_08.md#simulation-priorities) with only the confirmed controls required for card and calibration discovery. Keep the original ACDB loader present. Start with CVD Version and record each subsequent request and missing interface. Treat guessed responses as experimental.
3. Require clean open, initCheck, release and repeat initialization with no host crashes or invalid joins. Retain both prior failure traces and R9-07 regression coverage. Do not infer playback readiness or flash a device. Check verified increments into GitHub.

## R9-08 plan · Initial dependency and startup tests completed

1. Inventory the pinned audio.primary.sdm660.so, its transitive dependencies, dynamic module requests, mixer and card discovery, required properties, service calls and DSP endpoints. Separate missing platform dependencies from missing physical hardware.
2. Keep the [R9-07 factory suite](R9_07.md) as a regression gate. In an isolated guest try loading the real primary module with no hardware attached and capture the first failing boundary. Document each substitute and avoid inferring physical readiness from simulated responses.
3. Track normal hwservicemanager registration, VINTF, SELinux, production namespaces and AudioFlinger integration separately. Verify mute and gain order and recovery before any physical test. Check in each verified increment.

## R9-07 plan · Factory and streams exercised, production discovery and close races still open

1. Inventory the exact ARM32 service dependencies, VNDK namespace, factory and primary-device methods needed to reach the original R9 stream stub from an ARM64 Android 14 guest. Check that the guest kernel supports 32-bit processes and Binder compatibility.
2. Reuse the [R9-06](R9_06.md) fixtures, isolating the R9 method order. Compare actual Parcel fixups and descriptors across the architecture boundary with the R9-04 and R9-05 evidence. Keep the sink synthetic and report any substitute libraries. Stop on a wire mismatch or unresolved dependency.
3. Test reconnect from a surviving client, service discovery, standby during an outstanding write and teardown races. Preserve the hardware hold until recovery, mute and per-route gain limits are verified. Check in verified increments.

## R9-06 plan · Completed with an x86-64 synthetic service

1. Build a native platform test client against Android 14 libhidlbase and libfmq with the R9 device method ordering isolated to this service. Compare the five [R9-05 fixtures](R9_05.md) on a local test service. Verify actual Binder object offsets, handle duplication and cleanup.
2. Exercise concurrent waits, short writes, standby, close, service death and reopen with a synthetic sink. Require bounded waits, no stale replies and no descriptor leaks. Stop if any sample or transaction differs.
3. Keep physical trials on hold. Verify vendor linkage, safe startup mute, route confirmation, gain limits and recovery separately. Check each verified milestone into GitHub.

## R9-04 plan · Offline client and FMQ covered in R9-05, close remains open

1. Use the same captured fixtures to exercise an independently built Android 14 HIDL client with the verified R9 method order. Compare interface tokens, transaction IDs, root lengths, child offsets and callback results with the beta. Stop if the two clients disagree.
2. Examine stream lifetime and prepareForWriting, including FMQ descriptors, event flags, frame sizes and close handling. The mock stream has no data plane.
3. Keep the physical recovery, route confirmation, mute order and gain limits on hold until independently validated. Continue committing verified checkpoints.

## R9-03 plan, steps 1 and 2 completed offline


1. Reconstruct DeviceAddress child objects, AudioConfig offsets and SourceMetadata track layout. Cross-check both architectures and include empty and nonempty metadata.
2. Exercise the original openOutputStream stub against instrumented Parcel reads with a fake stream endpoint. Verify transport failures, null stream, callback order and suggested configuration independently of the Python mock. Stop on any unresolved layout difference.
3. Trace the confirmation and per-route gain logic through JNI and audio policy. Compare master mute, selector 20 and startup behaviour. Do not infer a safe volume range from the mock.

Keep working offline. Update the KB and check in to GitHub at each verified milestone.

## Previous R9-01 and R9-02 plan, partially completed



1. Obtain FiiO's audio 6.0 interface definitions if available. Otherwise trace both sides of openOutputStream, setMasterVolumeDac, get/setCodecParam and get/setOutputState. Record types, field order, callbacks and error paths.
2. Build a host-only mock with independent expected messages derived from the original server. Check a normal PCM stream request, wrong-ID rejection, mute, route changes, service restart and unknown gain values. Never send test transactions to the R9.
3. Trace the Android 12 index conversion, output-specific limits and mute sequencing. Identify which app and service control paths are actually active on R9.

**Stop before a ROM build** if the stream request or volume and route semantics remain ambiguous. Seek vendor documentation. A pass authorises further offline investigation only. Next check target image compatibility and recovery independently.

## R9-02 · PCM verification

Add the [PCM test](PCM_PACKING.md) to client regression checks. Resolve packed-input units before enabling that route. Retain the recovery and volume safety holds.
