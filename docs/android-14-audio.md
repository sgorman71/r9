# M5.2 · Android 14 audio

**AudioFlinger delivered a known stereo sample through the scoped adapter to the ARM32 software output.** The [audio milestone](android-14-roadmap.md) remains open for app playback, volume controls and callback behavior.

## Integrated result

The ARM64 AAudio client used AudioTrack at 48 kHz stereo PCM16. AudioFlinger opened both PCM16 and packed 24-bit speaker streams. The software output accepted 2,880-byte writes on speaker handle 29, equivalent to 480 stereo frames of packed PCM24.

| Observation | Result |
|---|---|
| Before the guest policy change | AudioTrack reported 48,000 frames delivered. SELinux denied the queue descriptor transfer to audioserver, and the first `prepareForWriting` transaction failed. Repeated preparation errors followed. |
| After the change, before framework AudioService | The sink accepted a 24-bit buffer. No nonzero payload was observed. Volume range initialization errors were present. |
| After framework AudioService started | AudioTrack again reported 48,000 frames. All eight captured 32-frame excerpts matched both channels at phase zero and gain 0.023646 (about −32.5 dB). The client closed successfully. |
| Isolation | VNDK 31 mounted, SELinux enforced, zero audio adapter load or RPC errors in the final run. All four image hashes and the zero snapshot backing file passed after stopping QEMU. |

The [guest rule](../scripts/framework-guest/pcm.cil) permits audioserver to read, write, inspect and map descriptors for the existing audio HAL memory type. Opening or executing files of that type remains denied. The [policy test](../tests/test-r9-audio-policy.py) passed compiler assertions, eight audio permissions, five audio denials and all 299 existing FiiO decisions. This rule belongs to the Linux 6.12 guest. The ROM policy is unchanged.

Only 256 frames were inspected at the sink. The measured gain reflects the guest mixer. Unity gain, gapless delivery, calibrated levels and the R9 hardware path remain unverified. The guest also logged separate A2DP module and microphone mute errors. The private final serial log SHA-256 is `1f3c33924bee3e697033072ddf7897ea202d116f818a6588d5c21c7873f9fa6a`.

## Isolated queue result

The generated client delivered 1,240 stereo PCM frames intact across two streams.

The isolated ARM64 QEMU guest used real Binder and the [scoped Android 14 client binding](../scripts/audio-guest/bindings.py). The ARM32 recording service checked the following sequence.

1. Master volume 0.375 arrived at device transaction 8. In the separate untranslated control, the same request hit FiiO DAC transaction 2 and was rejected. This checks dispatch only.
2. Output open requested speaker address 2, 48 kHz, stereo PCM16. The generated stream proxy called `prepareForWriting(4, 480)` once per stream. Its callback received command, data and status descriptors with guest memory handles.
3. The [writer](../scripts/audio-guest/writer.h) sent 300 frames, then three invalid bytes, then 320 frames. The [sink](../scripts/audio-guest/sink.h) checked every valid byte against a deterministic pattern. It rejected the incomplete frame with zero bytes written. The last packet crossed the 1,920-byte ring boundary and succeeded. Each operation used Android EventFlag signaling with a five-second wait bound.
4. Both ends released their mappings and event flags. The sink closed its memory descriptors. The client closed node 105, reopened on node 106 with empty queues and a different pattern, then closed again. The original generated input and mute checks also passed.

The harness implements the [synchronized queue layout](../scripts/audio-guest/queue.h) on both sides. Android supplies the generated proxy, Binder transport and EventFlag routines. The sink supplies the error response. The test does not establish production queue interoperability, automatic proxy destruction, asynchronous stream callbacks, gain, physical routing or DAC output.

## Offline replay

Use the private M4 image and controls prepared in the [lab guide](android-14-m1-mac.md). From the repository root run

```bash
(
    set -e
    run=$PWD/scripts/audio-guest/run.sh
    cd inbox/m4-controls
    export TMPDIR="$PWD"
    bash "$run" playback ../m4/system.img
)
```

The runner pins the translated proxy hash and [extracts two hash-checked libraries](../scripts/audio-guest/stage-fmq.py) from the read-only image. It uses a temporary ramdisk, 512 MiB guest RAM and no network or attached hardware. Expect two sink reports of 620 frames each, the recovery and reopen pass line and `R9 GUEST PASS`. No partition or VNDK 31 change is required.

## Integrated playback replay

Use the same M4 controls and the pinned [framework guest tools](android-14-m1-mac.md). Choose a fresh private output directory. The observation window lasts up to 1,800 seconds.

```bash
bash scripts/framework-guest/run.sh inbox/m4 inbox/lab/tools inbox/m52/pcm pcm inbox/m4-controls/android
python3 -B tests/test-r9-startup.py inbox/m52/pcm/log
```

The guest uses the virtual display, a temporary persistent block snapshot, SELinux enforcement and read-only M4 partitions. The `pcm` profile shadows the guest's `audio.primary.sdm660.so` path with an [ARM32 monitor](../scripts/framework-guest/pcm-tap.c) before Android init runs. The monitor opens the hash-checked Android 12 default software output and forwards its writes. The vendor hardware module stays hidden. Never copy this guest overlay or its selection property to a ROM.

The [AAudio client](../scripts/framework-guest/pcm-client.c) requests shared PCM16 with MMAP disabled. It writes 100 blocks of 480 frames with a known 32-frame pattern that differs between channels. One attempt follows publication of native audio policy. A second follows publication of the framework audio service. Starting the client on a timer after audioserver launch was unreliable. The first experiment timed out waiting for AudioFlinger even though its output was open.

The [report](../scripts/framework-guest/report.py) checks the negotiated format, primary output sequence and samples observed after the software output accepted a write. The monitor logs at most eight 32-frame excerpts per format from nonzero writes. Each match requires both channels in order at a common phase and gain, within two output quantization units per sample. Inspect `pcm_samples` for gain and exact equality. The client frame counter and close result are separate evidence. A timeout or successful write alone cannot establish playback.

## Next decision

The [FiiO Music trial](android-14-music.md#m52-app-trial) confirmed speaker readback and an 8.01× reference gain change between indices 5 and 10. FiiO Music 3.3.6 launched. Resolve the guest media extractor failures and verify a short MediaPlayer WAV before repeating the full app trial. Keep physical testing on hold.
