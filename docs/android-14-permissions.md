# M5 · Android 14 permission controller startup

This investigation continues the [phase 550 display guest](android-14-display.md#single-slot-storage-and-phase-550). The guest uses the original PermissionController APK from the Android 14 permission APEX. It runs on ARM64 QEMU TCG with SELinux enforcing, VNDK 31, read-only M4 images and disposable data. No physical device is attached.

## Why startup stalled

The main thread waited in PermissionPolicyService.grantOrUpgradeDefaultRuntimePermissionsIfNeeded for user 0. A watchdog sample from earlier in startup also showed contention while Package Manager updated default grants. That wait cleared before phase 550. A later sample showed the permission and process-start threads idle while the main thread waited for the callback.

Activity Manager reported a pending bind from system_server to PermissionControllerServiceImpl with no application attached. In a separate capture, PID 1193 had started System UI for ImageWallpaper. The process dump showed PermissionController on the boot hold list with PID 0 even though mProcessesReady and mSystemReady were true. Android had not completed boot. An app process starting for wallpaper does not demonstrate that PermissionController ran or the UI rendered.

The diagnostic runs used guest-local watchdog and Activity Manager output. Keep the raw logs private. Some serial captures omit lines during heavy logging. In particular, the early stack samples contain phase 500 service callbacks but lack the phase-start record. The service experiment lacks SetWindowManagerService. Those incomplete traces are useful for diagnosis and fail the corresponding strict regression checks.

## Guest experiment

An explicit background service start was rejected by Activity Manager with status 255. No background-start exemptions or permission grants were added.

The [optional activity probe](../scripts/framework-guest/permission-check.sh) tests whether starting the controller process is enough. It waits for System UI and checks for a pending user-0 controller service, an on-hold controller process with PID 0 and both readiness flags before boot completion. The guest shell requests the Manage Permissions activity once. It does not select a permission or change the service's background restrictions.

PID 1272 reached phase 550 and waited for the callback. The activity command returned 0. Activity Manager started PermissionController as PID 8303 and logged am_proc_bound for that PID. This confirms application process attachment only. It does not establish service connection, completion of the grant operation or a rendered screen. The launch timed out. Watchdog logged a 625-second main thread wait in grantOrUpgradeDefaultRuntimePermissionsIfNeeded, terminated PID 1272 and Zygote restarted. No phase 600 or boot completion was observed.

The hold explains the missing process in the control. Starting the process was insufficient to clear the callback wait. The next investigation should correlate the post-launch service connection with the controller's own thread stacks and the system_server callback. Keep the watchdog, SELinux and platform permission checks active.

## Replay

Use the private inputs from the [virtual display setup](android-14-display.md#replay). The final argument enables the experiment only for the virtual profile. Omit it for the normal guest. Use a fresh output path for each run.

```bash
bash scripts/framework-guest/run.sh inbox/m4 inbox/lab/tools inbox/permission-run virtual \
    inbox/m4-controls/android/apex/com.android.runtime/lib64/bionic/libc.so --permission-probe
python3 -B tests/test-r9-startup.py inbox/permission-run/log
python3 -B scripts/framework-guest/report.py inbox/permission-run/log
```

The capture checks verify the launch and matching bound event. Check permission_watchdog_pids, system_server_terminations, past_phase_550_pids and boot_completed separately. A passing probe can accompany a failed boot. The temporary stack collection service and the unsuccessful background service experiment are excluded from the replay.
