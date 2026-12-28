# M5 · Framework startup and audio routing

**Guest only.** The [first M5 runs](android-14-framework.md) stopped around preload. With the [M4 partitions](android-14-image.md) still read-only, subsequent ARM64 runs reached Android's system server, dispatched an original FiiO property action and opened a software primary output. M5 remains open. The changes live on a separate transient configuration disk.

## Zygote and the display dependency

The framework profile extends the single-slot, headless virt setup. It sets dalvik.vm.usejit to false before starting Zygote, converts xhdpi to the integer 320 and selects the vendor's default software primary module. Zygote preloaded 17,298 classes, forked PID 636 and accepted command connections. The same PID logged entry into SystemServer, read configuration and appeared in ps. The power Binder service was visible. We counted 151 failed lookups for SurfaceFlingerAIDL before the system server terminated and Zygote restarted. A fork alone is insufficient evidence of service health.

The [headless diagnostic](../scripts/framework-guest/display.c) registers both display service names using the GSI Binder NDK. In the nodisplay control it returns UNKNOWN_TRANSACTION for every graphics request. This separates service lookup from usable graphics. It provides no EGL, composition, display events or rendering. Its registration must never count as SurfaceFlinger passing. The real Qualcomm composer and allocator remain disabled for this profile.

The first run with the corrected audio path and this diagnostic created system server PID 628. The secondary 32-bit Zygote timed out suspending a JIT worker despite the false usejit property. The system server reported a secondary socket timeout, then entered SystemServer and initialized parts of ActivityManager. The display control rejected transaction 34. PID 628 subsequently died by signal 9, followed by a Zygote and audio restart. This sequence alone does not identify the sender of the signal. Several development runs overlapped under TCG, so elapsed times cannot be compared as benchmarks.

On restart, PID 1633 failed in SurfaceControl.getCompositionColorSpaces. The nodisplay replay with interpreter mode requested for both runtimes (-Xint) took 103 seconds to preload. Both Zygotes accepted command connections and PID 1145 entered SystemServer without the secondary socket timeout. The display service constructor then failed on the same null array. This separates the initial ART failure from the later graphics failure.

### Composition metadata test

The composition profile adds two replies to the [guest diagnostic](../scripts/framework-guest/display.c). The GSI libgui digest is pinned. Its ARM64 getCompositionPreference proxy selects transaction 34 at 0x15032c. The parcel writer at 0x148ff0 serializes four 32-bit fields after the size. The test supplies two sRGB and RGBA_8888 pairs. Transaction 6 returns an empty physical display list if called. The legacy interface and all other requests still return UNKNOWN_TRANSACTION.

A development run applying -Xint only to the secondary runtime reached boot phase 100 (WaitForDisplay) in PID 1165. The service accepted the color metadata, then the android.display thread failed in LocalDisplayAdapter while creating DisplayEventReceiver. The GSI createDisplayEventConnection proxy selects transaction 2 at 0x14bc08. The diagnostic lacks this operation. Android reported status -19 in the **display** path, then the process signaled itself. This is separate from the earlier audio output error. No successful default display, package startup or complete boot was observed.

The final composition replay with -Xint requested for both runtimes reproduced phase 100 and the same display event receiver failure in PID 1249. Both Zygotes accepted command connections. The 64-bit process still logged a JIT worker suspension timeout before completing preload in 131 seconds. Treat the startup improvement as intermittent. The interpreter setting alone did not eliminate this failure mode.

## FiiO property compatibility

The original vendor RC remains intact. The [disk builder](../scripts/framework-guest/lab.py) extracts all 21 affected trigger clauses, checks for 15 distinct names and adds exact system property contexts. [Guest policy](../scripts/framework-guest/framework.cil) grants vendor init read access without giving it write access. The rejected trigger count fell from 21 to zero. A guest init action set fiio.output.logs to 0 and init dispatched the original stop action from init.fiio.common.rc. This exercises the consumer without starting a recording. The other actions, including factory and radio changes, were not invoked individually. Real app writers remain unverified.

