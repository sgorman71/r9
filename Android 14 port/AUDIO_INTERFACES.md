# HIDL audio 6.0 mismatch

HIDL dispatches by interface and transaction number. Both stock versions use the same declaration order. The R9 inserts six operations after initCheck and two after getMasterMute. The [full map](analysis/transactions.csv) includes inherited offsets. A blank stock ID means an extra method.

| Operation | Android 13 and 14 | FiiO | FiiO interpretation of stock number |
|---|---:|---:|---|
| initCheck | 1 | 1 | initCheck |
| setMasterVolume | 2 | 8 | setMasterVolumeDac |
| setMasterMute | 6 | 12 | setEqAudioEffect |
| openOutputStream | 9 | 17 | getMasterVolume |
| setParameters | 20 | 28 | createAudioPatch |

FiiO IDs 2–7 carry setMasterVolumeDac, setCodecParam, getCodecParam, setEqParam, setEqAudioEffect and setEqMasterGain. IDs 14–15 carry setOutputState and getOutputState. Stock volume uses a float and the FiiO DAC setter takes an unsigned integer. A mismatched call may fail, be rejected or be interpreted differently. No actual hardware response has been measured.

The 32-bit server table in BnHwDevice::onTransact starts at virtual address 0x39442. Its branch for 9 leads to getMasterVolume and 17 leads to openOutputStream. See [dispatch trace](analysis/server.txt). The proxy evidence is independent of this table. The additional IPrimaryDevice methods begin at 34 instead of 26.

[Volume bytecode](analysis/volume.txt) shows the extra DAC call at 0x94, followed by normal stream handling at 0x9e. [AudioFlinger](analysis/calls.txt) calls setCodecParam(20,1,0,0) at 0xbe16c. Its purpose is unresolved. Do not replay these values.

## R9-02 · PCM verification

The local float write path emits four little-endian halfwords per stereo frame. [Layout and limits](PCM_PACKING.md). This does not resolve the HIDL dispatch mismatch.

## R9-03 · HIDL prototype

ID 17 has matching proxy/stub roots of 48, 88 and 16 bytes. Gain and output mode use ID 3. ID 14 concerns standby. See the [reconstructed contract](HIDL_PROTOTYPE.md).

## R9-04 · Stream opening

See [the complete openOutputStream request and callback map](OPEN_STREAM.md). Use the native harness for this method. The older host mock retains placeholder child data.

## R9-05 · Offline output transport

[Transport map](R9_05.md#verified-behavior) covers IDevice 17 and IStreamOut 30. For float stereo the Android caller requests a byte queue with unit 1. Each physical test frame takes eight bytes. Command and status queues each hold one entry. Validate Result and the echoed command before interpreting the status union.

## R9-06 · Android 14 kernel transport

The [platform transport table](R9_06.md#platform-implementation) records R9 IDevice 17, IStreamOut 30 and inherited IStream 16 and 26. The synthetic service and client exchanged actual embedded buffers, strong references and kernel-transferred native handles. Test diagnostic 9006 is private and has no FiiO meaning.

## R9-07 · Mixed-architecture guest

The original R9 IDevicesFactory 2 returned a primary device. IDevice 17 opened a stream, IStreamOut 30 returned three queue handles and IStream 16 and 26 controlled standby and close. Validate the 64-bit frameCount at AudioConfig offset 80 against UINT32_MAX before IPC. See [narrowing evidence](R9_07.md#frame-count-conversion). The ARM32 C device open callback is at offset 108 and the stream write callback at 64.

## R9-08 · Original primary HAL

IDevicesFactory transaction 2 returned transport success with NOT_INITIALIZED and no device in the unmodeled guest. A modeled identity with the ACDB loader active yielded DEAD_OBJECT. Only the loader-omission comparison returned a device and accepted IDevice transaction 1. See the [comparison](analysis/r9-08-matrix.txt).

## [R9-09](R9_09.md)

Transaction 17 and prepareForWriting delivered float32 stereo to the beta writer. At WRITEI_FRAMES each tested frame contained four S16_LE words in L low, L high, R low, R high order. Each signed 32-bit sample matched the original signed 24-bit integer multiplied by 256. A successful FMQ response alone also occurred with no PCM endpoint.
