# Recovery hold

Source is the [previous R9 recovery log](https://github.com/sgorman71/r9/blob/main/docs/recovery.md). No device was connected for this checkpoint.

The recorded device ran Android 12 on B. A previously held Android 10. Shared data changed during migration. The old slot is an untested fallback. Bootloader Fastboot rejected RAM boot and slot selection. Recovery Fastboot accepted slot changes on prior builds. A factory reset erases data and cannot restore a kernel.

Before any trial document an independently accessible recovery path without Android or ADB, preserve verified matching images and personal backups, confirm the current device state, and demonstrate safe return. DSU availability alone is insufficient. Keep audio loads disconnected during boot tests. Validate mute, output and gain on instruments with a suitable test load before listening.

## R9-03 · HIDL prototype

Offline execution only. No R9 connection, flashing or slot changes. Existing recovery hold remains in effect.

## R9-04 · Stream opening

All stream tests ran locally against extracted firmware. No ADB, partition write, device connection or new recovery evidence.

## R9-05 · Offline output transport

All R9-05 execution used copied libraries in emulation. No partition, device setting or recovery state changed. The API 34 test ELF requires a host bridge and has no flashing procedure.

## R9-06 · Android 14 kernel transport

R9-06 boots a disposable Android emulator kernel and temporary RAM filesystem. No device partition or recovery configuration was touched. Do not deploy the test context manager on the R9.

## R9-07 · Mixed-architecture guest

The [reconnect test](R9_07.md#same-client-recovery) proves same-client recovery from a controlled guest service exit. This gives no evidence of failed-boot recovery on the R9. All ARM execution took place in QEMU with an ephemeral filesystem and no physical device access.

## R9-08 · Original primary HAL

All R9-08 module loading, calibration experiments and host failures occurred in disposable guests. Only one temporary comparison image omitted the loader. Never transfer that change to the R9. Hardware recovery and safe gain validation remain outstanding.

## [R9-09](R9_09.md)

All R9-09 changes were confined to disposable guests and host files. No physical R9 was used. Never install the adapter, artificial nodes or guest property overrides on hardware. The optional collector only reads device state.
