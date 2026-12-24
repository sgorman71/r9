# Hardware and control evidence

| Function | Beta evidence | Outstanding |
|---|---|---|
| DAC volume | AudioService VolumeStreamState calls setMasterVolumeDac for selected music routes before normal index handling | Index scale, clipping and mute behaviour |
| Output and gain | SystemUI OutputModeVolumeControler.setCurrentOutputModeGain calls AudioSystem.setCodecParam | Active routes, amplifier settling and safe defaults |
| Knob | vendor/etc/init/hw/init.fiio.common.rc line 70 and SystemUI reference vol_knob enable | Map physical events through the framework |
| DAC, FPGA, HDMI | Same rc lines 90–110 name fiio_control nodes including dac_ctrl, dac_vol, output_mode and fpga_ctrl | Existence, access and ownership on the actual R9 |
| USB DAC | system/bin/fiio_*uac2*.sh use tinymix for MI2S rate, format, channels and route. UsbHostManager calls setCodecParam on attach and detach | Distinguish USB host and device modes |
| DSD and MQA | Primary HAL contains FiiO playback and processing markers | No proof of correct processing |

Names and permissions in shared scripts do not establish active hardware. Do not write to control nodes. See [string inventory](analysis/refs.tsv) and [direct calls](analysis/callers.tsv).

## R9-02 · PCM verification

TinyALSA format 0 maps to S16_LE. Four transport slots hold two 32-bit samples on the tested path. Physical FPGA slot order remains unknown.

## R9-03 · HIDL prototype

The ARM probe links selector 2 to DAC PO Gain, selector 5 to Audio POLO Mode and DAC index to DAC Playback Volume. ID 14 is a stream standby control. No physical measurements.

## R9-04 · Stream opening

No hardware measurements. The mock handle is a synthetic memory identity. No physical output or supported sample-rate conclusion follows from the accepted test requests.

## R9-05 · Offline output transport

[PCM evidence](R9_05.md#pcm-integrity) reaches the input of pcm_write in emulation. Four 16-bit words fit one stereo frame. Physical lane order, effective DAC precision, sample clocks and route activation remain unmeasured.

## R9-06 · Android 14 kernel transport

The QEMU guest exposes no R9 DAC, DSP, amplifier or physical routes. Its ashmem and hwbinder devices are test infrastructure. Standby results describe the synthetic sink only.

## R9-07 · Mixed-architecture guest

The factory loaded audio.primary.default.so from the guest vendor module path. This is the test sink. Its numeric float32 data ends before R9-specific conversion, tinyalsa and the DSP. The selected 44.1 and 96 kHz configurations do not establish clock switching.

## R9-08 · Original primary HAL

[Observed startup requirements](R9_08.md#simulation-priorities) include a recognized ALSA card, mixer discovery and CVD Version. The Tavil model is provisional. The 430 missing route control names belong to one modeled XML choice. Qualcomm device paths from [ELF strings](analysis/r9-08-endpoints.tsv) remain candidates until actually observed.

## [R9-09](R9_09.md)

Provisional guest card 0 is sdm660-tavil-snd-card on MTP with CVD 2.1. The observed guest playback path requested pcmC0D13p and PRIM_MI2S_RX SampleRate, Format and Channels. Speaker calibration attempted pcmC0D37c and pcmC0D0p. Real card numbers, identity, mixer types and routes remain unknown.
