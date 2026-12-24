# R9-04 · openOutputStream

The beta routes IDevice transaction 17 to BnHwDevice::_hidl_openOutputStream at ARM32 0x37c5c. The callback functor at 0x3f1c8 writes transport status, a signed Result, a nullable strong Binder and an 88-byte suggested config, then invokes the transaction completion callback. The result and transport error are independent.

## Request layout

[Typed fixtures](prototypes/open_stream.py) use little endian scalars and separate root and child buffers. Parcel handles, Binder object offsets and pointer fixups belong to the Android transport. Host pointer slots start at zero. These fixtures cannot be sent directly to a device.

| Field | Location |
|---|---|
| Token and handle | android.hardware.audio@6.0::IDevice then signed i32 |
| DeviceAddress | 48 bytes. Device mask at 0. Union at 4 spans eight bytes for MAC, IPv4 or two ALSA int32 fields. Padding at 12. |
| Strings | busAddress at 16 and rSubmixAddress at 32. Child lengths include the trailing zero. Header counts exclude it. |
| AudioConfig | 88 bytes. Rate, mask and format at 0, 4, 8. Offload info at 16. Unsigned 64-bit frame count at 80. |
| Offload info | Relative offsets 0/4/8/12/16 for rate, mask, format, stream type and bitrate. Duration i64 at 24. Video and streaming bytes at 32/33. Bit width, buffer size, usage, encapsulation, content ID and sync ID at 36/40/44/48/52/56. |
| Output flags | Signed 32-bit container |
| SourceMetadata | 16-byte vector header, child at parent offset 0. Each 12-byte playback track contains int32 usage, int32 content type and float gain. Gain is a track property distinct from the amplifier gain selector. |

String and vector headers have an eight-byte pointer slot, uint32 count at 8 and ownership byte at 12. Layout follows [AOSP audio common 6.0 types](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/android14-release/audio/common/6.0/types.hal) and the R9 binaries. ARM64 writes strings at 0x308c and 0x30b4 and computes the track byte count at 0x317c. ARM32 readers at 0x2a22 and 0x2a84 match. Individual scalar semantics derive from AOSP. The stub passes config bytes through without interpreting their contents.

## Native service checkpoint

The [ARM32 harness](prototypes/fiio_stub.py) enters the unmodified onTransact at 0x3941c, follows case 17 to the generated stub, runs both common embedded readers and invokes the original callback through the closure built by the stub. The service implementation, Parcel primitives, status support, logger, allocator, object lifetime and Binder transport are simulated. No audio endpoint is opened. Smoke tests reached completion for empty and populated metadata. A missing callback reached the firmware assertion. A second callback reached its assertion after one completion.

## ARM64 client checkpoint

The [client harness](prototypes/fiio_client.py) runs the stock beta BpHwDevice proxy at 0x46be8 and its response closure at 0x55fc0. It transfers the emitted Parcel operations to the ARM32 emulator and translates successful service completions back into simulated reply reads. Neither an Android 14 client nor an actual Binder driver participates. A read failure may suppress delivery even if the proxy returns zero in this harness. Require exactly one application callback before accepting a stream.

## Combined test checkpoint

[13 firmware tests](analysis/open-tests.txt) pass with the two original HIDL string helpers. A populated config test exposed a fixture bug in the initial fake endpoint. It returned a default config even when offered 96 kHz. The corrected endpoint echoes the 88 bytes actually received unless a test injects a specific suggestion. The tests compare the request and the reply independently. The prior nine host tests still pass.
