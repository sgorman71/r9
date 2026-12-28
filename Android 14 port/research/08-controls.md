# Physical controls and rate selection

[Port index](../README.md) · Research record

Stock evidence for [volume and gain](../04-audio-controls.md). Start the kernel and conversion checks here before replaying the [PCM calculations](10-playback.md).

## 8. Stock volume path

### 8.1 Rotary input

Rechecked the section 7.1 OTA digest and reconstructed boot and dtbo against the OTA partition hashes. The stock boot SHA-256 is `c8a914959bdaca2b58a8a18391e733c94f7deebde5f5fb770d23e8608a213411`. Kernel offsets below use the decompressed image (SHA-256 `100109d9749238d43ffdffbaaa6a5d1c7fe646c8fb24a22d749a295ce6920920`).

Both matching boot device trees specify fiio,re110_sw_decoder with gpio_down_key0 on GPIO 8, gpio_up_key0 on GPIO 9 and key_code_list [114, 115]. No replacement key_code_list appeared in dtbo. Kernel symbols and ARM64 instructions show sw_decoder_probe reading the list at 0x933c60 and registering input at 0x933e9c. The key0 tasklet calls sw_decoder_report_event at 0x9338ec.

| Combined sample at 0x933a34 | Driver event | Android mapping |
|---|---|---|
| 2 | First code, press at 0x933a58 | 114 → VOLUME_DOWN |
| 0 | Second code, press at 0x933ac0 | 115 → VOLUME_UP |
| 1 or 3 | No key0 event on this branch | No change |

The driver sends EV_KEY press, sync, release and sync. Generic.kl and gpio-keys.kl agree on both codes. This establishes a key-based path. Actual device binding, clockwise direction and events per detent need observation. Neither code is a mute command.

### 8.2 Android policy and volume index

Decoded the stock services.jar switch tables and invoke instructions. These are possible paths through the firmware. Screen state, foreground app, media session and selected route determine which runs.

- PhoneWindowManager (classes2.dex) can dispatch directly via IAudioService.handleVolumeKey at 0x1dab04. The display-off helper instead calls adjustSuggestedStreamVolume at 0x1dabc8 or 0x1dabf4. The queueing path also has MediaSessionLegacyHelper calls at 0x1d8f94 and 0x1d8fda. Remote sessions can handle volume separately.
- AudioService (classes.dex) switches at 0x3bf0cc. Android key 24 selects +1 at 0x3bf192 and 25 selects −1 at 0x3bf164. Key 164 takes a separate mute branch. These are directions, not DAC steps. The suggested stream path can consult getActiveStreamType at 0x3bd7f2 and calls adjustStreamVolume at 0x3bd890.
- The local adjustment path includes rescaleStep at 0x3bd094 and adjustIndex at 0x3bd2b0. VolumeStreamState.setIndex calls getValidIndex and stores the device-specific index at 0x3b5a6a. AudioHandler calls setDeviceVolume at 0x3b20d8, which calls applyDeviceVolume_syncVSS at 0x3c242e.
- On the ordinary local branch at 0x3b620a the applied index is integer division of (stored index + 5) by 10. The muted branch at 0x3b6190 uses zero if mIsMuted or mIsMutedInternally is true. Absolute-volume and full-volume routes have separate branches. The stored index and applied value can differ.
- At 0x3b6826–0x3b6856 only stream 3 reaches the DAC setter, with device mask d satisfying (d & 2), (d & 4), d = 0 or d = 8. The method then calls the standard stream setter. This proves neither that every turn changes the DAC nor that an applied zero guarantees analog silence.

### 8.3 Native bridge and mixer

Static trace for the verified Android 12 files. Addresses are ELF virtual addresses. Virtual calls identify a possible implementation path, conditional on the runtime objects.

