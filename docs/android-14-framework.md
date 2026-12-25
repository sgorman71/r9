# M5 · Integrated Android 14 guest

**M5 remains open.** See the [subsequent startup tests](android-14-startup.md) for system server entry, FiiO trigger dispatch and software audio.

## First seven runs

Android init started the integrated [M4 images](android-14-image.md) in QEMU. The most capable headless run reached Zygote preload and AudioFlinger module loading. We saw no confirmed system_server, ActivityManager, PackageManager or `sys.boot_completed=1`. Keep the images offline.

## What ran

The [runner](../scripts/framework-guest/run.sh) uses ARM64 QEMU TCG, three virtual CPUs, 4 GiB of RAM and the pinned Linux 6.12.117+deb13-arm64 kernel. No network adapter, host shares, hardware passthrough or ADB connection was used. The four M4 partitions and an 8 MiB configuration disk were read-only. Writable state including /data lived in RAM. All four M4 hashes matched after testing in the original 32 GiB workspace.

A small initramfs mounts the filesystems and hands PID 1 to Android init at selinux_setup. A guest fstab, explicit FiiO common RC import for the virtual board, property observers, filtered logcat and service snapshots supply the test environment. This skips device first-stage mounting, verified boot, storage encryption and real slot management. No device policy, signing keys or firmware were changed.

Across the seven captures Android loaded SELinux policy, mounted the VNDK 31 APEX, generated linker configuration, processed both VINTF manifests and started servicemanager, hwservicemanager and vold. The factory probe and art_boot exited successfully. In the final profile the shell reported Enforcing, SDK 34 and VNDK 31. These observations cover startup only.

## Controlled comparisons

Each row adds a guest-only change to the previous profile. Serial output can interleave, and timeouts limit what can be inferred from missing events.

| Profile | Change | Observed result |
| --- | --- | --- |
| ab | Retain A/B startup with simulated suffix _a | The update verifier waited for IBootControl 23 times. The boot HAL exited with status 1 on 31 occasions. No Zygote runtime appeared. |
| single | Model one virtual system without the A/B update verifier action | Both Zygotes started. The Qualcomm composer took signal 11 and SurfaceFlinger reported no suitable EGLConfig. Zygote restarted. |
| headless | Disable startup of SurfaceFlinger, composer and display allocator | Zygote preloaded 17,298 classes. The Bluetooth audio implementation aborted with a null fast message queue read pointer in MessageQueueBase.h. Audioserver and netd exited. |
| memfd | Select memfd for shared memory | SELinux denied the audio HAL write access to memfd:MessageQueue. The 8,192-byte allocation failed and the null pointer abort recurred. netd failed to initialize BandwidthController. |
| netfilter | Add 39 kernel modules | netd failed to open netlink sockets, including for XfrmController, and exited three times. |
| audio | Add a private audio HAL file type for guest shared memory | The null pointer abort was absent in this window. netd still exited three times and the audio HAL received signal 9 during restarts. |
| virt | Add ten networking modules including XFRM user support, socket diagnostics and a dummy interface driver | No netd exit or Zygote restart was recorded. A quota socket warning remained. Zygote finished preload, then reported a thread suspension timeout involving a JIT worker. |

In virt, filtered Binder snapshots reported 16 then 30 services and confirmed vold. AudioFlinger loaded usb and r_submix interfaces. Primary returned -19 and A2DP returned -22. Neither audio Binder service was confirmed by the snapshots. Loading the USB software module involved no connected device. The guest still lacked Keymaster and Gatekeeper, qseecomd exited repeatedly and dspservice aborted in the minijail seccomp parser. Init also reported repeated signal 6 exits for cnd and ims_rtp_daemon. These are guest observations. They cannot establish behavior on the R9.

Android init rejected 21 FiiO property triggers across 15 distinct names in init.fiio.common.rc as unexported, including fiio.init.service, fiio.output.logs and fiio.sys.ctrl. The successful fiio_init_service exit in virt does not establish that these actions ran. The numservice domain encountered property socket write denials and metadata directory search denials. Its oneshot service exited with status 1. The [earlier six helper tests](android-14-partitions.md) covered controlled inputs separately.

The [experimental CIL](../scripts/framework-guest/audio.cil) applies only to audio and virt. It transitions files created by hal_audio_default on the specified tmpfs type to r9_lab_audio_tmpfs. The combined policy compiled with neverallow checks. Static checks verified read, write, getattr and map on that type, and no general tmpfs write, execution of the new type or untrusted_app write to it. This experiment does not prove successful queue transfers.

## Replay

Use the private [M4 set](android-14-image.md), [M3 lab tools](android-14-partitions.md) and [resolved policy](android-14-resolution.md). Adjust the local paths to those inputs. Run from the repository root with a fresh output parent. The A/B window lasts 100 seconds and the others last 240 seconds each. Keep the launcher unchanged during a run.

```bash
set -e
mkdir inbox/m5-replay
for profile in ab single headless memfd netfilter audio virt; do
    bash scripts/framework-guest/run.sh inbox/m4 inbox/lab/tools "inbox/m5-replay/$profile" "$profile"
done
python3 -B tests/test-r9-framework.py inbox/m5-replay/{ab,single,headless,memfd,netfilter,audio,virt}/log
python3 -B tests/test-r9-audio-policy.py inbox/final-a inbox/m2-tools/usr/bin/secilc inbox/m5-replay
```

The [reporter](../scripts/framework-guest/report.py) records the capture hash, milestones, selected services, trigger errors and failures. The [tests](../tests/test-r9-framework.py) check the evidence and configuration disks. A successful test run means the observations were collected and distinguished correctly. Boot completion requires an independent property event. Keep logs, reports and generated images private.

During harness development, editing the running launcher interrupted post-processing for netfilter and audio after QEMU timed out. Both serial logs reached about 238 guest seconds. We regenerated the reports from the retained logs and independently verified the four partition hashes. A lost memfd capture was repeated with the final launcher. Service filtering also evolved during development, so compare positive evidence within each profile and avoid interpreting missing lines as proof of absence.

## Next checks

1. Trace the Zygote fork and JIT suspension under emulation. Confirm system_server and framework Binder services independently, then require boot completion and an app launch.
2. Trace the rejected property owners, consumers and numservice access requirements before changing FiiO triggers. Investigate the DSP sandbox failure without disabling its protections.
3. Provide guest-compatible graphics and test primary audio discovery, callback delivery, queue transfers, teardown and error paths under enforcing SELinux. Real display, touch, DAC routing, physical controls, protected storage and recovery remain outside this guest.
