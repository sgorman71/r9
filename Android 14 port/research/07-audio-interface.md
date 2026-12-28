# Audio ABI and control transactions

[Port index](../README.md) · Research record

Read before changing the HAL adapter. Compare against the [stock controller](../04-audio-controls.md). The primary dispatch table stays in the guide index because two build scripts parse it.

## 7. Offline follow-up tests

### 7.1 Input and baseline checks

Tested from repository revision `ece76c6`. Fresh downloads matched both pinned SHA-256 values. The [FiiO beta ZIP](https://fiio-test.fiio.net/R9-A12beta-20241105.zip) matched `c99afd1758cb18f042b32329d5d80162d7d1646317f37b29d9a18594b234f10a` from [the installer](../../scripts/install.sh). Reconstructed system, vendor, product and system_ext each matched its OTA payload partition digest. The section 2 Google ZIP matched `e291b838f9e2786eb44c952ca25469745c8085cf91611397d7f620136b48c086`. Its ext4 system image identified itself as UQ1A.231205.015 and contained the 31.0 SELinux mapping, VNDK 31 and both bitnesses of libaudiohal@6.0.

Recounted all 2,394 direct imports against the 12 component summaries and all 728 unmatched references against the 11 scenarios. Counts agreed by component and consumer build. The expanded vendor table totals 31 binaries, 294 edges and 2,764 imports with zero recorded misses. This checks the consistency of the six tables. It does not rerun the prior linker simulation or establish Binder compatibility.

### 7.2 Audio HIDL 6.0 transaction comparison failed

**Stop before a generic Android 14 audio trial.** The 64-bit GSI client and 32-bit FiiO service assign different meanings to the same Binder transaction numbers. Even standard volume, mute and stream operations are affected. A wrong request may be rejected during decoding or interpreted as a different operation. No request was sent to hardware.

| Interface | Stock client vs vendor | GSI client vs vendor |
|---|---:|---:|
| IDevice | 33 of 33 agree | 1 of 25 agrees |
| IPrimaryDevice, including inherited methods | 49 of 49 agree | 1 of 41 agrees |

Only `initCheck` agrees at ID 1. The second row includes the first. Eight FiiO methods are interleaved with standard methods. An adapter would need to handle the full interface, including argument types and replies. Forwarding unknown requests or adjusting all IDs by a single offset would be unsafe.

**Method.** Compared `android.hardware.audio@6.0.so` from each system/lib64 with vendor/lib from the verified OTA. Read the transaction argument in each ARM64 BpHwDevice and BpHwPrimaryDevice proxy. Independently followed the Thumb onTransact branch tables in the 32-bit vendor library through the call relocations to named handlers. The table gives ELF virtual addresses in hex. Primary rows 1–33 also matched the separate device dispatch. No runtime namespace selection, parcel decoding, stream interfaces, effects or factory calls were tested.

| Library | SHA-256 |
|---|---|
| Stock system/lib64 | `7bf467f258ce16a7f71fc17c73bf9ecc71685a65bf1fd5d9752b3b7f4500c1b4` |
| GSI system/lib64 | `37979c197873ca7bc95dd0378051660a0b5a084e1671d9377b8a2a0aa26f3afc` |
| Stock vendor/lib | `f47cb04a799d6bd4d39e3535b59ed15b49417b1fe0477065dafdb1a7048bffa8` |

[Open the complete 49-row transaction table](../README.md#binding-table).

### 7.3 Startup and USB mixer simulation

The stock vendor file `/vendor/etc/init/hw/init.fiio.common.rc` starts `fiio_init` on `fiio.init.service=1`. That script checks a factory marker and can clear or uninstall test packages. It contains no direct mixer setup. It was inspected only. The same vendor RC grants access to DAC and output controls at boot and starts `fiio_stop_uac2.sh` on `fiio.stop.uac.user=0`. The separate `init.fiio.usb.rc` handles USB gadget setup for uac2 and uac2,adb. The GSI inventory lacks the four stock UAC2 scripts and the regular file /system/bin/tinymix.

**Host simulation.** Reviewed the four stock USB scripts and substituted a shell function that records tinymix arguments. Ran with /bin/sh, no executable search path and no device. All 79 expected command sequences matched. These are script behavior checks only.

- 11 parameter-only checks mapped 32000, 44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000, 705600 and 768000 Hz to indices 2 through 12, format 0 and channel control 3.
- 66 full checks covered the same rates with format selectors 0 through 5 and mock card 2. Selector 4 halved 176400, 352800 and 705600 before lookup. Undocumented selector 5 retained the input rate and selected mixer format 4. The final request enabled PRI_MI2S_RX Audio Mixer MultiMedia1.
- Standalone start and stop requested 1 and 0 respectively on that mixer control.

**Negative cases.** Missing arguments produced no full-script writes. With the correct argument count, 12345 Hz selected index 0 and format 99 at 44100 Hz selected format 0. Both full-script cases still requested mixer enable. The parameter-only script also requested index 0 for 12345 Hz. A replacement must reject invalid requests before any write. These observations do not establish physical sample-rate bypass or safe output.

### 7.4 Framework control paths

Decoded direct DEX invocations of android.media.AudioSystem in APKs and JARs on the stock system, system_ext and product partitions. Found 57 setter and 9 getter sites for CodecParam, including four framework forwarding calls. The GSI system scan found zero direct calls to these AudioSystem methods. Reflection, native callers, dynamically loaded code and runtime reachability are outside this count.

| Stock component | Set | Get | Examples |
|---|---:|---:|---|
| Settings | 34 | 2 | Startup audio settings, gain, filter, line volume, DAC trim |
| SystemUI | 11 | 6 | Output gains, balanced and line outputs, headset state |
| Bluetooth | 4 | 0 | A2DP sink stream handler |
| ModeSelection and Scrcpy | 3 | 0 | Audio abort delay and injected setting events |
| services.jar | 2 | 0 | USB device added and removed |
| framework.jar | 3 | 1 | AudioManager and AudioSystem forwarding |

- **Volume.** In stock services.jar classes.dex, AudioService$VolumeStreamState.setStreamVolumeIndex calls setMasterVolumeDac(index) at 0x3b684c for stream 3 when the device has bit 2 or 4 set, or equals 0 or 8. It then calls setStreamVolumeIndexAS at 0x3b6856. The GSI scan found no matching DAC call. Physical knob events and the index-to-level curve remain unverified.
- **Mute.** Both frameworks call AudioSystem.setMasterMute in setMasterMuteInternalNoCallerCheck. Section 7.2 shows why this shared Java API cannot establish correct hardware mute.
- **Gain and outputs.** GainPreferenceController.changeGainValue and GainSettingTile.changeGainValue pass selector 2. BalSettingTile and LineSettingTile use selector 5 in setOutputType. DacMasterTrimUpdateService.onCreate reads selectors 16 and 17. These values describe observed arguments only.
- **Native path.** The stock ARM64 libaudioflinger.so calls AudioSystem::setCodecParam(20, 1, 0, 0) at 0xbe16c via the PLT. The hardware meaning of selector 20 remains open. Both codec methods and setMasterVolumeDac appear in the stock 32-bit vendor audio 6.0 implementation.

<details>
<summary>Stock direct codec calls · 66 DEX byte offsets</summary>

| File | DEX | Offset | Caller | Method |
|---|---|---|---|---|
| Bluetooth.apk | classes.dex | 0x14d766 | `A2dpSinkStreamHandler.handleMessage` | setCodecParam |
| Bluetooth.apk | classes.dex | 0x14d772 | `A2dpSinkStreamHandler.handleMessage` | setCodecParam |
| Bluetooth.apk | classes.dex | 0x14d7c8 | `A2dpSinkStreamHandler.handleMessage` | setCodecParam |
| Bluetooth.apk | classes.dex | 0x14d7d0 | `A2dpSinkStreamHandler.handleMessage` | setCodecParam |
| ModeSelection.apk | classes.dex | 0x1c0844 | `Utils.setAudioAbortDelay` | setCodecParam |
| Scrcpy.apk | classes2.dex | 0x132bb4 | `AudioSettingManager.setAudioAbortDelay` | setCodecParam |
| Scrcpy.apk | classes2.dex | 0x1329b4 | `AudioSettingManager.injectSettingEvent` | setCodecParam |
| framework.jar | classes2.dex | 0x2c0cd8 | `AudioManager.setCodecParam` | setCodecParam |
| framework.jar | classes2.dex | 0x2cae3e | `AudioSystem.getCodecParam` | getCodecParam |
| framework.jar | classes2.dex | 0x2caf9e | `AudioSystem.setCodecParam` | setCodecParam |
| framework.jar | classes2.dex | 0x2cafba | `AudioSystem.setCodecParam` | setCodecParam |
| services.jar | classes2.dex | 0x2997aa | `UsbHostManager.usbDeviceAdded` | setCodecParam |
| services.jar | classes2.dex | 0x299f4e | `UsbHostManager.usbDeviceRemoved` | setCodecParam |
| Settings.apk | classes.dex | 0x3bc528 | `CommonUtils.setAudioAbortDelay` | setCodecParam |
| Settings.apk | classes.dex | 0x3bc542 | `CommonUtils.setLopoSwitchStatus` | setCodecParam |
| Settings.apk | classes.dex | 0x3bc876 | `CommonUtils.setThdC2` | setCodecParam |
| Settings.apk | classes.dex | 0x3bde92 | `RemoteUpdateSettingService.handleDacBalance` | setCodecParam |
| Settings.apk | classes.dex | 0x3bdeda | `RemoteUpdateSettingService.handleFilter` | setCodecParam |
| Settings.apk | classes.dex | 0x3bdf22 | `RemoteUpdateSettingService.handleGainValue` | setCodecParam |
| Settings.apk | classes.dex | 0x3bdfd0 | `RemoteUpdateSettingService.handleLineOutVolume` | setCodecParam |
| Settings.apk | classes.dex | 0x3be5f0 | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3be60e | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3be646 | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3be698 | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3be77c | `SettingsReceiver.initAudioSettings` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf36a | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf380 | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf396 | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf3e6 | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf3fe | `SystemTestService.TestSystemFunc` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf676 | `SystemTestService.setHdmiI2sOutput` | setCodecParam |
| Settings.apk | classes.dex | 0x3bf806 | `SystemTestService.setOutputType` | setCodecParam |
| Settings.apk | classes.dex | 0x3c31a8 | `DacMasterTrimUpdateService$1.onReceive` | setCodecParam |
| Settings.apk | classes.dex | 0x3c31e6 | `DacMasterTrimUpdateService$1.onReceive` | setCodecParam |
| Settings.apk | classes.dex | 0x3c32dc | `DacMasterTrimUpdateService.onCreate` | getCodecParam |
| Settings.apk | classes.dex | 0x3c32ec | `DacMasterTrimUpdateService.onCreate` | getCodecParam |
| Settings.apk | classes.dex | 0x3c37f0 | `DigitalFilterActivity.setFilterValue` | setCodecParam |
| Settings.apk | classes.dex | 0x3c704e | `MultiFuncButtonHandler.setSystemEq` | setCodecParam |
| Settings.apk | classes.dex | 0x3c7260 | `MultiFuncButtonHandler.updateDigitalFilter` | setCodecParam |
| Settings.apk | classes.dex | 0x3c3dea | `GainPreferenceController.changeGainValue` | setCodecParam |
| Settings.apk | classes.dex | 0x3c46e2 | `HifiBoostModePreferenceController.updateHiFiBoostMideStatus` | setCodecParam |
| Settings.apk | classes.dex | 0x3c4d50 | `LineOutVolumePreferenceController.onPreferenceChange` | setCodecParam |
| Settings.apk | classes.dex | 0x3c3b16 | `EqControlService$1.openEq` | setCodecParam |
| Settings.apk | classes.dex | 0x3c3b54 | `EqControlService$1.setEqAudioEffect` | setCodecParam |
| Settings.apk | classes.dex | 0x3c4bde | `LRBalancePreference.onDialogClosed` | setCodecParam |
| Settings.apk | classes.dex | 0x3c4c04 | `LRBalancePreference.onProgressChanged` | setCodecParam |
| Settings.apk | classes.dex | 0x3c2e18 | `DacBalanceDialogFragment.onClick` | setCodecParam |
| Settings.apk | classes.dex | 0x3c2e5c | `DacBalanceDialogFragment.onDestroy` | setCodecParam |
| Settings.apk | classes.dex | 0x3c2e80 | `DacBalanceDialogFragment.onProgressChanged` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3dd53c | `CommonUtils.setAudioAbortDelay` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3de088 | `FastChargeControler$3.run` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3de66a | `FastChargeControler.doSuperOverEarGain` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3de77c | `FastChargeControler.setFirstRunFastChargerMode` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3de836 | `FastChargeControler.showFastChargerDialog` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e3506 | `HeadsetPlugControler.start` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e4858 | `OutputModeVolumeControler.setCurrentOutputModeGain` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3e520e | `SuperOverEarGainService$3$1.run` | setCodecParam |
| SystemUI.apk | classes.dex | 0x3e53e2 | `SuperOverEarGainService$7.run` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e5970 | `SuperOverEarGainService$8.onUEvent` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e5ed4 | `SuperOverEarGainService.showSuperOverEarDialog` | getCodecParam |
| SystemUI.apk | classes.dex | 0x3e60ec | `SuperOverEarGainService.start` | setCodecParam |
| SystemUI.apk | classes.dex | 0x465d48 | `BalSettingTile$2.onClick` | setCodecParam |
| SystemUI.apk | classes.dex | 0x46eca4 | `LineSettingTile$2.onClick` | setCodecParam |
| SystemUI.apk | classes.dex | 0x466228 | `BalSettingTile.setOutputType` | setCodecParam |
| SystemUI.apk | classes.dex | 0x46caa8 | `GainSettingTile.changeGainValue` | setCodecParam |
| SystemUI.apk | classes.dex | 0x46f1cc | `LineSettingTile.setOutputType` | setCodecParam |

</details>

### 7.5 Factory and stream controls

Repeated the section 7.2 comparison for four more interfaces. The GSI and stock clients both matched the 32-bit vendor dispatch for these method IDs. The stream rows overlap. For example, setSampleRate is ID 6 on IStream, while setVolume is ID 28 on IStreamOut. The device interface must still open a stream before these controls can be used.

| Interface | IDs checked | Matching methods | Vendor dispatch location |
|---|---|---:|---|
| IDevicesFactory | 1–2 | 2 | Cases 0x42262 and 0x42272 |
| IStream | 1–26 | 26 | Table 0x5666e |
| IStreamIn | 1–35 | 35 | Table 0x5ea22 |
| IStreamOut | 1–49 | 49 | Table 0x6a46e |

**Signature control.** Compared demangled BpHw proxy `_hidl_` method signatures across all six interfaces separately for ARM32 and ARM64 using nm -DC. Within each architecture all 109 stock proxy signatures (2 + 33 + 16 + 26 + 9 + 23) matched vendor. All 101 GSI signatures (2 + 25 + 16 + 26 + 9 + 23) were present in vendor. The eight additional FiiO signatures are IDevice methods 2–7 and 14–15. This explains how shared signatures can coexist with incorrect dispatch numbers. The comparison does not verify parcel contents, callback implementations, shared memory layouts or playback.

**Follow-up.** Sections 7.6–7.8 cover request and reply serialization, effects and callbacks. Recheck the library hashes before reusing addresses. Retain the section 6 stop conditions. No device session, DSU install, slot change or listening test occurred.

### 7.6 Volume, mute and stream parcels

**Failed at the device boundary.** Rechecked the three hashes in section 7.2. Traced the Android 14 ARM64 proxy writes and reply reads against the R9 ARM32 handlers selected by the same numeric ID. Followed generated callback functions for replies. The table omits the common interface token, transport status and 32-bit result. “None” means no additional field. These are static observations of the normal paths. A mismatched request might fail before producing a reply.

| ID | GSI method | GSI request → expected extra reply | Vendor handler | Vendor reads → extra reply |
|---:|---|---|---|---|
| 2 | setMasterVolume | float → none | setMasterVolumeDac | uint32 → none |
| 3 | getMasterVolume | none → float | setCodecParam | four uint32 → none |
| 6 | setMasterMute | bool → none | setEqAudioEffect | two uint32 → none |
| 7 | getMasterMute | none → bool | setEqMasterGain | float → none |
| 9 | openOutputStream | output request → stream and config | getMasterVolume | none → float |
| 10 | openInputStream | input request → stream and config | setMicMute | bool → none |

A four-byte float and a four-byte DAC index have different meanings. The setter result shape alone cannot demonstrate a correct volume change. The stream request at ID 9 cannot obtain a stream handle from the volume getter.

**Control by method name.** Vendor IDs 8, 9, 12 and 13 have the expected float and bool master volume and mute shapes. Vendor IDs 17 and 18 match the GSI stream methods on the following outer fields in order. Both requests carry an int32 handle, 48-byte DeviceAddress, 88-byte AudioConfig, int32 flags and 16-byte metadata header (source for output, sink for input). Both successful replies carry a result, stream Binder reference and 88-byte AudioConfig. Embedded metadata contents, error paths and runtime behavior remain unverified.

**Audit locations.** In the section 7.2 binaries, inspect the Parcel calls in BpHwDevice and BnHwDevice and follow the callback function objects. GSI getter reply readers start at 0x5f7ec and 0x5f93c, vendor writers at 0x3ecdc and 0x3eed4. GSI output and input reply readers start at 0x5fbe4 and 0x5ff84, vendor writers at 0x3f1c8 and 0x3f320. The respective 88-byte reply buffer calls are at 0x5fd4c, 0x600ec, 0x3f27e and 0x3f3d6.

### 7.7 Effects dispatch

**Matched for the tested method IDs.** Compared the stock and GSI ARM64 BpHw proxy transaction arguments with the 32-bit vendor BnHw handlers in android.hardware.audio.effect@6.0.so. Followed the factory branches and the twelve Thumb dispatch tables to the named handlers. All 416 entries agreed across 13 interfaces. This includes the same 28 IEffect methods in each of 11 derived interfaces. There were 108 distinct proxy signatures, which also agreed across stock, GSI and vendor in separate ARM32 and ARM64 comparisons. Buffer callbacks are counted separately.

| Interface | Matching IDs | Vendor onTransact VA |
|---|---:|---|
| IEffectsFactory | 1–3 | 0x81f84 |
| IEffect | 1–28 | 0x776fc |
| IAcousticEchoCancelerEffect | 1–30 | 0x543d0 |
| IAutomaticGainControlEffect | 1–36 | 0x5d0f8 |
| IBassBoostEffect | 1–31 | 0x64cb0 |
| IDownmixEffect | 1–30 | 0x6ba0c |
| IEnvironmentalReverbEffect | 1–52 | 0x8b204 |
| IEqualizerEffect | 1–40 | 0x9661c |
| ILoudnessEnhancerEffect | 1–30 | 0x9e9e8 |
| INoiseSuppressionEffect | 1–34 | 0xa6168 |
| IPresetReverbEffect | 1–30 | 0xad2fc |
| IVirtualizerEffect | 1–34 | 0xb4a88 |
| IVisualizerEffect | 1–38 | 0xbd5f4 |

The standard effects interface is separate from the FiiO EQ methods on IDevice. This check leaves effect creation, shared buffers, configuration and DSP behavior untested.

| Effects library | SHA-256 |
|---|---|
| Stock system/lib64 | `942d340a37bf0b6c9d7031beb3772bced039b37f9aa319efb3c0604ee1c213aa` |
| GSI system/lib64 | `e88ea0c676dfb7ae62ad8d9418f870dfc38cff01f2f7fdff597ccd0de61d0b44` |
| Stock vendor/lib | `1ca8d83b34ccf5d76815a0ef1b664c3bc8d2588e9ba80512c112d232d8d2d666` |

### 7.8 Reverse callbacks and milestone decision

All six tested callback IDs matched. For this direction the 32-bit R9 vendor proxy sends to the 64-bit GSI handler. Followed the vendor transaction argument and flags, then the GSI onTransact cases to their named handlers. The corresponding stock and GSI ARM64 proxies also agreed on the IDs. Addresses identify the vendor ID load and GSI handler entry in the libraries pinned in sections 7.2 and 7.7.

| Interface | ID | Method | Vendor VA | GSI VA | Payload check |
|---|---:|---|---|---|---|
| IStreamOutCallback | 1 | onWriteReady | 0x7148c | 0xa64ec | One-way, no arguments |
| IStreamOutCallback | 2 | onDrainReady | 0x715fc | 0xa6618 | One-way, no arguments |
| IStreamOutCallback | 3 | onError | 0x7176c | 0xa6744 | One-way, no arguments |
| IStreamOutEventCallback | 1 | onCodecFormatChanged | 0x74db4 | 0xaaee8 | One-way, 16-byte header and embedded buffer |
| IEffectBufferProviderCallback | 1 | getBuffer | 0x7d46c | 0xbdc2c | Synchronous, 56-byte buffer structure in reply |
| IEffectBufferProviderCallback | 2 | putBuffer | 0x7d626 | 0xbddc8 | Synchronous, 56-byte buffer structure in request |

For getBuffer the GSI writer at 0xc0034 and vendor reader at 0x7fb9c both use 56 bytes and call embedded data helpers. This checks the outer structure only. Buffer ownership, contents, callback timing and actual registration remain untested.

**Decision.** Keep the generic system image off the R9. Matching factory, stream, effects and callback IDs cannot compensate for incompatible device requests. A device trial would need a verified audio interface and the separate recovery and platform checks in section 6. No device was connected or modified.
