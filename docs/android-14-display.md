# M5 · Virtual display and display events

The isolated ARM64 guest now powers on the virtual display and reaches phases 520 and 550. In the default run the watchdog stops system_server while it waits for the default runtime permissions callback. The [extended permission probe](android-14-permissions.md#phase-600) reached phase 600 before a Keystore2 failure. A [software KeyMint guest](android-14-permissions.md#software-keymint-guest) subsequently reached System UI startup and exposed EGL context failures. M5 remains open. The [composition control](android-14-startup.md#composition-metadata-test) still reproduces the previous failure. All changes are confined to the test disk and launcher. The four [M4 images](android-14-image.md) remain read-only and VNDK 31 stays mounted under enforcing SELinux.

## What the guest provides

The [virtual display](../scripts/framework-guest/virtual-display.h) presents one internal 1280 × 720 display, a stable Binder token, 320 dpi, sRGB and a single 60 Hz mode. This is an emulated display for framework startup. It has no framebuffer output, layer compositor, EGL renderer, physical panel, touch input or hardware timing source. Unsupported operations return UNKNOWN_TRANSACTION. Keep real graphics and interactive app checks open.

The test uses the pinned Android 14 GSI libgui interface. Transaction 2 on android.gui.ISurfaceComposer creates a distinct android.gui.IDisplayEventConnection. Its first call hands the receiver both ends of a nonblocking Unix sequenced-packet socket pair as raw Binder descriptors in BitTube order. The 216-byte display events include a connection notification and monotonic VSYNC timestamps with one frame timeline. One-shot requests, periodic divisors, cancellation and latest timing queries are supported. Binder polling and event generation share a thread. Late delivery skips elapsed intervals. The service closes the retained socket and recycles the channel when Binder releases the connection.

The [separate client](../scripts/framework-guest/display-probe.h) calls the original Android libgui DisplayEventReceiver constructor, initCheck, getFd, getEvents, requestNextVsync and setVsyncRate. It verifies the connected display ID, increasing timestamps, interval and frame timeline, stops the subscription and destroys the receiver. It shares the guest service domain, so the test does not prove application-level access. No files, sockets or Binder devices are shared with the host.

## Phase 200 baseline

- The earlier guest returned UNKNOWN_TRANSACTION for event connection creation. The android.display thread then threw an exception with status -19. The virtual profile supplied the connection. Android queried display IDs, token, static and dynamic characteristics, mode ranges and brightness support.
- The first framework run published android.hardware.display.IDisplayManager. The same system_server PID progressed through WaitForDisplay, phase 100, domain verification and StartPackageManagerService. Package Manager reported 140 system packages scanned. The run ended during package initialization. It reported duplicate IDs and missing required package warnings.
- The first independent probe crashed because its C declaration passed registration flags by value. The pinned ARM64 constructor accesses the flags indirectly. The corrected probe received hotplug and three VSYNC events in two fresh guests and exited with status 0 both times. The first VSYNC was requested explicitly and the other two came from a periodic subscription. This verifies event delivery without claiming 60 Hz wall-clock performance under TCG.
- In the 900-second guest, system_server PID 1196 reached both OnBootPhase_100 and OnBootPhase_200. It scanned 140 system packages, started User Manager and continued after a watchdog WAITED_HALF warning during system provider installation. Binder listed display, activity, package, media.audio_flinger and media.audio_policy. These registrations do not establish graphics or playback functionality.
- During WindowManagerService construction, BlurController called TunnelModeEnabledListener.nativeRegister. The last logged virtual request was 44. The android.display thread threw `Couldn't addTunnelModeEnabledListener`. The main thread also logged a null pointer exception in ServiceManager.addService. PID 1196 terminated and Zygote exited. A new system_server (PID 4286) entered startup before timeout. Boot completion was never observed. All four M4 image hashes matched after shutdown. The following runs isolate this failure.
- The [host test](../tests/test-r9-virtual-display.c) checked 100 connection lifecycles, descriptor order, frame requests, missed deadlines, cancellation, peer closure, resource cleanup and parcel sizes. It passed with undefined-behavior checks enabled.

The [reporter](../scripts/framework-guest/report.py) separately records client delivery, display service discovery, same-process package scanning after the display wait, numbered phases and boot completion. Seeing a Binder name or an init service PID is insufficient to establish receiver operation. Check for later system server exits even when the display checks pass.

## Tunnel mode listener

The [listener implementation](../scripts/framework-guest/tunnel.h) uses the pinned Android 14 libgui Binder interface. ISurfaceComposer transactions 44 and 45 register and remove an ITunnelModeEnabledListener. On first registration the service sends one asynchronous Boolean callback on transaction 1. The state stays false because the guest has no tunneled video layers. This exercises the listener contract without emulating video playback.

The display service keeps one strong reference per unique listener, supports up to 16 concurrent registrations and checks for dead proxies during subsequent requests. The [host tests](../tests/test-r9-virtual-display.c) cover duplicate registration, repeated removal, invalid interfaces, failed callback delivery, capacity and reference release. The client probe checks the callback in a separate process, unregisters and exits. The reporter requires matching client and successful exit PIDs. It tracks Window Manager publication and later numbered boot phases independently.

The listener-only run registered the probe, delivered false and removed the listener. A second registration during Window Manager construction succeeded. PID 1348 then failed in DisplayContent.configureSurfaces with `Surface$OutOfResourcesException: NO_INIT` at SurfaceControl.nativeCreate. The guest lacked a composer client. This run was stopped after system_server exited. All four partition hashes matched.

## Headless surface creation

[Composer clients](../scripts/framework-guest/layers.h) use transaction 3 to open a session and client transaction 1 to create a layer. The reply gives SurfaceControl a distinct Binder handle, sequential ID, original name and default transform hint in the pinned CreateSurfaceResult layout. Names are limited to 1,023 UTF-8 bytes. The service ignores parentage, flags and metadata. It provides identity only. It does not apply layer transactions, allocate buffers, synchronize fences or draw a frame.

## Window Manager and phase 500

Two fresh guests published `window: [android.view.IWindowManager]`, logged 45 layer creations each and reached MakeDisplayReady. Both passed the separate tunnel callback and display event probes. Legacy transaction 8 still returned UNKNOWN_TRANSACTION. Neither run establishes pixel output or interactive input.

- With standard timeouts, PID 1155 reached UpdatePackagesIfNeeded. Watchdog reported the main thread blocked for 131 seconds and killed system_server. Its stack at that instant was waiting in ArtManagerLocal.onBoot for package optimization. The stack alone cannot attribute the full delay to ART.
- The virtual profile now sets `ro.hw_timeout_multiplier=10` on the guest overlay. The pinned Watchdog.run reads Build.HW_TIMEOUT_MULTIPLIER. This scales system timeouts beyond the watchdog as well, so timings cannot predict hardware performance. The watchdog stayed enabled and the guest reported `pm.dexopt.first-boot=verify`. ART logged 21 PERFORMED and 94 SKIPPED results. The main thread checker resumed after dexopt.
- PID 1294 scanned 140 system packages and logged OnBootPhase_100, OnBootPhase_200, SetWindowManagerService, WindowManagerServiceOnInitReady, MakeDisplayReady, OnBootPhase_480 and OnBootPhase_500 in order. During phase 500 the PhotonicModulator thread called LocalDisplayAdapter.BacklightAdapter, LightsService and ILights.setLightState. A ServiceSpecificException with code -2 terminated system_server. Zygote restarted. The guest never reported boot completion.
- Each run was stopped after the observed failure. All four read-only partition hashes matched. SELinux stayed enforcing and VNDK 31 remained mounted. The 32 GiB environment retained 2.2 GiB free. Vendor DSP and modem processes still crashed in emulation. No physical hardware was used.

## Virtual backlight

The [guest backlight](../scripts/framework-guest/backlight.h) exposes display brightness through the virtual ISurfaceComposer. Android can then use the display token for backlight requests without routing them to the vendor lights service. The FiiO lights implementation, RGB paths and SELinux policy are unchanged.

The pinned Android 14 interface uses transaction 48 for support, 9 for power mode and 49 for DisplayBrightness. Only the guest display token is accepted. The service retains requested brightness in memory while powered off and restores it on power-up. It treats -1 as off and accepts normalized levels from 0 to 1. Nits are uncalibrated. This model does not drive a panel, write sysfs or emulate light output.

The host test exercises off, on, doze and suspend modes, restoring brightness, separate SDR and display levels, invalid values, malformed parcels and foreign tokens. The capture test checks the calling PID in the Binder service logs against Zygote and system_server startup. A support query alone cannot pass it.

## Disposable persistent storage

The first backlight run (PID 1217) applied mode 2 and normalized brightness 0.397638. It reached TestHarnessModeService in phase 500 and failed with an invalid checksum when PersistentDataBlockService tried to read the absent block device. A development run that pre-created a device node was stopped when SELinux refused to relabel it.

The [launcher](../scripts/framework-guest/run.sh) now supplies a new 1 MiB zero disk for the virtual profile only. QEMU writes to a temporary snapshot. The [guest init script](../scripts/framework-guest/init.sh) checks the unique serial, size, writable flag and expected virtio slot before selecting the overlay. Android ueventd creates the node with owner system, mode 0600 and the stock frp_block_device type. The [overlay](../scripts/framework-guest/lab.py) points the guest property to that node. Android formats its own blank disk and performs its normal checksum checks. No physical partition, device data or real account state is used. The launcher compares the backing file with zeros and checks the M4 hashes after shutdown.

The 1,800-second run (PID 1183) scanned 140 packages, created 45 layers, applied the same brightness and completed the phase 500 callbacks. MakeWindowManagerServiceReady and MakePackageManagerServiceReady followed. Watchdog collected stacks and the process was still present when the run ended. The reporter records this progress separately from a later numbered phase. It accepts a phase start from SystemServerTiming or SystemServiceManager and excludes per-service callbacks from the numbered phase count.

## Single-slot storage and phase 550

A longer comparison (PID 1355) exposed a storage wait after phase 500. The watchdog found the main thread waiting on IVold.supportsCheckpoint during staged session restoration and the monitor thread waiting on IVold.monitor. The guest repeatedly requested IBootControl, which requires hardware absent from the single-slot lab.

The virtual overlay now omits the two boot control declarations from its copies of the vendor VINTF manifests and disables the early boot HAL startup in its init copy. This is specific to QEMU. The stock A/B manifests and service remain in the original read-only vendor image. The earlier offline compatibility results apply to those original images. The virtual profile cannot validate updates, slot switching or recovery.

In the next run vold logged that neither AIDL nor HIDL boot control was available and proceeded without the repeated requests. The same system_server (PID 1011) queried brightness support, requested ON, applied brightness 0.397638 and entered phases 520 and 550. Both SystemServerTiming and SystemServiceManager recorded the two phases. The ILights.setLightState exception did not recur. The guest created 52 layer handles. Activity Manager started a System UI process for ImageWallpaper. There was no evidence of a usable graphical session.

During phase 550 PermissionPolicyService waited on a future in grantOrUpgradeDefaultRuntimePermissionsIfNeeded for user 0. The watchdog reported a blocked main thread for 602 seconds, killed system_server and Zygote exited. The guest was stopped after the failure. Boot completion was never observed. The [PermissionController follow-up](android-14-permissions.md) traced the pending service and tested process startup.

All four M4 hashes matched after shutdown and the disposable backing file remained zero. VNDK 31 stayed mounted, SELinux was enforcing and the 32 GiB environment retained 2.1 GiB free. No physical hardware was used.

## Replay

Use the offline [startup setup](android-14-startup.md#reproduce) and the ARM64 libc from the [M4 guest runtime](android-14-image.md). The new profile checks its digest and the GSI libgui digest before compilation. Run from the repository root with an unused output path. No downloads are needed with the private inputs present.

```bash
set -e
bash scripts/framework-guest/run.sh inbox/m4 inbox/lab/tools inbox/virtual-run virtual \
    inbox/m4-controls/android/apex/com.android.runtime/lib64/bionic/libc.so
python3 -B tests/test-r9-startup.py inbox/virtual-run/log
cc -Wall -Wextra -Werror -O1 -fsanitize=undefined -fno-sanitize-recover=all \
    -ffunction-sections -Wl,--gc-sections tests/test-r9-virtual-display.c \
    -o inbox/virtual-run/display-test
inbox/virtual-run/display-test
```

The default virtual run has a 2,400-second observation limit. The capture test requires the same process to reach MakeDisplayReady, send power and brightness requests and enter a numbered phase above 500 after the callbacks. Shorter development runs used 560 seconds. Some runs overlapped on the same host, so timings are diagnostic only. The host test requires anonymous Unix socket sends. Keep the generated disks, binaries, serial captures and reports in the private inbox.

## Software Canvas guest

Use this optional probe to examine app drawing on the integrated guest. It includes the [software KeyMint setup](android-14-permissions.md#software-keymint-guest). Run from the repository root with private M4 inputs and a fresh output directory. The observation limit is 5,400 seconds. Only run the preview reader if Launcher3 posts a frame.

```bash
bash scripts/framework-guest/run.sh inbox/m4 inbox/lab/tools inbox/canvas-run virtual \
  inbox/m4-controls/android/apex/com.android.runtime/lib64/bionic/libc.so --canvas-probe
python3 -B tests/test-r9-startup.py inbox/canvas-run/log
python3 -B tests/test-r9-canvas.py
python3 -B scripts/framework-guest/canvas-frame.py inbox/canvas-run/log inbox/canvas-run/previews
```

The 56 MiB test disk holds a private copy of the pinned GSI's ARM64 libjnigraphics with a dependency on the [Canvas adapter](../scripts/framework-guest/canvas.c). Zygote preloads this library. The adapter disables ThreadedRenderer for ordinary views and registers two Surface JNI methods. Android draws with its own software Canvas into a fresh RGBA buffer on each lock. Each post detaches the Canvas, samples the pixels and releases the buffer. There is no display queue, layer blending, hardware acceleration, 32-bit adapter or persistent screen.

Explicit requests for hardware drawing can still start RenderThread. The [guest framework adaptation](../scripts/framework-guest/software-graphics.py) routes both hardware Canvas locks through lockCanvas and selects ARGB_8888 for bitmap creation from a Picture. It checks the exact input hash and updates DEX and ZIP metadata in a disposable copy. ART cannot reuse the original precompiled framework image with that copy. Allow extra startup time. The APKs stay unchanged.

The virtual composer acknowledges the legacy bootFinished call. Window Manager may force display enable after its boot animation timeout. Android sets its own boot property. After that property changes the guest shell simulates AC power, requests stay-awake mode and a one-hour screen timeout, then sends virtual wake keys at startup and after 220 seconds. These events alone establish neither foreground focus nor successful drawing.

The report counts sampled posts. It tracks a user 0 Launcher3 binding from a known system server, a QuickstepLauncher resume and a subsequent nonuniform 1280 × 720 post in that process. Check window focus separately. Inspect the actual pixels before concluding that home rendered. The first three qualifying launcher buffers can each emit a 320 × 180 RGB sample twice over serial. The reader requires all 180 rows from one PID and frame and rejects conflicting duplicates. The result is an app layer without wallpaper, status bar or navigation composition. Keep logs, PNGs and all guest binaries private.


### Graphics results

The KeyMint control recorded eight Settings and four System UI EGL context aborts. The first working software view path drew Settings FallbackHome, but the wallpaper and Launcher3 still started RenderThread. With the three framework graphics changes, ART spent longer processing packages and the 20× timeout run lost server PID 1811 to the watchdog. Only the Canvas probe uses the 32× emulation timeout and a 5,400-second observation limit. The Android watchdog remains active.

Server PID 2174 reached phase 1000. Window Manager forced display enable after the boot timeout. Android set sys.boot_completed to 1 at about 3,450 guest seconds. Settings posted a uniform frame. System UI posted two varied 922 × 1024 buffers and a 1280 × 96 buffer. No EGL initialization failure or RenderThread abort appeared. User 0 unlocked and Android selected QuickstepLauncher. The display turned off and the kernel entered suspend before a launcher frame. The run ended early. Serial output lacked the exact LockSettings and StartSystemUI sequence required by the KeyMint regression check, so that assertion failed. These results establish software drawing and framework progress only.

In the follow-up run PID 2506 reached phase 1000, Android set the boot property at 4,030 guest seconds, and user 0 unlocked. All 24 startup tests passed on this capture, including the LockSettings sequence. Settings and System UI posted software buffers with no observed EGL or RenderThread aborts. The late wake restored the backlight. The power dump showed Awake, stay-on enabled and a 3,600,000 ms screen timeout. Activity Manager requested QuickstepLauncher after binding PID 15228, but there was no confirmed resume, focused launcher window or launcher frame. The kernel entered s2idle at 4,515 seconds and the host stopped the suspended guest early.

A longer display timeout alone did not prevent kernel suspend. Before another cold boot, review how the virtual guest holds the kernel awake while Android considers the display active. Only pursue that work if it enables a needed application or FiiO integration check. This probe does not demonstrate a working R9 graphics driver.
