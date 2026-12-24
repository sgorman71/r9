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

[16 firmware tests](analysis/open-tests.txt) pass with the two original HIDL string helpers. A populated config test exposed a fixture bug in the initial fake endpoint. It returned a default config even when offered 96 kHz. The corrected endpoint echoes the 88 bytes actually received unless a test injects a specific suggestion. The tests compare the request and the reply independently. The prior nine host tests still pass.

## Error and callback contract

[Android 6.0 audio HAL Result declarations](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/android14-release/audio/6.0/types.hal) use 0 OK, 1 NOT_INITIALIZED, 2 INVALID_ARGUMENTS, 3 INVALID_STATE and 4 NOT_SUPPORTED. These are HAL outcomes. A transaction can deliver a nonzero Result successfully. The test endpoint returns a null stream and a distinct 48 kHz suggestion for each nonzero case. This is a fixture choice. Only the HAL can decide which rates are usable.

| Condition tested | Observed behaviour |
|---|---|
| Good request | One endpoint invocation, one generated service callback, one transport completion and one client callback. The 88 response bytes round-trip. |
| Interface check fails | Native stub returns 0x80000001 and stops before the endpoint. |
| Request writer or reader fails | Injected -22 is propagated. A failed writer never reaches the server. Short buffers are rejected by the simulated Parcel reader. |
| Nonzero string terminator | The original ARM32 libhidlbase helper checks the final byte at 0x31f44 and returns -22 for either child. |
| Missing or duplicate endpoint callback | Firmware enters the assertion path at 0x37e1e or 0x3f2c4. The emulator intercepts the logger. A duplicate arrives after one completion. |
| Stream wrapper creation fails | The callback records 0x80000000. No transport completion. |
| Result, Binder or config write fails | The injected error propagates and completion is suppressed. |
| Status write fails | The generated callback continues with the remaining fields. The client guard rejects the incomplete reply. |
| Null exception | Injecting 0x80000008 reaches the outer exception translation to -4. The status helper is simulated. |
| Reply read fails | The client callback's local read status is -22. The proxy return object can still appear successful in the harness. No application callback arrives. |
| Missing transaction completion function or failed return status | The harness records the native empty-function or assertOk boundary. It does not execute process termination. |
| Result and stream disagree | The native callback can pass these through. The host guard rejects both success without a stream and error with a stream. |

Use Client.checked_open() in the prototype. Require successful transport, successful reply reads, exactly one callback, no surplus fields, and a valid stream only on OK. Never retry blindly with the suggested configuration. Validate it against supported formats and route constraints first.

## Reproduction

Use the verified beta from [R9-01](TEST_RESULTS.md) in the workspace parent of this directory. The scripts require Python 3.12 with assertions enabled, unicorn 2.1.4, pyelftools 0.33 and dissect.extfs 3.15. If the partitions and libraries are already present, start at the cd command. The emulator checks SHA-256 for each of six beta libraries before running. The KB archive excludes the firmware.

```sh
mkdir -p scratch
K="Android 14 port"
echo "c99afd1758cb18f042b32329d5d80162d7d1646317f37b29d9a18594b234f10a  R9-A12beta-20241105.zip" | sha256sum -c - || exit 1
python "$K/tools/extract.py" system vendor
python "$K/tools/collect.py" system vendor
cd "$K"
python -B prototypes/verify_open.py
python -B -m unittest discover -s prototypes -v
```

[Fixtures and tests](prototypes/verify_open.py) · [String helper loader](prototypes/hidl_support.py) · [Test results](analysis/open-tests.txt)

The five successful fixture combinations include empty tracks, one and two tracks, ALSA address, UTF-8 and empty strings, nonzero output flags, high-bit masks, signed IDs, 64-bit duration and frame count. Synthetic field combinations stress serialization. They do not claim a supported physical configuration.

## Evidence boundary

The beta proxy and stub execute under Unicorn, as do both audio common serializers and the string functions in both libhidlbase libraries. The harness supplies the interface descriptor, allocator, references, object pointers, low-level Parcel operations, pointer fixups, status encoding, transport, stream identity and endpoint. The mock transports typed operations, not kernel Binder packets. The token literal is supplied by the harness. No live service process, Android 13 or 14 client, real stream creation, FMQ, playback, volume change or device trial occurred. This proves agreement within the pinned beta's generated interface under these fixtures. It does not establish a usable Android 14 stream.
