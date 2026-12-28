# 05 · Verify playback rate, sample precision and the status bar

[Integration](00-integration.md) · [Build](01-build.md) · [Volume and output safety](04-audio-controls.md)

**No Android 14 full-resolution playback claim is supported.** A moving counter, a successful HAL open and the Android output patch each answer different questions. The owner reported a 24-bit, 44.1 kHz track playing during the temporary reader test. The idle reader check passed. There is no verified end-to-end result for that track here. An earlier active 48 kHz track and separate idle handle cannot be assigned to that exact trial without matching timestamps and a client ID.

The playback specialist owns policy, rate selection, DSP and transport evidence. The SystemUI specialist owns display and invalidation. Coordinate edits to shared staging and build files with the build owner. The physical volume owner must clear [chapter 04](04-audio-controls.md) before a listening test. Read [§§9.2–9.4](research/08-controls.md) and [§§10–14](research/10-playback.md) together. The Python replays in the latter depend on the earlier setup. **§14.3 revises the stereo candidate model in §12.3.**

## The two policies both matched the stock hashes

Android 14's `media.audio_policy` dump named **`/vendor/etc/audio_policy_configuration.xml`** as its config source. Stock Android 12 search order would favor the other file in the absence of an earlier match. Keep the stock selection conditional until captured on that OS. The Android 14 fallback was observed. Loader search, SKU, include resolution and parsing still need to be checked to explain why.

| Active profile | Android 14 trial, `/vendor/etc/` | Stock alternative, `/vendor/etc/audio/` |
|---|---|---|
| Primary and raw | PCM16 at 48 kHz | PCM16, 44.1 and 48 families through 176.4 and 192 kHz |
| Deep buffer | Packed PCM24 at 44.1 and 48 kHz | PCM16, 8_24, PCM32 and float through 705.6 and 768 kHz |
| Direct PCM | Absent | DSD_16_BIT and DSD_32_BIT only |
| Compressed offload | MP3 and selected AAC variants | No explicit active profiles |

The idle deep-buffer handle 29 showed PCM32 at 48 kHz with zero active clients. A separate 48 kHz app type 69937 was observed. Do not classify an app from those facts alone. The [policy checker](../scripts/r9-m6-audio-profiles.py) pins both hashes and accepts exactly one recognized `Config source:` line from a saved dump. Use a private raw vendor image. No device access is needed.

```sh
python3 -B scripts/r9-m6-audio-profiles.py inbox/m6-google/fourth/vendor.img
python3 -B tests/test-r9-m6-audio-profiles.py inbox/m6-google/fourth/vendor.img
```

With a saved policy dump, add `--dump path/to/dump` to the first command. A successful comparison only identifies the files. The [stager](../scripts/r9-m6-stock-audio.py) modifies a copy of the fallback. It overlays stock PCM profiles by format on `primary output`, `raw` and `deep_buffer`, preserving the existing packed 24-bit profile. It adds Wired Headphones and Wired Headset sinks with those three sources. It does not add DSD or compressed profiles. This XML is a separate staging output. A services build alone leaves the on-device vendor file unchanged. Run [the staging test](../tests/test-r9-m6-stock-audio.py) and the actual platform parser. Check real route selection including speaker because mix ports are shared. Preserve USB, Bluetooth, HDMI and offload behavior. Do not copy the entire alternative XML or infer support from commented profiles.

## Why widening the XML cannot finish this job

