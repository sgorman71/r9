# Checkpoint R9-01 · Static evidence

[November 2024 OTA](https://fiio-test.fiio.net/R9-A12beta-20241105.zip) · 1,185,473,983 bytes · eng.FiiO.20241105.121144 · Android 12 API 31. SHA-256 matches the [project record](https://github.com/sgorman71/r9/blob/main/docs/advanced-installation.md). The extractor checked operation data hashes where provided and validated complete system, vendor, product and system_ext partition hashes against the payload manifest. [Digests](analysis/SHA256SUMS) document the inputs. These are integrity checks, not independent authentication.

The six paired interface sources from [Android 13](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/android13-release/audio/6.0/) and [Android 14](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/android14-release/audio/6.0/) were identical within each pair. Stock IDs are derived from HIDL declaration order including inherited methods. FiiO IDs are derived from proxy instructions, cross-checked against the 32-bit IDevice dispatch table.

| Interface | Standard methods declared | Shifted | Added |
|---|---:|---:|---:|
| IDevice | 25 | 24 | 8 |
| IPrimaryDevice | 16 | 16 | 0 |
| IDevicesFactory | 2 | 0 | 0 |
| IStream | 26 | 0 | 0 |
| IStreamIn | 9 | 0 | 0 |
| IStreamOut | 23 | 0 | 0 |

The 109 proxy mappings agree across vendor ARM32, vendor ARM64 and system ARM64. All 33 IDevice server handlers agree with the corresponding proxy IDs. Matching numbers do not establish message layout or correct behaviour. No real Android 13 or 14 image was booted or scanned in this checkpoint. The earlier Android 14 import test is prior repository evidence.

The [61 DEX call sites](analysis/callers.tsv) include overloads and wrappers. These are static instructions, not a runtime count. Androguard rejected an unfamiliar hidden API flag, so the reader retains raw integer flags. The scan does not assess permissions. The [string inventory](analysis/refs.tsv) provides leads only.

## Recheck the included evidence

Run in this directory with Python 3.12, assertions enabled. These commands require no OTA.

```sh
python tools/compare.py
python prototypes/check_dispatch.py
```

## Reproduce from the verified ZIP

Use a disposable Python environment with capstone 5.0.9, pyelftools 0.33, dissect.extfs 3.15, androguard 4.1.3 and c++filt. Run from the parent of this directory with the named ZIP. The extraction, branch decoding and call tracing tools are specific to this exact build. Do not use on other inputs.

```sh
K="Android 14 port"
echo "c99afd1758cb18f042b32329d5d80162d7d1646317f37b29d9a18594b234f10a  R9-A12beta-20241105.zip" | sha256sum -c - || exit 1
mkdir -p scratch
python "$K/tools/extract.py" system vendor product system_ext
python "$K/tools/collect.py" system vendor product system_ext
python "$K/tools/hidl.py" > "$K/analysis/ids.txt"
python "$K/tools/server.py" > "$K/analysis/server.txt"
python "$K/tools/volume.py" > "$K/analysis/volume.txt"
python "$K/tools/calls.py" scratch/system/system/lib64/libaudioflinger.so | c++filt > "$K/analysis/calls.txt"
python "$K/tools/scan.py" system vendor system_ext product > "$K/analysis/refs.tsv"
python "$K/tools/dex.py" scratch/system/system/framework/services.jar scratch/system/system/framework/framework.jar scratch/system/system/app/ModeSelection/*.apk scratch/system_ext/priv-app/SystemUI/*.apk scratch/system_ext/priv-app/Settings/*.apk > "$K/analysis/callers.tsv"
cd "$K"
sha256sum -c analysis/SHA256SUMS
python tools/compare.py
python prototypes/check_dispatch.py
```

## R9-02 · PCM verification

Both exhaustive sweeps passed, plus 4,096 randomized stereo frames. [Evidence and reproduction](PCM_PACKING.md) · [Test log](analysis/pcm-results.txt).

## R9-03 · HIDL prototype

[Prototype report](HIDL_PROTOTYPE.md) · Nine host tests passed. Ten direct native cases and four Device-to-HAL cases reached expected intercepted mixer calls. No live playback or Binder test.

## R9-04 · Stream opening

[16 firmware test groups](analysis/open-tests.txt) and nine R9-03 tests passed. The [stream report](OPEN_STREAM.md) documents fixtures, the corrected fake-endpoint echo and the scope of fault injection.

## R9-05 · Offline output transport

[R9-05 reproduction](R9_05.md#reproduce-offline) · Nine [transport tests](analysis/transport-tests.txt), 16 R9-04 firmware tests and nine host tests passed after a clean client rebuild. A loader refactor initially lost the writer VM binding. Restoring the binding cleared all five affected cases. The separate [native probe](analysis/prepare-native.txt) verified two queue sizes expressed as equivalent dimensions and three invalid requests. Negative tests covered missing and duplicate callbacks, failed grantor and handle writes, malformed descriptors, backpressure, incorrect reply tags, failed, short and excessive write counts. No real device or Android runtime was used.

## R9-06 · Android 14 kernel transport

[R9-06 report](R9_06.md) · [Serial results](analysis/r9-06-stress.txt) · [Descriptor diagnosis](analysis/r9-06-descriptors.txt). Two trials passed. Each completed 25 normal stream lifetimes, 2,500 writes, 25 short returns and 25 standby/resume transitions. A further service exit per trial verified timeout, DEAD_OBJECT and client cleanup. The initial cold descriptor comparison failed. One service socket appeared during first allocation. After an explicit local allocation and destruction the client and service returned to their respective baselines on every close.

## R9-07 · Mixed-architecture guest

[Final factory log](analysis/r9-07-factory.txt) · [Build evidence](analysis/r9-07-build.txt) · [Reproduction](R9_07.md#reproduce). The same client survived a controlled host exit. The final run accepted 4,498,200 bytes in 2,100 writes, including 21 partial returns followed by suffix retries. The interrupted write is excluded. All 21 lifetimes included standby, resumed writes, close and duplicate-close rejection. Two out-of-range frame counts narrowed to 16 and were separately retested at 512. Clean rebuild and repeated guest runs passed. The factory test supersedes the direct Device bootstrap for regression testing.

## R9-08 · Original primary HAL

[R9-08 evidence](R9_08.md) · The original HAL and 26 required dependencies resolved. Five guest cases distinguished missing ALSA controls, unsupported identity, ACDB failure and a limited initCheck success with the loader omitted. The modeled identity with the loader present caused a guest host SIGSEGV after calibration failure. The earlier [R9-07 regression](analysis/r9-08-regression.txt) still passed. No primary-HAL PCM write was attempted.

## [R9-09](R9_09.md)

Three device cycles per scenario. With either speaker setting, 9,216 test samples matched per run at 44.1 and 96 kHz. Missing PCM still returned nine successful FMQ acknowledgments. Startup checksum 7be5d4a6 repeated. See the regression matrix for expected failures.
