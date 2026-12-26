# M5.2 · Android 14 audio

**The generated client delivered 1,240 stereo PCM frames intact to an ARM32 software sink across two streams.** This is the first queue test in the [audio milestone](android-14-roadmap.md). The integrated framework still needs to deliver a known sample through AudioFlinger.

## What passed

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

## Next decision

Send a known PCM sequence from an AudioTrack through AudioFlinger in the integrated guest. Capture the negotiated format, route and frame counts at the sink. Compare the sample at unity gain with mixing and resampling accounted for. Check asynchronous callbacks where the selected stream supports them. Use staged FiiO Music for the app-level trial once framework delivery is observable. Keep physical testing on hold.
