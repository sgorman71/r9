# R9-03 · Offline HIDL reconstruction

The Android 12 client writes an int32 handle, a 48-byte DeviceAddress with embedded data, an 88-byte AudioConfig, int32 flags, and a 16-byte SourceMetadata with embedded data. The 32-bit service reads the same sequence for IDevice 17. See [parcel trace](analysis/parcel-trace.txt).

The UI uses codec selector 2 for gain and 5 for line and balanced output changes. The balanced tile adds three to the selected index. See [UI trace](analysis/control-ui.txt). Treat these as evidence about the Java layer until lower layers are verified. No values have been sent to hardware.

## Project workflow

Maintain the engineering KB and check in regularly to GitHub at meaningful milestones. Keep the OTA, extracted firmware, private captures and device-specific personal data out of Git.

## Native mixer checks

[Java overloads](analysis/codec-overloads.txt) append two zero arguments. [The HAL selector table](analysis/codec-table.txt) independently labels 2 as DAC PO Gain and 5 as Audio POLO Mode. [Mixer probe](analysis/mixer-probe.txt) exercised ARM code at 0x49978 and the playback setter at 0x4eedc. It resolved the selector table from the APS2 relocation at 0xaf1bc and intercepted TinyALSA calls. All ten cases passed the given value unchanged to element zero. The simulated mixer always succeeded. This establishes neither safe ranges nor physical output identities. No continuity through JNI and Binder has been demonstrated.