| Boundary | Evidence |
|---|---|
| Java to audio client | libandroid_runtime.so moves the index to w0 and calls AudioSystem::setMasterVolumeDac at 0x16fdc0. In libaudioclient.so the entry at 0xb9c40 branches to 0x65ad0, obtains AudioFlinger and calls virtual offset 96 at 0x65b28. |
| Framework Binder | AudioFlingerClientAdapter at 0xa2838 checks the sign bit before forwarding. In audioflinger-aidl-cpp.so the setter writes int32 at 0x171c0 and uses transaction 7 at 0x1728c. Server case 7 reads int32 at 0x29310 and selects virtual offset 80. AudioFlingerServerAdapter calls offset 96 at 0xaac34. |
| AudioFlinger | The constructor installs the table at 0x108db0. Offset 96 points to 0x38640. The method checks device availability and settingsAllowed, stores the index at 0x386d8 and loops over audio devices. It passes the index to virtual offset 64 at 0x38810. The loop does not propagate that individual call's return value. |
| Audio HAL 6.0 | In libaudiohal@6.0.so the table entry at 0x2d1f8 points to 0x14f9c. The adapter forwards the integer at 0x14ffc and identifies the operation as setMasterVolumeDac. Stock hardware Binder uses transaction 2 with uint32. Framework transaction 7 and hardware transaction 2 belong to separate interfaces. |
| 32-bit vendor | In android.hardware.audio@6.0-impl.so, PrimaryDevice forwards at 0x18244. Device loads the legacy function pointer at byte offset 168 and calls it at 0x13f5c when present. |
| Primary mixer | In audio.primary.sdm660.so the HMI open function at 0x4a5a0 installs 0x4eedc at offset 168 via the store at 0x4a908. The function looks up DAC Playback Volume at 0x4eef0 and passes the unchanged index to mixer_ctl_set_value for element 0 at 0x4ef08. Lookup or write failure returns −38. |

The stock AudioSystem path sets its return value to zero at 0x65b68 after dispatch. A successful Java call cannot confirm that the mixer changed. The two vendor files above have SHA-256 values `ae93a74175603e31aa1e44452ec5943ac159f25605476e1ffe4cfee3d9156e73` and `cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78` respectively.

### 8.4 DAC control and gain tables

Kernel relocation entries at 0x1cff048–0x1cff0a8 link the DAC Playback Volume name at 0x1a55728 to the first es9038pro_dual_snd_controls entry and its put callback at 0xe046ec. That callback stores the mixer value at state offset 600 and calls es9038pro_dual_update_volume at 0xe04730. The gain control stores its selector at offset 632 and requests table selection at 0xe0487c. Hardware parameter setup also requests selection at 0xe053c4.

The initial MAX_STREAM_VOLUME array in services.jar classes.dex (payload 0x3bbecc) gives music stream 3 a maximum of 120. Audio policy and persist.config.media_vol_steps can override it. The live maximum is unknown. All five stock tables contain 121 strictly decreasing values. In a host model of the ordinary local path, 1,201 stored values per table mapped to all 121 indices without reversing direction. These are **raw codes**, with no measured dB or loudness interpretation.

| Gain selector and table suffix | Index 0 | 30 | 60 | 90 | 120 |
|---|---:|---:|---:|---:|---:|
| 0 · l | 255 | 129 | 88 | 58 | 28 |
| 1 · m | 255 | 117 | 76 | 46 | 16 |
| 2 · h | 255 | 97 | 64 | 34 | 4 |
| 3 · sh | 255 | 100 | 70 | 40 | 10 |
| 4 · uh | 255 | 94 | 64 | 34 | 4 |

The driver applies a separate gain offset (all five offsets are zero in this image), caps at the first table value and can adjust channel balance around 20. Gain selectors 3 and 4 also affect GPIO control. Equal raw codes across gains do not establish equal output levels. Section 8.5 covers the output-mode exception.

<details>
<summary>Repeat the offline table check with Python 3 and the decompressed stock file named kernel</summary>

