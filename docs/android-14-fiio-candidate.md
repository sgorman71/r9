# M5.1 · Selective ROM changes and Music staging

**Status.** The opt-in ROM builder now generates a filtered USB optical event source, ordered factory presence checks and narrow property contexts. The small ARM64 guest passed the recorder test. M5.1 remains open pending integrated Android init, service and app evidence. No device or USB passthrough was used.

## Candidate scope

The [builder](../scripts/r9-image.py) accepts an optional `--fiio-libc` path to the pinned ARM64 Android runtime. Without this option the M4 path stays intact. The [stager](../scripts/fiio/rom.py) applies the same changes to the verified M4 file set. The original four images remain read-only. The private stage contains ten changed or added files under rom/, their Android ownership, modes, labels and hashes in stage.json, and an unmodified APK alongside that directory. It is a review and test input, never a flash package.

| Path or behavior | Decision |
|---|---|
| Diagnostics | Keep the existing log start and stop actions. Label only fiio.output.logs as an exact 0 or 1 switch. Vendor init may observe it. No new app writer, logging request or persistent logging grant was added. |
| Inventory | After its existing pending-marker check, the vendor probe publishes four boolean presence values then a completion marker. numservice is disabled for automatic class startup. The ready trigger starts it after the probe. It validates all four values before writing any pensir result. No serial contents, metadata writes, ADB enablement or USB configuration changes are carried over from the old script. |
| CD insert and eject | A dedicated vendor process publishes a three-bit optical presence mask. Both CD scripts read the mask and check the matching character device. Insertion rechecks after the existing delay. The old shared performance selector is no longer an event channel. |
| Unverified controls | Omit the other 19 original clauses from the 21 rejected FiiO clauses. This leaves vehicle mode, USB DAC mode, radio restart, performance, factory commands, gesture and headset control paths without those triggers. The existing conditional factory-pending gate remains separate. Both the shutdown-charger action and the independent boot-time chmod of the raw block device are removed. This is not a complete review of stock boot permissions. |

No blanket guest trigger type, simulated display, KeyMint, AC state, audio substitution or timeout override is part of the candidate changes. Vehicle mode retains its existing property mapping. CD state remains private. Verify Music's real app identity, hidden API behavior and need for aggregate state before exposing any new reader. The [Music investigation](android-14-music.md) identifies separate stock producers for CD handling and USB DAC mode.

## USB trust boundary

The [ARM64 event service](../scripts/fiio/events.c) replaces the role of the missing stock UsbHostManager property writes for CD detection. Android init starts it as system in a separate vendor domain after boot completion. It subscribes to directory events before scanning the three supported slots. It rescans on sg0–sg2 creation, removal or rename, and on notification overflow. It reads fixed kernel sysfs links and SCSI type files. Only a USB path with type 5 qualifies. It never opens an sg device, passes a path from a sender into a command or accepts app broadcasts. An unchanged mask produces no additional write during a service lifetime.

The only new property write for this process is vendor.fiio.cd.mask, an exact enum from 0 through 7. Unknown values stop the consumers. The [policy](../scripts/fiio/properties.cil) keeps private slot selection separate from the CD scripts' state and the inventory probe. The compiled candidate passed the original 299 service decisions and targeted checks including denial of raw device access, generic property writes and app writes to the new controls. The two original CD scripts retain separate service identities. Rapid changes while both services are active and the actual R9 sysfs topology still need evidence.

## What ran

- Verified the pinned inputs and compared the candidate against the system and vendor population callbacks before ext4 serialization. All ten files matched byte for byte, including the ARM64 binary from the guest test. Product, system_ext and VNDK packaging remain unchanged.
- Compiled the staged policy against the resolved inputs with neverallow checks. Policy SHA-256 was `2b9fbef5300f2a59c8545a5a9586503a25a602ae6f867c2164a646c02805a5b4`.
- The isolated service guest mounted all four M4 partitions read-only and checked 134 VNDK 31 libraries for each ABI. A symlink failed the factory presence check. The synthetic USB disk and internal optical device produced mask 0. Attaching a USB optical fixture changed it to 2. The recorder saw Initializing, insert state and one insert. Repeating the script produced no duplicate. Removal restored 0 and delivered one eject. Image hashes passed before and after.
- The small guest uses Linux init, Bionic, the Android shell and a Binder recorder. It runs the event binary, invokes the changed scripts directly and uses a temporary sysfs tree with null character devices. It reports missing generated linker configuration and uses the existing test library path. It does not demonstrate enforcing Android init dispatch, production linker namespaces, real device labels, app receipt or audio playback.

Only about 1.2 GiB remained in the 32 GiB workspace. The [full two-pass image build](android-14-image.md#replay) needs 5.5 GiB free. No new partition set or full framework boot was attempted. M4 remains the pinned control. The M4-only regression runner checks its original hashes and must not be pointed at a modified candidate.

## Replay

Use the [private Linux lab](android-14-m1-mac.md) from the repository root and fresh output paths. The example compiler path matches the Mac guide. The original workspace uses inbox/m2-tools/usr/bin/secilc. Never run guest init or guest.sh on the host.

```bash
set -euo pipefail
umask 077
tools=inbox/lab/tools
libc=inbox/m4-controls/android/apex/com.android.runtime/lib64/bionic/libc.so
out=inbox/m52-music
guest=inbox/fiio-events
python3 -B scripts/fiio/rom.py inbox/run1 inbox/m4 "$tools" "$libc" "$out"
gcc -std=c11 -Wall -Wextra -Werror -O1 -fsanitize=undefined -fno-sanitize-recover=all \
  tests/test-r9-fiio-events.c -o "$out/test-events"
"$out/test-events"
bash scripts/service-guest/run.sh inbox/run1 inbox/final-a inbox/m4 "$tools" "$guest" fiio "$libc"
python3 -B tests/test-r9-fiio-rom.py inbox/run1 inbox/final-a "$out" "$tools/usr/bin/secilc" "$guest"
```

When a full candidate is justified and sufficient space is available, use the original M4 builder arguments with a fresh output directory and append `--fiio-libc "$libc"`. Keep the Music APK outside the partition build. Repeat image verification and update the candidate-specific hash checks separately.

## M5.2 handoff

The private input is `inbox/m52-music/FiiOMusic.apk`, version 3.2.3, package com.fiio.music, SHA-256 `2704b852a68bb081c9d9ded77a8167a6097c125ed6e35e7ece1962337a70d9f4`. The staging check verified the file hash. The [M5.2 trial](android-14-music.md#m52-app-trial) found that ordinary installation fails because the declared v2 signing block is missing. Keep this APK private and unchanged. The follow-up guest installed the official M/R/S release 3.3.6 as an ordinary user app and displayed its splash activity. Playback remains open. Keep physical testing on hold.
