# R9-02 · Where the 24 bits go

**The verified Android 12 beta has an ordinary PCM path that requests four S16_LE slots and writes two 32-bit samples per stereo frame. Every signed 24-bit value survived that float conversion in emulation.** This establishes the layout in the buffer supplied to TinyALSA. No installed R9, Symfonium session, kernel transfer, FPGA or DAC was measured.

## Evidence from the firmware

ARM virtual addresses below refer to the 32-bit vendor HAL identified in [the test log](analysis/pcm-results.txt). The tests execute its original conversion instructions under Unicorn. They do not substitute a Python converter for the routines under test.

| Stage | Evidence |
|---|---|
| PCM open | process_pcm_open_prepare_helper copies the stream config, sets format to 0 at 0x98a28 and channels to 4 at 0x98a30, then calls pcm_open at 0x98de8. Under the simulated ordinary PCM branch the requested rates remained 44100 and 96000 Hz. Special routes can override the format or rate. |
| TinyALSA | In the matching vendor/lib/libtinyalsa.so, pcm_format_to_bits at 0x46e8 returned 16. The pcm_open fragment at 0x5506 mapped format zero to Linux ALSA ID 2, S16_LE. |
| Selection | process_local_output_stream calls 0x98870 at 0x98398 on one branch. Format 5 (PCM float) selects 0x9a308 via 0x9892c. Other branches exist. |
| Conversion | pcmint_convert_pcmfloat at 0x96270 loads float[channel + 2 × frame], multiplies by 2^31 and converts to signed integer, truncating toward zero. The loop at 0x9a334 stores consecutive 32-bit results at offsets 0 and 4 and advances by 8 bytes. The ordinary write call is at 0x9a3d4. |
| Packed input | pcm24_convert_pcm32 at 0x96020 expands each three-byte group into the low 24 bits of a zero-filled word. This is zero extension, even for negative two's-complement inputs. The scalar, NEON and remainder loops were exercised. |

## What the data shows

For a signed 24-bit integer x, x / 2^23 is exactly representable in binary32. Multiplying by 2^31 yields x × 256 exactly. No fractional part remains to truncate. The test checked all 16,777,216 codes against that expectation at the call to pcm_write, including the smallest negative and largest positive codes. This covers unity-scale normalized inputs. It does not cover arbitrary processed floats, overrange signals or upstream rounding.

For a stereo pair with 24-bit patterns 0x123456 and 0xEDCBA9, the four successive little-endian 16-bit words are shown below. Each number is displayed as a hexadecimal word.

| Path | L low | L high | R low | R high |
|---|---|---|---|---|
| Float to signed 32 | 5600 | 1234 | A900 | EDCB |
| Packed 24 helper only | 3456 | 0012 | CBA9 | 00ED |

A second pass through the float dispatcher reconstructed 4,096 independently randomized stereo frames by joining each pair of words and arithmetically shifting right eight bits. All matched. Losing the low word would discard eight meaningful bits. The memory order assumes the normal left-then-right stereo input. It does not establish physical bus slot order.

The packed helper separately retained every 24-bit pattern. Masking the low 24 bits recovers the input. Treating that output as signed full-scale 32-bit PCM would misinterpret negative numbers and scaling. At 0x9a3ec the caller passes the same numeric length to allocation, conversion and write even though the converter uses a sample count. The length convention remains unresolved. Do not infer a validated packed playback route or assume the quoted float session used this helper.

## Limits and reproduction

Run from the workspace containing scratch/vendor.img and scratch/vendor/lib/hw/audio.primary.sdm660.so as extracted in [R9-01](TEST_RESULTS.md). Use Python 3.12, numpy 2.3.5, unicorn 2.1.4, pyelftools 0.33 and dissect.extfs 3.15 with assertions enabled.

```sh
python "Android 14 port/tools/pcm_verify.py"
```

[Harness](tools/pcm_verify.py) checks both binary digests. Allocation, offload selection, state, logging and mixer side effects are simulated. Open and write are separate tests with synthetic stream state. They stop at library boundaries. The check of TinyALSA runs separately on isolated instructions. No Android or kernel code executes. Do not extrapolate to EQ, DSP, MQA, DSD, Bluetooth, USB or resampled playback.

For a future hardware validation, compare known low-bit patterns at the HAL input, kernel PCM buffer and downstream digital capture on the same route with processing disabled. Record the selected mode and rate. A rate display or four-channel status alone cannot establish bit transparency.
