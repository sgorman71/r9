# R9-03 · Offline HIDL reconstruction

The Android 12 client writes an int32 handle, a 48-byte DeviceAddress with embedded data, an 88-byte AudioConfig, int32 flags, and a 16-byte SourceMetadata with embedded data. The 32-bit service reads the same sequence for IDevice 17. See [parcel trace](analysis/parcel-trace.txt).

The UI uses codec selector 2 for gain and 5 for line and balanced output changes. The balanced tile adds three to the selected index. See [UI trace](analysis/control-ui.txt). Treat these as evidence about the Java layer until lower layers are verified. No values have been sent to hardware.

## Project workflow

Maintain the engineering KB and check in regularly to GitHub at meaningful milestones. Keep the OTA, extracted firmware, private captures and device-specific personal data out of Git.

## Native mixer checks

[Java overloads](analysis/codec-overloads.txt) append two zero arguments. [The HAL selector table](analysis/codec-table.txt) independently labels 2 as DAC PO Gain and 5 as Audio POLO Mode. [Mixer probe](analysis/mixer-probe.txt) exercised ARM code at 0x49978 and the playback setter at 0x4eedc. It resolved the selector table from the APS2 relocation at 0xaf1bc and intercepted TinyALSA calls. All ten cases passed the given value unchanged to element zero. The simulated mixer always succeeded. This establishes neither safe ranges nor physical output identities. No continuity through JNI and Binder has been demonstrated.

## Run the offline prototype

From the Android 14 port directory, run the following with Python 3.12. The demo and unit tests use only the standard library and checked-in evidence. They have no device transport.

```sh
python -B prototypes/r9_audio.py
python -B -m unittest discover -s prototypes -v
```

[Example session](analysis/mock-example.txt) · [Tests](analysis/mock-tests.txt) · [Prototype](prototypes/r9_audio.py) · [Native probe](tools/mixer_probe.py)

The host client derives request field order from the ARM64 proxy writes and uses the archived client transaction IDs. The mock derives its expected reads from separate ARM32 stub instructions and uses the service jump table. The first parser counted setter replies as request arguments. The corrected parser separates directions. The model checks ten request shapes, including two standby operations that it intentionally declines to simulate.

| ID | IDevice operation | Request in order | Result payload after transport status |
|---:|---|---|---|
| 2 | setMasterVolumeDac | u32 index | Result |
| 3 | setCodecParam | u32 selector, u32 value, u32 extra, u32 extra | Result |
| 4 | getCodecParam | u32 selector | Result, three u32 |
| 8 / 9 | setMasterVolume / getMasterVolume | float / empty | Result / Result, float |
| 12 / 13 | setMasterMute / getMasterMute | bool / empty | Result / Result, bool |
| 14 / 15 | setOutputState / getOutputState | two u32 / one u32 | Result / Result, u32 |
| 17 | openOutputStream | i32, DeviceAddress, AudioConfig, i32, SourceMetadata | Result, IStreamOut, suggested AudioConfig |

The proxy writes root buffers at 0x46cd4, 0x46d18 and 0x46d54. The server reads matching sizes at 0x37cb4, 0x37ce6 and 0x37d0e. Callback types come from the dynamic symbols. The stream mock uses handle 1, flags zero, two fixture rates, a stereo mask and PCM float. DeviceAddress and SourceMetadata contain placeholders. No actual Binder object, shared memory, nested metadata, FMQ or callback wire encoding has been constructed. Suggested configs and failure responses are synthetic.

The typed host model rejects stock IDs 9 and 2 for opening a stream and setting floating-point master volume respectively. A real parcel may contain indistinguishable four-byte values with no type tags. Never rely on the service to detect collisions. Discard any plan to forward unmodified Android 13 or 14 requests directly.

## What the native probe adds

After the ten direct cases, the probe executes the primary HAL registration instructions and resolves the real function pointers. The 32-bit Device wrapper at 0x13f4c calls slot +0xa8 (0x4eedc). Its codec setter at 0x13ff8 calls slot +0xac (0x49978). Four prototype inputs were unpacked into the ARM calling convention and passed through both libraries. All returned Result 0 with intercepted mixer success. Objects were synthetic. This skips Android IPC, JNI, policy, actual mixer and hardware.

| Prototype action | Observed path | Limit |
|---|---|---|
| DAC index | ID 2 → DAC Playback Volume | No calibration or safe ceiling established |
| Headphone gain | ID 3, selector 2 → DAC PO Gain | UI also stores po_bah_gain. Physical gain values unknown |
| Line tile | ID 3, selector 5 → Audio POLO Mode | UI cycles indices 0–2 subject to a confirmation branch |
| Balanced tile | ID 3, selector 5 → Audio POLO Mode | UI toggles 0–1 then adds 3. Physical labels unverified |
| Standby | ID 14 → slot +0xc0 → 0x4f194 | References primary_stream, direct_stream, standby and forced standby. Branches include pcm_close and compress_close. Do not use for connector selection |

Master volume, DAC index, gain and EQ master gain are distinct. Mock mute is a state flag. Synthetic allowlists and route-change invalidation are safeguards for testing only. The real UI's confirmation behaviour, per-output volume recall, mute order, gain constraints, digital paths and physical knob remain unverified.

## Regenerate evidence locally

Use the verified R9-01 extraction and Python dependencies, plus Unicorn 2.1.4. Run from the parent directory. Firmware files remain local.

```sh
K="Android 14 port"
python "$K/tools/hidl_calls.py" > "$K/analysis/parcel-trace.txt"
python "$K/tools/control_dex.py" > "$K/analysis/control-ui.txt"
python "$K/tools/codec_overloads.py" > "$K/analysis/codec-overloads.txt"
python "$K/tools/codec_table.py" > "$K/analysis/codec-table.txt"
python -B "$K/tools/mixer_probe.py" > "$K/analysis/mixer-probe.txt"
```