1. **Track and mixer.** Stock AudioTrack's `config_audio_params` can recreate a track or request rate and format changes. Stock AudioFlinger also has conditional update logic. The matching markers were missing in the GSI. The volume overlay does not implement all of this logic. Prove the fresh-track and warm-switch behavior before deciding which parts to restore. A resampler can survive a change to equal rates. A 44.1 → 48 → 44.1 path fails native-rate acceptance.
2. **Effects and HAL.** Track P2D, EQ, explicit resampling, playback speed, focus and concurrent streams separately. The stock conversion helper can retain the six common rates through 192 kHz. With EQ it can halve 352.8 and 384. It can map 705.6 and 768 to 176.4 and 192. Already matching fields can bypass the helper. The P2D branch's 176.4 kHz target is conditional. Log the actual branch and output values.
3. **Offload.** Under the stock 30-second rule, unknown duration and 29,999,999 µs fail, while 30,000,000 µs passes the duration gate alone. Effects, codec, profile, video permission and stream type can still veto. Dynamic profile discovery omits several codecs and the two highest rates. Verify the actual grant and codec rate. A player may decode to PCM.
4. **DSP processing.** `/vendor/etc/audio_output_policy.conf` selects application records independently from the Android XML. In the stock model the deep-buffer flag 8 entry is 69936, 16-bit at 48 kHz. A 32-bit mismatch can fall back to primary 69937 at 48 kHz. A speaker branch can force 48 kHz. The third word of the application record can reach Qualcomm ADM open. A high-rate frontend with 48 kHz processing is possible. Capture both the applied record and DSP acceptance.
5. **Local transport.** The ordinary stock local open helper at HAL `0x98a20–0x98a30` overrides the candidate format and channel count to four S16_LE slots. This is eight bytes per frame, just like stereo PCM32. Follow byte and channel ordering through the backend before claiming either full precision or truncation. A 32-bit container alone does not establish 32 significant bits. Distinguish packed 24-bit from 8_24.
6. **Clock.** The seven visible primary RX rate labels disagree with the numeric mapping at indices 5 and 6. The machine driver's numeric table accepts 0–14. Verify the actual mixer value and clock, including the first-user case and reuse of a shared backend. Stock `soc_i2s_use_one_line` defaults to zero. Exactly 1 can double the FPGA request. A broadcast can precede a failed PCM open. A clock request does not establish a locked clock.

Keep very high rates as later research. The modeled ordinary path at 705,600 and 768,000 Hz has 7,680 frames per updated period, 61,440 bytes per period and a two-period buffer of 122,880 bytes. A retained 20 ms period at 768,000 would reach the entire 122,880-byte period limit. The respective modeled serial clock requests are 22.5792 and 24.576 MHz. The host constraints and request paths were studied. DSP success and the physical signal remain open.

## Status indicator contract

The local draft under `scripts/framework-guest/systemui/` was uncommitted at handoff. Its `R9Playback.java` consumes playback and port callbacks. It accepts one active media player, one matching local device, one unambiguous mix-to-device patch and supported mono or stereo PCM. It hides on ambiguity, failure, service death or detach, discarding stale asynchronous results. A shell probe cannot establish that SystemUI has the same view under enforcing policy. Verify callback visibility, hidden API compatibility, service reconnection, rotation, layout clipping and multi-player changes on the actual build. Do not grant broad access to force a label.

Label the layer explicitly. `R9Pcm.java` computes **Android output PCM** payload in decimal kb/s as `Hz × channels × bits / 1000`. For stereo 44,100 Hz at 24 bits that is 2,116.8 kb/s. This is independent of compressed file bitrate, verified source resolution and final DAC precision. Never infer file properties from this number. If the UI also shows source bitrate, use a separately reliable player source, distinguish it from output, and hide unknown values. Test pause, disconnect, device change, unsupported format, mixed players, stale metadata and failure after an early rate event.

## Acceptance record for the integrator

Use known local test material. Start with 44.1 and 48 kHz, 16 and 24 significant bits, then 88.2/96 and 176.4/192. Check cold start, repeated start, cross-family switch, pause/resume and simultaneous audio. Repeat with effects disabled before comparing any processing mode. Match the timestamps and the active client across every stage.

| Evidence to return per run | Failure or unresolved condition |
|---|---|
| Build and policy hashes, selected config, physical route, player, decoder, source rate, significant bits and channels | Missing identity makes cross-run comparisons unreliable. |
| Track ID, session, active I/O handle and flags, mixer rate/format, resampling state and effects | Any rate conversion fails native rate. Unused handles do not count. |
| HAL branch, final PCM hw_params, application type and rate, DSP reply, MI2S format and clock | A request without acceptance or missing physical evidence stays unresolved. |
| Captured digital samples, alignment, packing and channel mapping, plus displayed output and stale-label checks | Compare payloads only at equivalent unpacked boundaries. Separate analog behavior from digital identity. |

The private draft `scripts/r9-m6-pcm.py` checks aligned, uncompressed stereo WAVs with identical rate, width and frame count. It compares payload bytes and identifies the first differing frame and channel. It does not decode, resample, align or undo four-slot packing. Reconstruct and validate that mapping independently before comparison. A matched fixture validates the tool. Only a matched capture supports an identity claim **at that capture point**.

Return separate verdicts for audible output, native rate, preserved precision, sample identity and status display. Record the first failing boundary and the next discriminating check. An unknown verdict in one column cannot be filled in from another.
