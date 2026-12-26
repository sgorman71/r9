# M5.1 · FiiO service integration

**Open.** The six replacement scripts and their bound commands are present in M4. The integrated guest needs additional property handling. Its successful boot does not demonstrate delivery of the six actions. Keep the [roadmap](android-14-roadmap.md#m5-priorities-and-exit-criteria) and [backlog](../backlog.md) open.

## What the existing runs establish

The [M3 recorder](android-14-partitions.md) tested six scripts against private Binder endpoints. The [M4 image](android-14-image.md) retained the scripts. The first M5.1 check asked whether missing executables, wrong service labels or changed SELinux decisions explained the remaining gap. It used the archived M5 virt control and the [second phase 1000 graphics capture](android-14-display.md#graphics-results). No fresh boot was needed.

- The control logged 21 rejected property triggers across 15 names. Those include the start properties for all six replacements. The [guest overlay](../scripts/framework-guest/lab.py) adds property contexts, policy and an inventory substitution. The combined run recorded zero such rejections. Multiple guest changes separate these captures. The M4 files themselves still lack the guest corrections.
- All 299 service and factory-probe access decisions matched M3 after compiling the combined policy with neverallow checks. The four Binder endpoints below had the expected platform labels and appeared in the service inventory. This checks lookup prerequisites. An actual transaction can still fail.
- The factory probe PID 369 and inventory helper numservice PID 637 exited successfully. Neither counts toward the six replacements. The probe was extended in the guest and numservice was replaced. The original control logged a nonzero numservice exit.

| Service | Start property | Endpoint | Integrated guest evidence and remaining check |
|---|---|---|---|
| fiio_init_service | fiio.init.service=1, also class main and a conditional post-boot start | package | PID 636 exited 0 at 196 s, long before boot completion at 4,030 s. The script returns early before boot. No evidence of package operations. Keep cleanup confined to recorder fixtures. |
| output_logs | fiio.output.logs=1 | media.audio_flinger and media.audio_policy | Only the stop action at value 0 was dispatched. Verify both dumps can complete under the service identity when a framework run is otherwise justified. |
| fiio_restart_wifi | fiio.factory.restart.wifi=1 | activity | No start observed. The original script sends the same action. Identify the intended recipient. |
| fiio_restart_bt | fiio.factory.restart.bt=1 | activity | No start observed. Separate factory broadcast delivery from Bluetooth HCI availability. |
| usbin_ctrl | fiio.sys.ctrl=3 | activity | No start observed. Check the CD consumer and state transitions using fixtures. |
| usbout_ctrl | fiio.sys.ctrl=2 | activity | No start observed. Confirm eject handling against the same consumer. |

## Receiver investigation

The [offline scanner](../scripts/r9-service-consumers.py) searched system, system_ext, product and vendor from both pinned sets. It found all three CD strings in stock FiiOMusic.apk, classes2.dex. M4 has no file named FiiOMusic.apk and no literal match for any of the five broadcast actions in the scanned files. The restart strings were absent from the scanned stock binaries too. The original stock shell scripts confirm the two sender action names.

| Input | APK | JAR | ODEX | VDEX | Shared objects |
|---|---:|---:|---:|---:|---:|
| Android 12 beta | 188 | 163 | 288 | 311 | 4,963 |
| M4 | 143 | 86 | 177 | 190 | 6,470 |

Counts cover regular files. For APK and JAR archives the scan reads AndroidManifest.xml, DEX and shared object entries. It searches UTF-8 and UTF-16LE literals. It cannot prove receiver registration, exclude dynamically built strings or cover unexamined formats, APEX payloads and apps installed later. No APK was installed or redistributed.

## Replay

Use the [private lab layout](android-14-m1-mac.md). Choose the archived log paths for the same image set. The virt profile is the earlier control, distinct from virtual. This test expects the baseline control to reproduce the original rejection. Keep each capture separate. The first two checks use the pinned resolution and the last one checks the stock and M4 partition digests.

```bash
set -euo pipefail
umask 077
python3 -B tests/test-r9-audio-policy.py inbox/final-a inbox/lab/tools/usr/bin/secilc inbox/m5
python3 -B tests/test-r9-fiio-integration.py inbox/final-a inbox/m4 inbox/m5/virt/log inbox/m5/canvas/log
python3 -B scripts/r9-service-consumers.py inbox/run1 inbox/m4 >inbox/fiio-consumers.json
```

For the original workspace use inbox/m2-tools/usr/bin/secilc and inbox/m5j/six/log for the compiler and Canvas capture respectively. The [integration test](../tests/test-r9-fiio-integration.py) checks pinned images, service scripts, command hashes, executable labels, trigger bindings, Binder names and matched PID exits. It reports unobserved starts. Passing these checks does not close M5.1.

## Next decision

The [selective candidate](android-14-fiio-candidate.md) now separates the inventory and CD changes from the emulation overlay. Verify live Android dispatch and app receipt during the next justified media test. The [Music audit](android-14-music.md) found a missing USB event source and property read gaps. Use those results before investing in virtual CD hardware. Record which actions are factory-only and which affect normal operation. Combine a safe diagnostics check with the next necessary integrated audio run. Require a consumer-side result for each claimed action. Do not trigger package deletion, change real radio state or infer hardware readiness from guest behavior.