```python
from hashlib import sha256
from pathlib import Path
from struct import unpack_from

image = Path("kernel").read_bytes()
assert sha256(image).hexdigest() == "100109d9749238d43ffdffbaaa6a5d1c7fe646c8fb24a22d749a295ce6920920"
targets = [0xe03470 + 4 * x for x in image[0x15fdb28:0x15fdb2d]]
assert targets == [0xe03470, 0xe0352c, 0xe03538, 0xe03544, 0xe03550]
assert unpack_from("<5i", image, 0x15fe4b0) == (0,) * 5
for gain, start in enumerate((0x15fdb3c, 0x15fdd20, 0x15fdf04, 0x15fe0e8, 0x15fe2cc)):
    table = unpack_from("<121i", image, start)
    assert table[0] == 255 and table[-1] >= 0
    assert all(a > b for a, b in zip(table, table[1:]))
    curve = [table[(i + 5) // 10] for i in range(1201)]
    assert len(set(curve)) == 121
    assert all(a >= b for a, b in zip(curve, curve[1:]))
    print(gain, table[::30])
```

</details>

### 8.5 Output changes, mute and the two DAC clients

**Output mode 2 bypasses the normal index lookup.** At 0xe03338–0xe03358 the driver starts both channels at raw code 4 in this mode, then continues through balance and write conditions. The ordinary index-zero table value of 255 does not describe this branch. Do not assume that setting the Android index to zero mutes this output. Section 9.1 identifies this as the likely LO position. Physical verification remains outstanding.

- **Kernel transition.** The output-mode worker passes event type 2 and the selected mode to the notifier chain. At 0xd8b700 this precedes an OUTPUT_TYPE uevent at 0xd8b73c. Another path at 0xd8b6e0 skips that uevent. Event type 2 identifies a configuration change and is distinct from the mode value.
- **Codec sequence.** The ES9038PRO notifier at 0xe03ef0 stores the new mode. At 0xe03fc8–0xe03ff0 it requests the table's first value on both channels, calls mute_all, recalculates volume and requests the first value again. Later branches can request a fade at 0xe04110 or apply calculated channel values at 0xe04160. These are conditional calls. Their timing and audible result are unknown.
- **SystemUI.** In stock SystemUI.apk classes.dex, OutputModeVolumeControler observes OUTPUT_TYPE and updates the saved mode and gain via codec selector 2. For local output it retrieves a saved volume. Modes 0, 1 and 3/4 use output_mode_po_pre, output_mod_pre and output_mode_po respectively. At 0x3e4a4a mode 2 skips the setStreamVolume call used by the other modes. The controller also consults local output state at startup. A port needs to account for this separate source of volume changes.
- **Hardware boundary.** The normal update can return without a write depending on GPIO state and a software flag. Otherwise it calls es9038pro_dual_set_volume_db at 0xe03524. That function can swap channels and checks GPIO state again. It routes one value to even registers 16–22 and the other to odd registers 17–23. With both clients present, es9038pro_dual_regmap_write calls i2c_smbus_write_byte_data at 0xe036a4 and, if successful, at 0xe036bc for the second client.

**Milestone result.** The offline trace reaches the two I²C write sites. No knob movement, mixer write, bus transfer, physical mute, gain level or safe return from a route change was observed. Keep the stock firmware in place. The Android 14 device-interface conflict in section 7.6 remains unresolved.

## 9. Output selector and sample-rate investigation

### 9.1 Physical selector map

The four physical positions and the initial software state are distinct. Both stock boot trees assign the same GPIOs. The driver reads raw levels and selects a mode on a low input. The table assumes one stable low input. GPIO numbers are controller offsets in the boot tree.

