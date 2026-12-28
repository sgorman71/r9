# 04 · Restore the physical volume path

[Integration](00-integration.md) · [Build](01-build.md) · [Playback and status](05-playback.md)

**Open defect. The Android 14 trial produced silence at the 4.4 mm headphone jack in PO.** The next milestone is a reproducible r17 build with one owner for hardware volume. Keep listening tests on hold. The owner switched back to Android 12. Do not assume a running Android 14 instance or authorization to change slots.

## What the hardware trial established

- The [physical binding trial](../docs/android-14-handoff.md#physical-audio-binding-trial) got past the primary HAL transaction errors after replacing the audioserver preload with a scoped audio 6.0 dependency. Primary handle 10 opened 48 kHz streams. This was an initialization checkpoint. The later XMOS failed-open correction addressed a different reboot path.
- On the fourth Google trial, the player advanced and Android had an active 48 kHz track. The owner reported silence even after turning the knob up. The driver logged mode 3, balanced jack type 8, gain 2 and zero DAC indices. The software sample followed a turn back down. It cannot tell us whether the DAC moved during the earlier raise. The trial lacked the FiiO framework setter. Treat this as a confirmed integration gap and a plausible cause, with routing, mute, power and PCM still unproved.
- The XMOS serial access denial remains a separate finding. The owner attributed the relay click to audio activity and closed that item. A click does not establish audio at the jack.
- The [handoff](../docs/android-14-handoff.md) records the trial history. The [stock trace, §§8–9](research/08-controls.md) preserves instruction addresses, input hashes, gain samples and the table replay. Use addresses only after matching the exact image. The stock kernel, XMOS-fixed kernel and experimental mute kernel have different hashes.

## Contract from the encoder to the DAC

| Boundary | Preserve or verify |
|---|---|
| Input | The two stock trees assign GPIOs 8 and 9. The observed `sw_decoder` device at `sw_decode/input0` advertised Linux keys 114 and 115. Stock emits down/up key pairs for volume down/up. Android maps these to keys 25 and 24. Neither is mute. Confirm direction, repeats and events per physical detent. |
| Android routing | Keep Android as the sole index owner. PhoneWindowManager can route via direct handling, the display-off suggested stream or MediaSessionLegacyHelper. Hooking only `handleVolumeKey` misses paths. Account for remote sessions, Bluetooth absolute volume, screen state, slider input, keys and software mute. Never also count the same input in a second encoder reader. |
| Applied volume | For local music stream 3 the stock ordinary path rounds stored tenths with `(stored + 5) / 10` using integer division. **Use the applied index 0–120 directly.** Muted paths use zero. Verify that the runtime maximum is 120 steps or 1,200 internal units. Refuse an incompatible scale. |
| Native boundary | Stock uses AudioSystem → AudioFlinger → device HAL → the vendor primary → element 0 of `DAC Playback Volume`. Stock framework transaction 7 and vendor hardware transaction 2 are different namespaces. Some wrappers lose return status. An accepted Java request does not verify a mixer write. |
| Driver | At the two lookup sites `0xe03384` and `0xe033a0`, the kernel indexes one of five 121-entry tables. An earlier offline controller multiplied the applied value by ten. That bug was corrected before deployment. The mixer maximum of 255 cannot protect the lookup. Do not scale again. |

The ordinary stock device-mask test in §8.2 is broader than the Android 14 staging code. The latter admits a single exact local Android device 2, 4 or 8. These numbers are unrelated to the physical selector and jack type. In particular, Android speaker device 2 does not mean fixed line out. Require a coherent snapshot of the selected local stream, physical mode, jack state and output power. The existence of `output_mode`, `headset_type` and `dac_vol` under `/sys/devices/virtual/misc/fiio_control/` was confirmed. Shell reads were denied. Test the actual service domain under enforcing policy. A missing or unreadable state blocks a raise. A readable value can still be cached.

### Physical selector and gain

| Mode | GPIO low in stock trees | Route | Key stem or action |
|---|---:|---|---|
| 0 | 76 | PO + PRE OUT | `output_mode_po_pre`. Front and variable rear can be active together. |
| 1 | 41 | PRE OUT | `output_mod_pre`. Keep the stock spelling. |
| 2 | 34 | LO | Fixed rear output. No level restore, gain picker or variable level command. |
| 3 | 40 | PO | `output_mode_po`. Front 6.35 mm, 4.4 mm or four-pin XLR. |
| 4 | — | Initial state | Block. Stock SystemUI grouped it with PO but the driver could follow PO + PRE mute logic. |

This map assumes one stable low input. All-high can retain a previous candidate. Kernel notification can occur after switching, and one branch skips the uevent. Never use `OUTPUT_TYPE` alone as a pre-switch guard. Distinguish `HEADSET_STATE` from type 8. In mode 2 the driver starts both channels at raw code **4**, bypassing the ordinary index-zero value **255**. Android zero cannot guarantee silence there.

The gain values are 0 Low, 1 Medium, 2 High, 3 Super High and 4 Ultra High. Append `_gain` to the applicable stem. The last two gains also affect GPIO. Equal attenuation codes can yield different output levels. Keep initial requests at zero then Low. Preserve independent per-mode choices without replaying a saved nonzero level at boot, on route replacement or on recovery.

## What to build and what to reject

The [r17 stager](../scripts/r9-m6-stock-audio.py) and [R9StockAudio](../scripts/framework-guest/volume/R9StockAudio.java) at commit `c532a1f` are offline work. The following sequence describes the implementation and its remaining obligations.

1. AudioService stages 120 music steps and a default of zero. Accepted local adjustments carry one-use message tokens. Match the latest token, device, applied index and generation, then recheck the route on the handler. Reject fixed, full, absolute, muted, failed and stale raises. Invalidate pending operations on a new request, route or service death. Check the eventual live index and software attenuation independently.
2. AudioFlinger dispatches the internal `r9_local` parameter through the **existing primary** under the r17 locks. Retain the scoped translated client from [§§15–17](research/15-binder.md). Avoid the previous second factory open, the preload, global transaction remapping and any attempt to transplant Android 12 framework binaries.
3. HIDL v6 checks for a remote primary, matching vendor fingerprint, system UID and system_server domain. Confirm the domain read works from the actual caller and that the primary is initialized. UID 1000 is shared, and a process-domain check cannot identify an individual service. Verify lock ordering, death recovery, blocking and reentrancy in the built platform.
4. [The codec](../scripts/audio-guest/stock-hidl.h) uses vendor IDevice 2 for unsigned DAC index, 3 for the four gain words `(2,gain,0,0)`, and 4 to query gain selector 2 or volume selector 4. Standard floating master volume stays on translated transaction 8. [The controller](../scripts/audio-guest/stock-control.h) checks replies, zeros before gain changes, verifies readback and attempts zero on some failures. Do not retry a raise. Driver state alone cannot prove either analog channel.

### Reconcile the local draft before merging

The private working tree at the handoff contained **uncommitted** changes. Check the actual diff before editing. A fresh checkout may lack every item in this paragraph. The committed controller reads `Settings.System`. The draft reads `Settings.Secure`, publishes `r9_local_output` for display only, resets the Android index after initialization and refuses a jump above one on a new gain. Its `scripts/framework-guest/systemui/R9Level.java` prototype adds a music-row level, mode and five-choice gain menu available at zero, with LO shown as fixed. The display is an Android index, not independent DAC feedback. Verify the settings namespace against stock and use one contract for reader and writer. Verify allowed access, user switch, failed settings writes, stale display after audio death and slider changes during a route switch. Never authorize an operation from the display cache. The draft has no demonstrated full platform build or hardware acceptance. Coordinate its SystemUI and AudioService edits with [chapter 05](05-playback.md) and the build owner.

### Mute and switch failure cases

Keep the [mute-only experiment](../scripts/r9-m6-mute.py) and [older bridge](../scripts/r9-m6-volume.py) out of the installable build. The former intentionally inhibits output and cannot enable playback. The latter exercised a simulated primary. Its r29 hooks are superseded. Their fault tests remain useful.

- AW9523 low-bank pins 5, 3 and 6 cover PO select, LO switch mute and PO mute. The bank also controls gain and amplifier power. Stock PO mute can change only PO select. Unmute workers can sleep for 5 or 500 ms. Check every delayed writer after a generation change, including restart and resume.
- The DAC update may skip programming while unpowered. Writes to two clients at `0xe036a4` and `0xe036bc` may diverge. Soft mute and GPIO paths can mask errors. Simulated loss of acknowledgement after a write and stale unmute both defeated a sampled guard. Recheck actual power, both clients, mute register 7 bit 0, channel registers 0x10–0x17 and physical output independently before declaring silence.
- The aim is stock behavior. Do not deploy a permanent mute patch to diagnose a silent jack. Any inability to bound output on a route change or fault is a blocker for a listening trial.

## Acceptance and handoff

From the repository root, use the pinned fourth-trial inputs and r17 source layout in [chapter 01](01-build.md), with JDK 17 and Clang. Run offline only.

```sh
python3 -B tests/test-r9-m6-stock-audio.py inbox/m6-google/fourth inbox/m6-stock/r17
python3 -B tests/test-r9-m6-audio.py
```

The first test uses doubles, staged source checks and [605 offline DAC/gain combinations](../tests/stock-audio.cpp) with fault injection. The second checks the earlier adapter edit. Neither compiles a complete device platform or authorizes hardware tests. Do not run a live level sweep.

Hand the integrator the source revision, selected settings namespace, image identities, negative test results and an explicit list of untested routes. A separately approved hardware plan must protect all outputs, including rear lines, before changing modes. Establish startup and restart at zero and Low, no unexpected transients, safe disconnection, service death and wake, then one controlled step and a return to mute on the selected route. Correlate level, mixer, both channels and independent output evidence. Stop on any unexpected signal, ambiguous route, failed verification or loss of control. A successful result on PO cannot clear LO, PRE or simultaneous outputs.