Direct factory-file access by numservice violated the combined policy's neverallow rules. Instead, the existing vendor probe checks four paths and publishes [presence flags](../scripts/framework-guest/inventory.sh). The [guest numservice](../scripts/framework-guest/numservice.sh) validates those booleans and publishes the four original pensir.check.file properties. On empty guest storage all four were false and both services exited 0. The test version omits serial and batch number export, metadata writes, ADB enablement and USB changes. It must not replace factory provisioning. Four unrelated attempts by vendor init to enable persistent logging remained denied.

The host compiled the combined test policy with neverallow assertions. Eight expected grants and ten denials were checked across the audio and property tests. No general property write permission or access to protected factory contents was added.

## Primary audio

The SDM660 backend returned -19 in the original virtual machine. QEMU has no R9 sound card. Loading the stock audio.primary.default.so software HAL allowed AudioFlinger to discover the primary module. Under the M4 preload configuration, the framework run then showed six DeviceHalHidl transaction failures, including NOT_ENOUGH_DATA and BAD_TYPE, and eight output status -19 results.

The first direct dependency experiment failed because the generated default linker namespace excluded the private r9 subdirectory. Those guest runs were stopped early. The corrected adapter names /system/lib64/hw/r9.so in its single audio 6.0 DT_NEEDED entry. This path is already permitted. The disk preserves the existing HIDL memory implementation there. The adapter and [translated client](../Android%2014%20port/research/15-binder.md#17-generated-audio-bindings-in-the-guest) are hash checked. The guest drops audioserver's preload line. The general audio library, Binder libraries, linker configuration and VNDK 31 are unchanged.

With the corrected path the same AudioFlinger process opened primary handle 10 at 48 kHz stereo PCM, reported a 480-frame HAL buffer and 960-frame normal sink buffer, started its thread and created audio patch 12 successfully. No DeviceHalHidl transaction error was seen in that capture. A2DP still returned -22 and the audio policy manager logged invalid volume ranges. The corrected output sequence repeated in the nodisplay and composition controls. Filtered service snapshots did not confirm both audio Binder registrations. This establishes software output initialization only. Playback, a working volume range, callbacks, queue transfer, teardown and the physical DAC remain unverified.

## Reproduce

Use the same [offline inputs](android-14-framework.md#replay) with the pinned lab compiler and linker. Run profiles sequentially in a fresh directory. The framework control uses the original preload. The optional direct profile changes audio selection without the display control. The nodisplay and composition profiles both use the corrected adapter and request interpreter mode for both runtimes. They differ in display metadata support. The observation window is 390 seconds per guest. Keep all captures private.

```bash
set -e
mkdir inbox/startup-replay
for profile in framework nodisplay composition; do
    bash scripts/framework-guest/run.sh inbox/m4 inbox/lab/tools "inbox/startup-replay/$profile" "$profile"
done
python3 -B tests/test-r9-startup.py inbox/startup-replay/{framework,nodisplay,composition}/log
cc -Wall -Wextra -Werror -O2 -ffunction-sections -Wl,--gc-sections tests/test-r9-display.c -o inbox/startup-replay/display-test
inbox/startup-replay/display-test
python3 -B tests/test-r9-audio-policy.py inbox/final-a inbox/m2-tools/usr/bin/secilc inbox/startup-replay
```

The [startup checks](../tests/test-r9-startup.py) distinguish fork, Java entry, termination and boot completion. They inspect the configuration disks, validate the dependency with readelf, test positive and negative inventory fixtures and require a matching primary handle, process, buffer, output thread and successful patch. A passing evidence test can coexist with later process death. Review the termination list and independent boot property before drawing any boot conclusion.

## Remaining work

The [virtual display guest](android-14-display.md) resolved event receiver initialization and reached package scanning. Require a stable system server before testing app startup. Recheck media.audio_flinger and media.audio_policy registration, volume ranges and queue teardown after the display stage. Keep the Qualcomm device path separate from the software control. Preserve VNDK 31 and enforcing SELinux. No physical trials are authorized.
