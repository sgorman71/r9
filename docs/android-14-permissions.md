# M5 · Android 14 permission controller startup

This investigation continues the [phase 550 display guest](android-14-display.md#single-slot-storage-and-phase-550). The guest uses the original PermissionController APK from the Android 14 permission APEX. It runs on ARM64 QEMU TCG with SELinux enforcing, VNDK 31, read-only M4 images and disposable data. No physical device is attached.

**Current result** · The [extended guest probe](#phase-600) completed the permission upgrade and reached phase 600. The permission-only run then crashed in LockSettings. The [software KeyMint experiment](#software-keymint-guest) reached System UI startup with the same server. M5 remains open.

## Why startup stalled

The main thread waited in PermissionPolicyService.grantOrUpgradeDefaultRuntimePermissionsIfNeeded for user 0. A watchdog sample from earlier in startup also showed contention while Package Manager updated default grants. That wait cleared before phase 550. A later sample showed the permission and process-start threads idle while the main thread waited for the callback.

Activity Manager reported a pending bind from system_server to PermissionControllerServiceImpl with no application attached. In a separate capture, PID 1193 had started System UI for ImageWallpaper. The process dump showed PermissionController on the boot hold list with PID 0 even though mProcessesReady and mSystemReady were true. Android had not completed boot. An app process starting for wallpaper does not demonstrate that PermissionController ran or the UI rendered.

The diagnostic runs used guest-local watchdog and Activity Manager output. Keep the raw logs private. Some serial captures omit lines during heavy logging. In particular, the early stack samples contain phase 500 service callbacks but lack the phase-start record. The service experiment lacks SetWindowManagerService. Those incomplete traces are useful for diagnosis and fail the corresponding strict regression checks.

## Guest experiment

An explicit background service start was rejected by Activity Manager with status 255. No background-start exemptions or permission grants were added.

The [optional activity probe](../scripts/framework-guest/permission-check.sh) tests whether starting the controller process is enough. It waits for System UI and checks for a pending user-0 controller service, an on-hold controller process with PID 0 and both readiness flags before boot completion. The guest shell requests the Manage Permissions activity once. It does not select a permission or change the service's background restrictions.

PID 1272 reached phase 550 and waited for the callback. The activity command returned 0. Activity Manager started PermissionController as PID 8303 and logged am_proc_bound for that PID. This confirms application process attachment only. It does not establish service connection, completion of the grant operation or a rendered screen. The launch timed out. Watchdog logged a 625-second main thread wait in grantOrUpgradeDefaultRuntimePermissionsIfNeeded, terminated PID 1272 and Zygote restarted. No phase 600 or boot completion was observed.

The hold explains the missing process in the control. Starting the process was insufficient to clear the callback wait. The following run isolates service publication from callback completion.

## After process attachment

In the isolated replay, system_server PID 1129 entered phase 550 and logged `Permission_callback_waiting-0`. The activity probe returned 0 and Activity Manager attached PermissionController PID 8050.

* Five snapshots of the user-0 PermissionControllerServiceImpl record showed PID 8050 serving PID 1129 with `requested=true received=true hasBound=true`. Four contained the same intact BinderProxy. Serial output interrupted one proxy line. The report treats an interrupted line as unknown. Activity Manager had received the service Binder.
* PID 8050 logged `Updating user sensitive for user 0`. In the supplied APK this message comes from a separate flags update. It cannot confirm that the grant request reached the upgrade handler.
* The same server never logged `Permission_synchronize_permissions-0`. Watchdog reported a 628-second main-thread stall and sampled `CompletableFuture.get` in `PermissionPolicyService.grantOrUpgradeDefaultRuntimePermissionsIfNeeded` at line 623. It killed PID 1129. The controller's DeadSystemException followed the server failure. The guest did not reach phase 600 or complete boot.

### Following the callback

In the supplied framework, PermissionControllerManager submits the grant request through ServiceConnector.postAsync. PermissionControllerServiceImpl invokes RuntimePermissionsUpgradeController.upgradeIfNeeded. Its completion runnable returns the result through AndroidFuture. PermissionPolicyService waits on a separate future completed by the manager's callback. On success, onStartUser proceeds to permission synchronization.

The binding was present while the server waited. This capture cannot distinguish a grant request still queued in the connector, an unfinished upgrade in the app or a result awaiting delivery. The following experiment added worker logs and Android Binder statistics to distinguish those cases.

## Worker progress

The guest shell looks up the exact user-0 package UID and requests Binder call statistics before the one-shot activity launch. The report matches the process start, attachment, worker logs and service client. It accepts complete rows only when the caller and work source both identify PermissionController. Counts are cumulative across the UID. The report keeps the largest count for each method. They are not per-request identifiers, and missing or interrupted rows cannot establish that a call never happened.

An initial run with the inventory and probe on the same shell loop returned launch status 0 but produced no controller process. That capture failed the attachment check. The probe now runs independently of the inventory, checking for the existing hold and readiness conditions every five seconds. It waits an additional 30 seconds between post-launch samples. No service-start exemption or manual permission grant was added.

With the original guest timeout multiplier of 10, server PID 1482 connected to controller PID 8564. The worker read the permission version, observed the user and preinstalled package lists and began applying migration decisions. Seven samples showed up to 66 calls to addAllowlistedRestrictedPermission. One AndroidFuture completion was visible, but the server was still waiting for the grant. Watchdog reported a 601-second stall and stopped it. The capture passed the worker check but failed the strict window check because the phase 200 start marker was absent.

## Phase 600

The opt-in probe raises the guest's Android timeout multiplier to 20 and observes up to 3,200 seconds. The watchdog stays active. This changes several Android timeouts and does not establish timing on an R9. The default virtual profile retains 10 and 2,400 seconds.

| Approximate guest seconds | Observation |
| --- | --- |
| 1,672 | Server PID 1267 waited for the user-0 grant callback. |
| 1,756 and 1,879 | Controller PID 8360 observed the user and preinstalled package lists. |
| 2,418 | PID 1267 began permission synchronization after about 746 seconds of waiting. |
| 2,502 | The same server logged Permission_onInitialized-0. |
| 2,597 | PID 1267 entered phase 600 and subsequently began app startup. |

The controller reached 89 calls to addAllowlistedRestrictedPermission and one call to setRuntimePermissionsVersion. The server's synchronization marker shows that the grant wait returned successfully. The clock estimates come from adjacent serial timestamps. The result supports slow first-boot work under emulation as a contributor to the previous watchdog failure. It still depends on the guest activity launch and has not been reproduced on the default profile.

## Lock settings failure

Activity Manager requested Settings FallbackHome. PID 1267 then reported a fatal main-thread exception during LockSettingsService.initializeSyntheticPassword. KeyStore2.getService attempted to use a null IKeystoreService interface. Zygote reported the server's termination. No boot completion was observed.

Init started keystore2 as PID 332 early in the run. Vold could not reach the maintenance service for earlyBootEnded. The guest also logged unresolved Keymaster and Gatekeeper lookups. These observations do not establish which dependency blocked registration. The next run checked service registration and the consumer separately.

## Software KeyMint guest

The opt-in `--keymint-probe` includes the permission experiment. Only the disposable QEMU overlay replaces the Qualcomm Keymaster 4.0 declaration and init service with the Android 14 GSI's software KeyMint implementation. The [small service](../scripts/framework-guest/keymint.cpp) calls the platform factory with security level SOFTWARE. Its C++ calling convention is specific to the pinned ARM64 binaries. The build checks the library hash and uses the existing hal_keymint_default_exec label. No SELinux rules, credentials or M4 partitions are modified. The launcher uses temporary data, an isolated virtual machine and the same extended observation window.

The service registered as PID 329. Keystore2 PID 326 registered its Binder interface and reported SOFTWARE for the boot-level key. Shell could list the KeyMint instance but SELinux denied shell lookup of its descriptor. The Keystore2 client logs and the separate Keystore2 service descriptor provided independent confirmation. The report recorded zero missing Keymaster lookups.

Server PID 1058 reached phase 600, logged successful synthetic password initialization for the fresh unsecured user 0, then entered StartSystemUI. This is the path that failed in PID 1267. GateKeeper was still unavailable, the StrongBox early-boot call failed and the software provider reported rollback resistance unavailable. This run cannot validate protected credentials, hardware key storage or persistence. Keep the software service confined to disposable guests.

### App startup

PID 1058 survived the 3,200-second window. The capture attributed eight EGL context aborts to Settings and four to System UI. Settings was handling FallbackHome. The captured error was `EGL_NOT_INITIALIZED`. That profile provides display events only. The [software Canvas probe](android-14-display.md#software-canvas-guest) tests app rendering separately. Launcher3 attached for TouchInteractionService, which is insufficient evidence of a displayed home screen. Bluetooth also aborted during HCI startup and the phone process timed out. Track rendering, credential services and peripheral behavior independently. No boot completion was observed in this run.

## Replay

Use the private inputs from the [virtual display setup](android-14-display.md#replay). Use `--permission-probe` for the original permission experiment or `--keymint-probe` to include software KeyMint. Both require the virtual profile. Omit the final argument for the normal guest. Use a fresh output path for each run.

```bash
bash scripts/framework-guest/run.sh inbox/m4 inbox/lab/tools inbox/permission-run virtual \
    inbox/m4-controls/android/apex/com.android.runtime/lib64/bionic/libc.so --permission-probe
python3 -B tests/test-r9-startup.py inbox/permission-run/log
python3 -B scripts/framework-guest/report.py inbox/permission-run/log
```

For the KeyMint replay, review `observed.software_keymint`, `observed.keystore_service`, `system_ui_after_locksettings_pids` and `egl_context_crashes`. The test requires matching registration and software-level logs, a nonempty Keystore2 descriptor and successful user-0 initialization followed by StartSystemUI in the same server.

The extended capture test requires a published proxy, both package sources, a permission version read and write, and the same server advancing through synchronization and a later phase. Review `permission_service_samples`, `permission_workers` and `permission_sync_after_wait_pids` to inspect that evidence.

A passing probe can accompany a failed boot. Check `locksettings_keystore_failure_pids`, `system_server_terminations` and `observed.boot_completed` separately. Replay excludes the temporary stack collection service and unsuccessful background service experiment.
