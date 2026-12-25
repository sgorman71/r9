# M5 · Virtual display and display events

The isolated ARM64 guest now opens Android's display event receiver and advances from WaitForDisplay through package scanning to boot phase 200. Window Manager then fails during tunnel mode listener registration. M5 remains open. The [composition control](android-14-startup.md#composition-metadata-test) still reproduces the previous failure. All changes are confined to the test disk and launcher. The four [M4 images](android-14-image.md) remain read-only and VNDK 31 stays mounted under enforcing SELinux.

## What the guest provides

The [virtual display](../scripts/framework-guest/virtual-display.h) presents one internal 1280 × 720 display, a stable Binder token, 320 dpi, sRGB and a single 60 Hz mode. This is an emulated display for framework startup. It has no framebuffer output, layer compositor, EGL renderer, physical panel, touch input or hardware timing source. Unsupported operations return UNKNOWN_TRANSACTION. Keep real graphics and interactive app checks open.

The test uses the pinned Android 14 GSI libgui interface. Transaction 2 on android.gui.ISurfaceComposer creates a distinct android.gui.IDisplayEventConnection. Its first call hands the receiver both ends of a nonblocking Unix sequenced-packet socket pair as raw Binder descriptors in BitTube order. The 216-byte display events include a connection notification and monotonic VSYNC timestamps with one frame timeline. One-shot requests, periodic divisors, cancellation and latest timing queries are supported. Binder polling and event generation share a thread. Late delivery skips elapsed intervals. The service closes the retained socket and recycles the channel when Binder releases the connection.

The [separate client](../scripts/framework-guest/display-probe.h) calls the original Android libgui DisplayEventReceiver constructor, initCheck, getFd, getEvents, requestNextVsync and setVsyncRate. It verifies the connected display ID, increasing timestamps, interval and frame timeline, stops the subscription and destroys the receiver. It shares the guest service domain, so the test does not prove application-level access. No files, sockets or Binder devices are shared with the host.

## Observations

- The earlier guest returned UNKNOWN_TRANSACTION for event connection creation. The android.display thread then threw an exception with status -19. The virtual profile supplied the connection. Android queried display IDs, token, static and dynamic characteristics, mode ranges and brightness support.
- The first framework run published android.hardware.display.IDisplayManager. The same system_server PID progressed through WaitForDisplay, phase 100, domain verification and StartPackageManagerService. Package Manager reported 140 system packages scanned. The run ended during package initialization. It reported duplicate IDs and missing required package warnings.
- The first independent probe crashed because its C declaration passed registration flags by value. The pinned ARM64 constructor accesses the flags indirectly. The corrected probe received hotplug and three VSYNC events in two fresh guests and exited with status 0 both times. The first VSYNC was requested explicitly and the other two came from a periodic subscription. This verifies event delivery without claiming 60 Hz wall-clock performance under TCG.
- In the 900-second guest, system_server PID 1196 reached both OnBootPhase_100 and OnBootPhase_200. It scanned 140 system packages, started User Manager and continued after a watchdog WAITED_HALF warning during system provider installation. Binder listed display, activity, package, media.audio_flinger and media.audio_policy. These registrations do not establish graphics or playback functionality.
- During WindowManagerService construction, BlurController called TunnelModeEnabledListener.nativeRegister. The last logged virtual request was 44. The android.display thread threw `Couldn't addTunnelModeEnabledListener`. The main thread also logged a null pointer exception in ServiceManager.addService. PID 1196 terminated and Zygote exited. A new system_server (PID 4286) entered startup before timeout. Boot completion was never observed. All four M4 image hashes matched after shutdown. Next, verify the listener transaction against the pinned libgui, implement registration and removal with initial tunnel state, then check Window Manager publication in a fresh guest.
- The [host test](../tests/test-r9-virtual-display.c) checked 100 connection lifecycles, descriptor order, frame requests, missed deadlines, cancellation, peer closure, resource cleanup and parcel sizes. It passed with undefined-behavior checks enabled.

The [reporter](../scripts/framework-guest/report.py) separately records client delivery, display service discovery, same-process package scanning after the display wait, numbered phases and boot completion. Seeing a Binder name or an init service PID is insufficient to establish receiver operation. Check for later system server exits even when the display checks pass.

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

The virtual run has a 900-second observation window. The capture test requires a later numbered phase in the same process that started Package Manager. Shorter development runs used 560 seconds. Some runs overlapped on the same host, so timings are diagnostic only. The host test requires anonymous Unix socket sends. Keep the generated disks, binaries, serial captures and reports in the private inbox.
