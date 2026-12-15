# Firmware compatibility

| R9 build | Kernel | Status |
| --- | --- | --- |
| Android 10 1.0.6, eng.FiiO.20260625.025021 | 4.14.163-perf | Android 10 builder input. Tested dynamic RGB on one device. |
| Android 10 1.0.4, eng.FiiO.20240426.210102 | 4.14.163-perf | Superseded. A shared kernel version does not imply matching code offsets. |
| Android 12 beta, eng.FiiO.20241105.121144 | 4.19.157-perf | [Offline port](../kernel/android-12/README.md) passed static review and simulation. [Hardware trial](hardware-findings.md) confirmed both lights and Symfonium playback. |

## Android 12 offline results

The supplied November 2024 beta contains both UM800x and common LED control code. Its eight-entry palette matches Android 10, but moves from decompressed kernel offset `0x16b9228` to `0x1a4d7b0`. The control flow differs. The beta builder uses separately verified instruction boundaries, registers and branch destinations.

The beta's boot partition SHA-256 is `c8a914959bdaca2b58a8a18391e733c94f7deebde5f5fb770d23e8608a213411`. Both builders rejected the other platform’s stock boot image. The shared simulator uses separate layouts for the two binaries.

Vendor configuration requests mode 0666 on both color files. We observed mode 0666, permissive SELinux and successful app writes on one R9. The beta's update timestamp predates the installed 1.0.6 release. Its package includes system_ext and low-level boot components. The [local upgrade](installation-guide.md) worked once from stock 1.0.6. Review [recovery limits](recovery.md) before proceeding. Downgrade remains untested.