| Reported mode | Selector input | Best-supported physical interpretation | Evidence |
|---:|---|---|---|
| 0 | mode4, GPIO 76 | PO + PRE OUT, front headphones and variable rear outputs together | Kernel po_pre branch and combined SystemUI volume key |
| 1 | mode2, GPIO 41 | PRE OUT, variable rear line outputs | Kernel rear path and SystemUI output_mod_pre volume and gain |
| 2 | mode1, GPIO 34 | LO, fixed-level rear line outputs | Same rear path, fixed starting code 4 and software volume restore skipped |
| 3 | mode3, GPIO 40 | PO, front headphones | Kernel po branch and SystemUI output_mode_po |
| 4 | No dedicated input | Initial state before switch sampling | Both drivers initialize to 4. Codec mute logic defaults to po_pre while SystemUI groups 4 with PO. Do not assign this a fifth position. |

Front PO covers 6.35 mm, 4.4 mm and four-pin XLR headphone jacks. Rear outputs include RCA and balanced XLR. See the [Headfonics R9 review and I/O description](https://headfonics.com/fiio-r9-review/) and [control photograph](https://headfonics.com/wp-content/uploads/2023/12/FiiO-R9-controls.webp). These establish the connector groups. The numerical mapping is inferred from the stock firmware, not a measurement of each jack. In particular, treat mode 2 as potentially full level.

**Recheck.** Use the section 8.1 kernel. output_mode_probe binds the inputs at 0xd8b298–0xd8b424 and stores 4 at 0xd8b4f4. The worker at 0xd8b528 selects 2, 1, 3 or 0 in input order at 0xd8b59c, 0xd8b5d8, 0xd8b620 and 0xd8b660. All-high retains the previous candidate. Notification also depends on change checks. The ES9038PRO mute dispatch at 0xe0595c–0xe059c8 distinguishes combined, rear, headphone and default paths. Sections 8.4–8.5 distinguish variable PRE from fixed LO. Live selector reporting, individual rear jack enablement and transition timing remain unverified.

### 9.2 Stock Android rate matching

**The stock framework actively tries to match the track.** A rate change can cause track recreation or output parameter requests. These are conditional paths, not evidence that all streams bypass sample-rate conversion.

- In stock ARM64 libaudioclient.so, AudioTrack::start calls config_audio_params at 0x86620. The helper queries the output rate and format at 0x87050 and 0x87084. The format test at 0x870c0 admits numeric formats 1 and 3–6 to the following branch. On the ordinary non-P2D path, mismatched format or sample rate at 0x87244–0x87254 leads to createTrack_l at 0x87290. A match skips that call.
- The P2D path compares the current output with 176400 Hz at 0x870dc–0x870e8. A mismatch can trigger a parameter request and recreation at 0x8722c. The helper reads persist.sys.all.to.dsd, persist.sys.airplay.enable and output properties. Do not treat 176400 as a universal target.
- A second decision reads and clears fiio.output.device.change. With the update or device-change flag set, a mismatch or device change leads to separate sampling-rate and format requests at 0x8751c and 0x87604. The values come from the track's own rate and format fields. Android packed relocations 0xc5598 and 0xc55a0 resolve to AudioParameter::keySamplingRate and keyFormat.
- Stock ARM64 libaudioflinger.so also checks updateParams during track creation. At 0x32958–0x329f0 a disabled update or matching pair skips the writes. On mismatch the two calls at 0x32af4 and 0x32bdc use the same parameter keys (relocations 0x10cec0 and 0x10cec8). The decision includes audio focus and existing-track state.

**Android 14 control.** The corresponding GSI client lacks the config_audio_params symbol, FiiO route-change property and retrack log markers. Its AudioFlinger lacks the matching updateParams and input-config log markers. This establishes a difference in the tested builds. It does not rule out independent direct playback paths on Android 14.

### 9.3 Vendor rate selection and mixer labels

In the section 8.3 ARM32 primary HAL, the sampling_rate parameter is parsed at 0x43950–0x43960. USB has its own helper at 0x43990. The other branch calls audio_hw_convert_rample_rate at 0x43b70 (spelling in the binary). It checks P2D, EQ, resampling and route state. An explicit resample rate can replace the requested rate at 0x99bf4. The conversion helper selects a configuration rate. This does not measure the PCM samples.

**Offline test.** Evaluated the integer branches of convert_audio_sample_rate at 0x9bbfc with 19 input rates and three flag combinations, 57 cases total. All matched the expectations in the test below. Values are Hz. The columns model helper arguments, not complete player modes.

| Input | Both flags off | EQ flag only |
|---|---:|---:|
| 8000, 16000 | 48000 | 48000 |
| 11025, 22050 | 44100 | 44100 |
| 32000 | 96000 | 96000 |
| 44100, 48000, 88200, 96000, 176400, 192000 | unchanged | unchanged |
| 64000, 128000 | 192000 | 192000 |
| 352800, 384000 | unchanged | 176400, 192000 respectively |
| 705600, 768000 | 176400, 192000 respectively | 176400, 192000 respectively |
| 1411200, 1536000 | 48000 | 48000 |

The P2D flag alone returned 176400 in all 19 cases. The last row is a helper test, not a claim of playable formats.

**Mixer cross-check.** update_hw_pcm_config_params selects a rate index at 0x96b20–0x96c44 and passes it to mixer_ctl_set_value at 0x96cc8 for PRIM_MI2S_RX SampleRate. The 12 direct choices from 44100 to 1536000 match indices 3–14 in audio_machine_sdm660.ko. This is a separate check from the conversion helper. Other paths include offload and dedicated MQA, DSD and USB handling.

**Label discrepancy.** The module's primary RX control relocation at .rodata+0x1cb0 selects the enum at +0x578. It lists seven labels. Indices 5 and 6 are labeled KHZ_96 and KHZ_192, but mi2s_rx_sample_rate_put calls mi2s_get_sample_rate at .text+0x480, whose 15-entry table maps them to 88200 and 96000. Indices 7–14 have no corresponding label in that enum. Do not rely on mixer display text as a rate measurement. Runtime acceptance of those indices remains unknown.

<details>
<summary>Reproduce the rate checks in Python 3 without loading vendor code</summary>

Use the extracted vendor tree and a copy of vendor/lib/modules/audio_machine_sdm660.ko named machine.ko. Run with assertions enabled. This small interpreter reads only the two pinned ARM instruction ranges and the module table. It does not run a device service. It models positive test rates, not arbitrary ARM programs.

```python
import struct,hashlib,pathlib
def read(path,digest):
    raw=pathlib.Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==digest
    return raw
hal=read('vendor/lib/hw/audio.primary.sdm660.so','cfd5fb10824485e06bb1cf9d2d890741c8b57670809478be7ab3e2d0b2e60e78')
ko=read('machine.ko','f7a163aa28cabc348c5c99b7ce2cf0456492f6b0b18c8aefcc9313e264165eee')
rates=struct.unpack_from('<15I',ko,0x96a0+0x5d74)
def evaluate(pc,end,rate,p2d=0,eq=0):
    r={0:rate,1:p2d,2:eq}
    diff=0
    for _ in range(100):
        if pc==end:return r[8]
        if not (0x9bbfc<=pc<0x9be20 or 0x96b20<=pc<0x96c44):
            raise ValueError(hex(pc))
        w=struct.unpack_from('<I',hal,pc-4096)[0]
        pc+=4
        if not {0:diff==0,1:diff!=0,10:diff>=0,12:diff>0,13:diff<=0,14:True}[w>>28]:continue
        op=(w>>20)&255
        dst=(w>>12)&15
        src=(w>>16)&15
        imm=w&255
        shift=((w>>8)&15)*2
        value=((imm>>shift)|(imm<<(32-shift)))&0xffffffff
        if w&0xfffffff==0x12fff1e:return r[0]
        if op>>4==10:pc+=4+4*(((w&0xffffff)^0x800000)-0x800000)
        elif op==0x30:r[dst]=(src<<12)|(w&4095)
        elif op==0x34:r[dst]=(r[dst]&65535)|(((src<<12)|(w&4095))<<16)
        elif op==0x3a:r[dst]=value
        elif op==0x1a and w&0xff0==0:r[dst]=r[w&15]
        elif op==0x35:diff=r[src]-value
        elif op==0x15 and w&0xff0==0:diff=r[src]-r[w&15]
        else:raise ValueError(hex(w))
    raise ValueError('no return')
def index(rate):return evaluate(0x96b20,0x96c44,rate)
def convert(rate,p=0,e=0):return evaluate(0x9bbfc,None,rate,p,e)
for r in sorted((*rates,11025,22050,64000,128000)):
    print(r,convert(r),convert(r,0,1),convert(r,1),index(r),rates[index(convert(r))])
inputs=sorted((*rates,11025,22050,64000,128000))
expected=[48000,44100,48000,44100,96000,44100,48000,192000,88200,96000,
          192000,176400,192000,352800,384000,176400,192000,48000,48000]
assert [convert(r) for r in inputs]==expected
assert [convert(r,0,1) for r in inputs]==expected[:13]+[176400,192000]+expected[15:]
assert all(convert(r,1)==176400 for r in inputs)
assert [index(r) for r in rates[3:]]==list(range(3,15))
assert [rates[index(convert(r))] for r in inputs]==expected
```

</details>

### 9.4 Primary playback and PCM clock selection

**The local path can request both 44.1 and 48 kHz families.** The static checks trace configuration through the machine driver and codec to the FPGA write call. They do not establish the negotiated clock, a bit-perfect stream or the absence of resampling elsewhere.

1. In the section 9.3 module, the link at .rodata+0x8d40 names Primary MI2S Playback, msm-dai-q6-mi2s.0, es9038pro_dual.10-0049 and es9038pro HiFi. Its ID is 43 and the relocation at +0x8dc8 selects msm_common_be_hw_params_fixup. The jump table at .rodata+0xa8 selects .text+0x2ed0 for ID 43. This copies the first mi2s_rx_cfg rate into both rate bounds (+296 and +300), along with channel and format constraints.
2. In the section 8.1 kernel, es9038pro_dual_hw_params reads the rate at 0xe04e84 and stores it at state offset 640. If soc_i2s_use_one_line equals 1, it doubles that field at 0xe04f0c. The live flag is unknown. The driver derives sample width at 0xe04ef0. The call at 0xe053b0 supplies the resulting rate and width to fpga_config. Configuration command 1 reaches fpga_set_pcm_mode. Commands 3 and 8 use other paths. These command numbers are independent of the physical selector.
3. Evaluated the ARM64 comparisons at 0xd7f818–0xd7f92c for all 15 module table entries, assuming an accepted PCM width (16, 24 or 32). Ten select a rate byte for the FPGA write at 0xd7f930. Five reach the unsupported-rate branch at 0xd7f95c. Rates here refer to the argument reaching this helper, after any earlier changes.

| 44.1 kHz family in Hz | Code | 48 kHz family in Hz | Code |
|---:|---|---:|---|
| 44100 | 0x41 | 48000 | 0x81 |
| 88200 | 0x42 | 96000 | 0x82 |
| 176400 | 0x44 | 192000 | 0x84 |
| 352800 | 0x48 | 384000 | 0x88 |
| 705600 | 0x50 | 768000 | 0x90 |

The five unmatched inputs are 8000, 16000, 32000, 1411200 and 1536000 Hz. The section 9.3 helper can change these before this point. Similarly, a clock setting for 768000 does not imply that a player request for 768000 reaches it unchanged.

**Reporting limitation.** The path after 0xe053b0 continues to the reporting helper at 0xe053d8 without checking the FPGA return value there. The helper at 0xe05c18 formats SAMPLE_RATE from stored state and FORMAT from a flag, and sends a uevent. This is a software report. Independent clock and sample measurements would be needed to confirm bypass. No image was booted, no audio was played and no device settings were changed.
