# Policy, DSP and transport

[Port index](../README.md) · Research record

Read with the [playback test plan](../05-playback.md). Retain the kernel identity from §8 and Python setup from [§9.3](08-controls.md#93-vendor-rate-selection-and-mixer-labels). Run dependent snippets in order. A possible rate is not a measured clock.

## 10. Native-rate playback decisions

### 10.1 Policy and offload eligibility

Stock Android 12 ARM64 libaudiopolicymanagerdefault.so (SHA-256 f13a0e2add3711e1c2d612d2d8c982392b64ae8b96d6002478c53ba33c5506be) builds its non-SKU directory list at 0x99590–0x99680 in the order /odm/etc, /vendor/etc/audio, /vendor/etc, /system/etc. The SKU branch also places /vendor/etc/audio before /vendor/etc. No earlier matching ODM or SKU policy was found in the extracted vendor tree. Treat the first vendor file as the expected configuration pending a live policy dump.

Parsed both audio_policy_configuration.xml files with Python ElementTree, selecting primary module source mix ports and counting only active profile children.

| Port | /vendor/etc/audio | /vendor/etc fallback |
|---|---|---|
| primary output and raw | 16-bit PCM, 44.1/48 through 176.4/192 kHz | 16-bit PCM, 48 kHz |
| deep_buffer | 16, 8_24, 32 and float PCM, both families through 705.6/768 kHz | packed 24-bit PCM, 44.1/48 kHz |
| direct_pcm | Only DSD_16_BIT and DSD_32_BIT | Absent |
| compressed_offload | Zero explicit profiles | MP3, AAC LC, HE v1 and HE v2 |

The first XML routes deep_buffer, direct_pcm and compressed_offload to Wired Headphones, Wired Headset and Speaker. Its ordinary direct PCM and compressed codec lists are comments. An empty profile list leaves runtime capabilities unresolved. Neither the port name nor the commented FLAC profile proves hardware decoding.

**Offload decision.** Stock getOffloadSupport checks audio.offload.disable, stream type 3 (music) and video permission at 0x83158–0x831ac. Both system and vendor build.prop set audio.offload.video=true and audio.offload.min.duration.secs=30. At 0x83210–0x8323c the nonnegative property is multiplied by 1,000,000 and compared with signed duration in microseconds. With those defaults, unknown duration −1 and 29,999,999 fail, while 30,000,000 passes this gate. Enabled non-offloadable effects can still veto at 0x8329c. Internal format checks at 0x832c4 and profile lookup with flag 0x10 at 0x83340 must also succeed. Even a positive support result leaves actual stream selection and the decoded rate unverified.

### 10.2 Mixer and HAL decisions

- Stock ARM64 libaudioprocessing.so (SHA-256 011f9cfbb6ff4df879fd910d1613e94fc8546ccb27cd23ef7bc0bc2d114379b4) passes track and mixer rates to TrackBase::setResampler at 0x5d9c4–0x5d9d0. For a fresh track with no resampler, equal rates exit at 0x20328. A different rate from the stored track rate with no existing resampler reaches AudioResampler::create at 0x2038c using the mixer rate. An unchanged stored rate can skip the update. An existing resampler can be retained at 0x20338 even after rates coincide. A final rate match cannot rule out earlier conversion.
- In the section 9.3 HAL, the ordinary local PCM branch with P2D priority set checks P2D, then EQ, then explicit resampling (0x99af8–0x99b84). With priority clear the explicit resampling test comes first at 0x99be8. The explicit target replaces both stream fields +240 and +176 at 0x99bf4–0x99bfc. The mark and target have separate setters at 0x49ca4 and 0x49c28. With no override, two already matching fields can bypass the conversion helper at 0x99ba0. Section 9.3 describes calls that actually reach it.
- At 0x36260 the unsigned test (use case − 3) < 9 selects IDs 3 through 11 for offload. At 0x40574–0x405a8 the offload setup copies the same rate from config +20 to stream +240 and codec +12. At 0x96aa4–0x96b1c update_hw_pcm_config_params takes codec +12 via stream +220 for offload, versus stream +176 for ordinary PCM. Both feed the same index lookup. A PCM field change alone cannot establish the offload clock.

**Higher indices.** In vendor/lib/libtinyalsa.so (SHA-256 6c0fbd53d970f9f1130e2fea038e5a08b7a1ac98c412dbd41dbcb1bf8e629707), mixer_ctl_set_value compares the element slot (HAL passes zero) with count at 0x3750. For enum type 3 the jump table at 0x3794 selects 0x3798. It stores the supplied value unchanged at +72 and submits the write at 0x37de. There is no seven-label limit on that value here.

The kernel compat path calls snd_ctl_elem_write at 0xdafec8. Its callback at 0xdb1698 resolves for this control via module relocation +0x1ca0 to +0x460. After successful interface selection the setter loads +72 and stores the mapped rate at +0x498. The unsigned bound at +0x3ed4 accepts indices 0–14 and defaults larger values to 48000. Thus 7–14 have a numeric path despite missing labels. Successful I/O and clock lock remain unmeasured.

### 10.3 Native-rate candidates

The strongest ordinary local PCM candidate is a fresh track played at normal speed with source, decoder, track and mixer all at the same rate. Assume no prior conversion, a compatible format and route, successful reconfiguration, no other rate override, an accepted PCM width and no one-line clock doubling. Under those conditions these rates survive the modeled configuration steps.

| Expected policy path | Candidate rates in kHz |
|---|---|
| Primary or raw, ordinary helper | 44.1, 48, 88.2, 96, 176.4, 192 |
| Deep buffer, ordinary helper | Same six plus 352.8 and 384 |
| Deep buffer, EQ helper | First six only |
| Deep buffer, P2D helper | Only 176.4 remains numerically equal. P2D changes representation, so exclude it from PCM bypass |
| Deep buffer, fields already matching and conversion skipped | All eight plus 705.6 and 768 if those rates were already established |

For example, 44.1 kHz decoded into a 48 kHz mixer fails the test even if the DAC later reports 44.1. For offload, require a granted compatible profile, matching codec rate, unchanged DSP output and matching backend rate. The offline data cannot establish the DSP output. If the one-line flag is set, the FPGA argument doubles and needs a separate transport interpretation. No row proves bit-perfect samples, a measured clock or Android 14 compatibility.

<details>
<summary>Reproduce the policy and rate intersections</summary>

Run after section 9.3 in the same Python session with both vendor XML files extracted. The clock set comes from section 9.4. The last path tests an identity mapping, without assuming it is reachable for every rate. The duration and ID checks model the branch boundaries.

```python
import xml.etree.ElementTree as ET
def ports(folder, digest):
    xml=read('vendor/etc/'+folder+'audio_policy_configuration.xml',digest)
    module=ET.fromstring(xml).find('.//module[@name="primary"]')
    return {p.get('name'):p.findall('profile')
            for p in module.findall('./mixPorts/mixPort[@role="source"]')}
first=ports('audio/','254c11f695b0449b40c9d0d6b02957e94a680dc3c37e6a0d6b7e32e88aff6f48')
fallback=ports('','999533fe9a53df8b61905b3dfcf5f167ea8ec72769770ee8a538c7a61fa0d339')
assert not first['compressed_offload'] and len(fallback['compressed_offload'])==4
assert [p.get('format') for p in first['direct_pcm']]==[
    'AUDIO_FORMAT_DSD_16_BIT','AUDIO_FORMAT_DSD_32_BIT']
assert [us>=30*1000000 for us in (-1,29999999,30000000)]==[False,False,True]
assert [i for i in range(16) if ((i-3)&0xffffffff)<9]==list(range(3,12))
clock={base<<n for base in (44100,48000) for n in range(5)}
def candidates(profile, target):
    offered=set(map(int,profile.get('samplingRates').split(',')))
    return {r for r in offered if r==target(r)==rates[index(target(r))] and r in clock}
paths=[convert,lambda r:convert(r,0,1),lambda r:convert(r,1),lambda r:r]
assert len(first['deep_buffer'])==4
for profile in first['deep_buffer']:
    results=[candidates(profile,path) for path in paths]
    assert results==[set(rates[3:11]),set(rates[3:9]),{176400},clock]
for name in ('primary output','raw'):
    assert candidates(first[name][0],convert)==set(rates[3:9])
    assert candidates(fallback[name][0],convert)=={48000}
assert candidates(fallback['deep_buffer'][0],convert)=={44100,48000}
```

</details>

## 11. High-resolution playback reachability

### 11.1 One-line I2S setting

**The stock kernel defaults to no doubling.** The section 8.1 kernel symbol soc_i2s_use_one_line is zero-initialized BSS at +0x2ac7ff0. Three successive ARM64 relative relocations starting at +0x1d22d18 connect the parameter at +0x1ada468 to its name es9038pro_dual.soc_i2s_use_one_line (+0x15fe4c4), param_ops_int (+0x11889a0) and that storage. The mode at parameter +24 is 0644. A privileged runtime change is possible.

No literal parameter name appeared in the boot header, decompressed ramdisk, remaining boot data after the kernel payload, DTBO, or raw vendor, system, system_ext and product images. Also searched 71 compressed DEX, SO and RC entries in APK, JAR and APEX files across those four filesystems. This does not inspect bootloader additions, generated names or live state.

Replayed the section 9.4 PCM comparisons for ten high-rate table entries with flag values 0, 1 and 2. Only exactly 1 doubles the rate at 0xe04f04–0xe04f10.

| Flag | Input rates with a defined PCM setting | Result for 705600 and 768000 Hz |
|---|---|---|
| 0 or 2 | All ten | Codes 0x50 and 0x90 |
| 1 | Eight through 352800 and 384000 | Doubled arguments 1411200 and 1536000 hit the unsupported branch |

This tests the FPGA command argument. Transport clock doubling alone does not demonstrate sample conversion. A read of /sys/module/es9038pro_dual/parameters/soc_i2s_use_one_line on the matching stock system would distinguish the live cases.

### 11.2 Dynamic profile discovery

An empty mix port starts a capability probe. It gives no guarantee of a playable format.

1. The section 10.1 manager references mixPort and mixPorts at 0xe1a20 and 0xe1a3c. After parsing profiles it compares the vector bounds at 0xe1d80. An empty vector leads to createFullDynamic(0) and add at 0xe1dac and 0xe1db8. This applies to compressed_offload and hifi_playback in the expected XML.
2. openOutputWithProfileAndDevice calls updateAudioProfiles at 0x43b24. Dynamic formats are checked at 0x5be2c and added at 0x5c11c. Per-format rate and channel checks at 0x5c300 and 0x5c570 lead to parameter queries and profile insertion at 0x5c88c. The validity check at 0x43b58 uses getFirstValidProfile at 0x5ca30. Failure closes the output at 0x43d74. Dynamic success closes, picks and reopens at 0x43bc8, 0x43c3c and 0x43c7c. Reopen failure skips addOutput.
3. Stock primary HAL output setup installs the handler at 0x43fac via 0x3f820–0x3f830. It checks sup_channels, sup_formats and sup_sampling_rates at 0x44060, 0x44518 and 0x446d8. It reads per-stream lists, so the following tables bound what this handler can return. A stream may return fewer entries or none.

| Response table | Encodable values |
|---|---|
| Formats at VA 0xae588 | PCM 16, packed 24, PCM 32, AC3, E-AC3, E-AC3 JOC, Dolby TrueHD, DTS, DTS HD, IEC61937 |
| Rates at VA 0xae5d8 | 32000, 44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000 Hz |

The comparison chains at 0x44558–0x44680 and 0x44750–0x44880 skip unknown values. This response path cannot advertise FLAC, ALAC, MP3, AAC, 705600 or 768000. A player can decode to PCM before Android output selection. Fixed XML profiles and dedicated DSD paths require separate checks.

### 11.3 Local playback paths

**The fixed deep-buffer profile has a conditional route to 705.6 and 768 kHz.** The stock system and vendor properties set audio.deep_buffer.media=true. The separate vendor.audio.feature.deepbuffer_as_primary.enable is false. Neither forces a particular track onto this path.

- On the PCM open branch with no higher-priority flag selected, 0x3fdb4 tests flag 8 (deep buffer). The branch at 0x3fdb8 goes to 0x4087c. The packed relocation at 0xaf19c selects pcm_config_deep_buffer, initially 48000 Hz. The copy is followed by a 20 ms period calculation at 0x408c0. For stereo 16- and 32-bit PCM the section below checks all ten rates against the arithmetic at 0x3d7a8–0x3d7d4. The two highest yield 14112 and 15360 frames at this step. Later period updates are possible.
- A nonzero period takes 0x408f4 to 0x40f5c. On the local branch with negative USB card ID, 0x40fbc loads the config rate and 0x40fc8–0x40fcc overwrite both +240 and +176. Thus the 48 kHz template does not fix the final rate. On a subsequent ordinary request for the same rate with both fields intact and overrides inactive, 0x99ba0 can skip conversion. A change that enters the ordinary helper instead reduces 705600 to 176400 and 768000 to 192000.
- The fixed XML list avoids the dynamic response ceiling. It does not prove Android chose that rate when opening the output. The equality check cannot recover a rate already lost in the player, mixer or DSP.

| Expected stock policy path | Local reachability |
|---|---|
| Primary and raw | Fixed PCM profiles through 192 kHz |
| Deep buffer | Eight ordinary candidates through 384 kHz. Two additional candidates require matching configuration and no doubling |
| compressed_offload | Local routes exist. The traced dynamic reply cannot advertise the top two rates. Actual decoder support remains unresolved |
| hifi_playback and compress_passthrough | USB and HDMI respectively. Neither routes to the local analog sinks |
| direct_pcm and dsd_compress_passthrough | DSD-specific profiles. The latter lists 2.8224 and 5.6448 MHz on Wired Headset, Wired Headphones and Line. PCM clock tests do not validate DSD |

**Verification boundary.** These are static paths and arithmetic tests on Android 12. No hardware playback, DSP negotiation, live flag read or Android 14 boot was performed. To confirm the highest rates, correlate an actual selected profile, track and mixer rates, PCM frontend constraints and backend clock with an independent measurement. A software rate event alone cannot confirm native playback.

<details>
<summary>Reproduce the route, table, parameter and period checks</summary>

Continue the section 10.3 Python session with the decompressed stock kernel named kernel. The flag comparison uses the section 9.4 clock set. The period model uses bytes per stereo frame.

```python
kernel=read('kernel','100109d9749238d43ffdffbaaa6a5d1c7fe646c8fb24a22d749a295ce6920920')
base=0xffffff8008080000
for i,(field,dest) in enumerate([(0,0x15fe4c4),(16,0x11889a0),(32,0x2ac7ff0)]):
    assert struct.unpack_from('<QQQ',kernel,0x1d22d18+i*24)==(
        base+0x1ada468+field,1027,base+dest)
assert struct.unpack_from('<H',kernel,0x1ada468+24)[0]==0o644
def table(va,count):
    for i in range(count):
        p,n=struct.unpack_from('<II',hal,va-8192+8*i)
        yield hal[p:hal.index(b'\0',p)].decode(),n
assert list(table(0xae5d8,9))==[(str(r),r) for r in rates[2:11]]
formats=['PCM_16_BIT','PCM_24_BIT_PACKED','PCM_32_BIT','AC3','E_AC3',
         'E_AC3_JOC','DOLBY_TRUEHD','DTS','DTS_HD','IEC61937']
assert [s for s,n in table(0xae588,10)]==['AUDIO_FORMAT_'+s for s in formats]
def word(pc):return struct.unpack_from('<I',hal,pc-4096)[0]
def branch(pc):
    w=word(pc)
    return pc+8+4*(((w&0xffffff)^0x800000)-0x800000)
assert word(0x3fdb4)==0xe3170008 and branch(0x3fdb8)==0x4087c
assert branch(0x408f4)==0x40f5c and branch(0x99ba0)==0x99ae4
assert [word(p) for p in (0x40fbc,0x40fc8,0x40fcc)]==[0xe5941000,0xe58b10f0,0xe58b10b0]
root=ET.parse('vendor/etc/audio/audio_policy_configuration.xml')
routes=root.find('.//module[@name="primary"]').findall('./routes/route')
def sinks(port):return {r.get('sink') for r in routes if port in r.get('sources').split(',')}
assert sinks('hifi_playback')=={'USB Device Out','USB Headset Out'}
assert sinks('compress_passthrough')=={'HDMI'}
assert sinks('dsd_compress_passthrough')=={'Wired Headset','Wired Headphones','Line'}
assert sinks('dsd_compress_passthrough')<=sinks('deep_buffer')
assert [len([r for r in clock if r<<(flag==1) in clock]) for flag in (0,1,2)]==[10,8,10]
for r in sorted(clock):
    for frame in (4,8):
        period=(((20*r*frame*0x10624dd3)>>38)+32*frame-1)//(32*frame)*32
        assert period==((r+1599)//1600)*32
    print(r,period,convert(r),rates[index(r)])
```

</details>

## 12. Negotiating 705.6 and 768 kHz PCM

### 12.1 Android output selection

In the stock policy manager from section 10.1, getOutputForDevices tests for music (stream 3) at 0x6d3d0. Zero flags, direct alone or the offload bit can reach the next check. If the virtual call at 0x6d400 returns a clear low bit, 0x6d414 reads audio.deep_buffer.media (true in the stock properties). This is a preference, subject to the preceding policy checks.

- The direct attempt at 0x6d504 uses the original flags on this path. Return −2 can lead to mixed PCM fallback after the flag and format tests at 0x6d510–0x6d528. The active local direct_pcm profiles describe DSD variants, so there is no fixed ordinary direct PCM profile for these two rates.
- The fallback enumerates outputs for the selected devices at 0x6d554. When the preference is set, 0x6d594 selects flag 8 and 0x6d5a8 stores it. The call to selectOutput at 0x6d5d8 receives the flags, format, channel mask and requested rate.
- selectOutput saves the request at 0x51da4. It compares the candidate rate with the request at 0x52324–0x52334. For requests above 48000, the comparison at 0x524bc–0x524c8 skips the rate score at 0x52504 when the candidate is slower. It continues evaluating the candidate. This check neither opens a new output nor forces the selected mixer to run at the requested rate.

For a 705600 Hz request, both 705600 and 768000 clear the high-rate comparison but only 705600 is equal. For 768000 Hz only 768000 clears it among the ten section 11.3 rates. A mixer already at 384000 misses both comparisons for either request. The section 9.2 reconfiguration path remains relevant even with a deep-buffer preference.

### 12.2 MultiMedia1 playback limits

**Both rates are present in the stock kernel and the regular DSP frontend.** This result applies to the following route, subject to the active platform and mixer configuration.

- The section 11.3 deep-buffer branch sets use case 0 at 0x40898. platform_get_pcm_device_id at 0x60478–0x6048c uses an eight-byte row at VA 0xb1b2c. Row zero defaults to playback device 0. No deep-buffer ID override was found in the six vendor audio_platform_info XML files. The base vendor/etc/mixer_paths.xml connects deep-buffer-playback and its headphones variant to PRI_MI2S_RX Audio Mixer MultiMedia1. Other mixer files have different routes.
- The stock machine module links MultiMedia1 to msm-pcm-dsp.0 (string relocations at .data +0x40d8/+0x4120 and .rodata +0xd4f8/+0xd540). Both boot trees contain qcom,msm-pcm-dsp-id 0. In audio_platform.ko, the MultiMedia1 playback descriptor at .data +0x1978 has rate mask 0x8007fffe and range 8000–1536000. Its startup list at .data +0xace0 includes both target rates.
- The regular DSP probe registers component +0x1ae08 at .text +0x1fd70. Its ops relocation +0x1aec8 points to .rodata +0xb8e8. Open at +0x21f08 selects the playback hardware at .rodata +0xbbd0 and applies the 19-entry list at .data +0x1afb8 via +0x21ff0. The separate no-IRQ playback template at +0xb6b8 stops at 192000. Do not use that limit for the regular path.
- Kernel snd_pcm_hw_rule_rate at 0xdbd9c8 uses 19 known rates at 0x15f0198. Bits 15 and 16 represent 705600 and 768000. Both survive the regular playback mask 0x7fffe.

Regular playback allows 1–8 channels, periods of 128–122880 bytes, 2–8 periods and a buffer up to 983040 bytes. Additional calls at +0x22000–0x22074 require integer period count, playback buffer of at least 256 bytes and 32-byte steps for period and buffer. These are host limits. A successful allocation, backend activation and DSP response are separate requirements.

### 12.3 DSP request and boundary tests

**Both rates can be represented and requested on the regular stereo PCM path. Successful negotiation with the DSP remains unconfirmed.** The result assumes the local MultiMedia1 route from section 12.2, a matching mixer and HAL configuration, no conversion or clock doubling, and the initial two-period template.

**Opening vs selecting.** PolicyAudioPort::pickAudioProfile calls pickSamplingRate at 0xe032c. On its non-direct maximum-selection path, 0xdf2dc–0xdf2e8 sets a limit of 768000 or unsigned maximum depending on port type. The loop at 0xdf308–0xdf320 retains the largest eligible rate. Applied to each fixed deep-buffer list from section 10.1, either limit yields 768000. For 705600 to remain native, an output must already match or be reconfigured. A 768000 mixer would still be a mismatch. The picker alone does not establish the live mixer rate.

| Rate in Hz | Stereo PCM bits | Initial frames per period | Bytes per period | Two-period buffer bytes |
|---:|---:|---:|---:|---:|
| 705600 | 16 | 14112 | 56448 | 112896 |
| 705600 | 32 | 14112 | 112896 | 225792 |
| 768000 | 16 | 15360 | 61440 | 122880 |
| 768000 | 32 | 15360 | 122880 | 245760 |

All four pass the extracted masks, rate lists, ranges and alignment tests. At 768000 Hz stereo 32-bit, the period reaches the exact limit. Even four extra frames (32 bytes, still aligned) exceed it. Eight periods at that size reach the buffer maximum. These calculations cover the initial setup. The HAL can change period size later at 0x99f90.

**Request path.** In audio_platform.ko, hw_params at +0x22774 divides buffer bytes by period bytes and calls q6asm_audio_client_buf_alloc_contiguous at +0x2277c. The allocator in audio_q6.ko checks the product against signed 32-bit capacity at +0x18ab0–0x18ac0 before page rounding. All four products fit. Allocation and physical stream registration at platform +0x22cb0 must succeed.

On the uncompressed prepare branch, the API version query at +0x22cec selects v5 for version 2 or above and v4 otherwise. The rate and channel count load at +0x22cf8 feeds the calls at +0x22d24 and +0x22d44. In audio_q6.ko, v5 saves the rate in w26 at +0x1e958 and stores all 32 bits at +0x1e9cc before apr_send_pkt at +0x1ea20. The v4 equivalents are +0x1e70c, +0x1e764 and +0x1e7b4. The send and wait paths can fail. The platform checks for a negative return at +0x22d48.

The next evidence needed is the actual selected output, final PCM parameters, DSP acknowledgement and measured clock on the matching stock build. No playback or device changes were performed. Android 14 compatibility remains blocked by section 7.6.

<details>
<summary>Reproduce the stereo frontend checks and negative controls</summary>

Continue the section 11.3 Python session with audio_platform.ko and audio_q6.ko from the same vendor/lib/modules directory. Keep assertions enabled. This checks the stock files and models host constraints without loading either module.

```python
platform=read('audio_platform.ko','e8b907042264ab554fb51c33e4c3ff8c5a3133bfea4380c304fe0768943903bc')
q6=read('audio_q6.ko','5b1c66036bccd179da87ff37e9b5291b0d46f6f1d7cfb3ce56272fda7fb3cc86')
def fields(b,p,fmt):return struct.unpack_from('<'+fmt,b,p)
data12=0x10cc98
cpu=fields(platform,data12+0x1980,'Q5I')
hw=fields(platform,0x35e40+0xbbd0,'I4xQ5I4x3Q2I')
_,formats,mask,low,high,cmin,cmax,bufmax,pmin,pmax,nmin,nmax=hw
known=fields(kernel,0x15f0198,'19I')
lists=[fields(platform,data12+p,'19I') for p in (0xace0,0x1afb8)]
assert all(fields(platform,data12+p+8,'II')==(19,0) for p in (0xacd0,0x1afa8))
assert fields(hal,0xb1b2c-0x3000,'i')==(0,)
count=fields(hal,0xb1218-0x3000+12,'I')[0]
assert count==2
def fits(r,width,frames,n):
    size=frames*2*(width//8)
    fmt={16:2,32:10}[width]
    return (r in known and all(r in values for values in lists)
            and bool(cpu[1]&mask&(1<<known.index(r)))
            and bool(cpu[0]&formats&(1<<fmt))
            and max(cpu[2],low)<=r<=min(cpu[3],high)
            and max(cpu[4],cmin)<=2<=min(cpu[5],cmax)
            and pmin<=size<=pmax and size%32==0
            and nmin<=n<=nmax and 256<=size*n<=bufmax)
for r,frames in [(705600,14112),(768000,15360)]:
    assert known.index(r) in (15,16)
    for width in (16,32):
        assert fits(r,width,frames,count)
        assert not fits(r,width,frames,1)
        print(r,width,frames,frames*width//4,frames*width//4*count)
assert fits(768000,32,15360,8)
assert not fits(768000,32,15364,2)
assert not fits(768000,32,15361,2)
assert not fits(768001,32,15360,2)
for pc,offset in [(0x1e764,68),(0x1e9cc,76)]:
    insn=fields(q6,0x7c+pc,'I')[0]
    assert insn==0xb9000000|((offset//4)<<10)|(31<<5)|26
```

</details>

## 13. Backend routing and clock requests

### 13.1 Application-rate fallback

**A 48 kHz processing request can coexist with a high-rate PCM stream.** The stock HAL tries audio_io_policy.conf at 0x8a308–0x8a328 and falls back to audio_output_policy.conf at 0x8a370–0x8a390. Only the latter was found in the vendor image (SHA-256 a19b5f63a86d6db26074e005451c479224f395c00cbd4c60fd63108fff021ac5). This separate file describes DSP application types. The section 10.1 XML describes Android ports.

- The deep_buffer entry has flag 8, PCM 16, 48000 Hz and app type 69936. For a matching 16-bit profile the search at 0x8ae40 skips rates below the request. After exhaustion, 0x8ae9c–0x8aedc retries at 48000 and stores 48000. Both 705600 and 768000 take that fallback given this list. The speaker branch can start at 48000 already (0x8afc4).
- A 32-bit PCM request cannot match that format list. The exact flags check at 0x8b170 excludes the direct profiles. The primary fallback at 0x8b208–0x8b210 and 0x8b288–0x8b290 can copy the default profile (48000, 16, 69937). A missing primary entry has a separate 48000/16 default at 0x8b244. These are application parameters, separate from the PCM width and rate.
- Before sending, the HAL calls audio_extn_utils_get_app_sample_rate_for_device at 0x8c598. Its jump table at 0x8bcf8 selects the platform rate adjustment at 0x8bda4 for sound device IDs 30, 32 and 64 (HDMI, DisplayPort and USB headset). Local speaker, line and headphone IDs 2, 8 and 9 skip that table. For ordinary high-rate PCM, a speaker device match at 0x8beb8 forces 48000, while a non-speaker can retain stream field +508. The result is read at 0x8bfb4 and stored as word three at 0x8c5f8 before mixer_ctl_set_array at 0x8c70c.

This identifies a potential conversion point. It does not establish the live application profile or the sample processing performed by DSP firmware.

### 13.2 Qualcomm processing rate

**The application rate reaches the Audio Device Manager (ADM) open request on two routing paths.** This is stronger evidence than the configuration file alone. It does not establish the frequency at the physical pins.

- In section 12's audio_platform.ko, the regular playback app-type setter at .text +0x20db8–0x20ddc reads the third mixer value at +88. When nonzero it replaces the rate in the 12-byte record passed to msm_pcm_routing_reg_stream_app_type_cfg. That function stores it at record +8 at +0x23e90. The table relocation at +0x23e5c targets .bss +0x689b0.
- With a nonzero app type, msm_pcm_routing_reg_phy_stream selects this same table at +0x24e84. It adds 8 to the indexed record at +0x24eac, loads the rate into w28 at +0x24ee0 and passes it in w2 to adm_open at +0x24f90–0x24fa4. Without an app type the alternative branch at +0x24eb4 uses backend data instead.
- In msm_pcm_routing_prepare, the nonzero app-type path also loads record +8 at +0x2b074–0x2b080 and passes it in w2 at +0x2b160–0x2b190. In audio_q6.ko, adm_open saves w2 in w24 at +0x4704. There are additional mode and topology checks, including a 48000 override at +0x4834 when the incoming w5 equals 2.

Given a successfully applied 48000 application record and the above nonzero app-type path, **both high-rate test cases fail an unchanged-rate check at ADM input** even if section 12's stream request passed. The DSP can have separate stream, processing and device rates. A measured resampling ratio or a claim that the DAC always runs at 48 kHz would go beyond this evidence. Confirm the live app record and processing topology before attributing native playback to the stock path.

### 13.3 Primary MI2S and DAC interface

**The ordinary deep-buffer branch requests 16-bit serial audio even for a 32-bit frontend.** This finding applies to update_hw_pcm_config_params with successful mixer writes. Later writers and specialized paths could change the values.

- In the stock HAL, the lookups at 0x96c50, 0x96c64 and 0x96c78 identify PRIM_MI2S_RX SampleRate, Format and Channels. The non-offload branch at 0x96cf4 selects format index 0. It writes this at 0x96d30 and channel index 3 at 0x96d60. In machine.ko, mi2s_rx_format_put maps index 0 to ALSA format 2 (S16_LE) at +0x600 and mi2s_rx_ch_put adds one at +0x784, producing four backend channels. The section 9.4 fixup applies these fields along with the selected rate. A 32-bit frontend does not establish 32-bit delivery to the DAC.
- Both boot trees give primary RX line mask 3. In audio_platform.ko, two set bits select +0xebd0. Mask 3 maps to mode 5 at +0xed00. Four channels select +0xf448 and mode 5 passes the mask at +0xf464. The rate loads from parameters +296 at +0xf500 and goes into the interface configuration at +0xf59c. Prepare calls afe_port_start at +0xf7e0 if the port needs starting.
- The primary playback descriptor at .data +0xefc0 admits four channels. The kernel es9038pro_dual_dai descriptor at 0x2107420 advertises up to two. Both masks include 705600 and 768000. The machine link byte at .rodata +0x8d40+161 is 0x44. In soc_pcm_open the test at 0xdf9aa0–0xdf9aa8 takes the early activation path, skipping the usual capability intersection. The descriptor difference alone cannot establish rejection or how the four transport channels map to analog outputs.

**Clock source and timing.** Both enabled sound nodes named sound (one per boot tree) provide four cells each for qcom,msm-mi2s-master and qcom,msm-mi2s-ext-mclk. The machine driver requests at least five at +0x4774 and +0x47b4. On those unmodified nodes the short reads skip the stores, leaving the zero-initialized primary fields at .bss +0x3c0+36 and +40. The first-user path selects external bit-clock ID 257 at +0x34a8–0x34c8 and skips the additional master-clock request at +0x34f8. This is an inference from stock files, subject to live tree and state changes.

The startup call at +0x34d4 reaches msm_mi2s_set_sclk. For playback it reads mi2s_rx_cfg at +0x36ec, selects a multiplier of 64 for format codes 6, 10 and 32 or 32 for S16_LE, then multiplies at +0x3730. The call at +0x3750 passes the result to afe_set_lpass_clock_v2. With the target rate already set, the expected S16_LE bit-clock requests are 22.5792 MHz at 705.6 kHz and 24.576 MHz at 768 kHz. These values describe a request for an external clock. The initial template is 48000 Hz and a subsequent user can skip setup at +0x3478. The order of mixer writes and startup therefore matters.

**Result.** The serial configuration can represent both rates. The modeled application record falls back to 48000 in all four cases. Neither a high-rate event nor an accepted frontend proves end-to-end native playback. No hardware was accessed.

<details>
<summary>Reproduce the application and interface checks</summary>

Continue the section 12.3 session with vendor/etc/audio_output_policy.conf copied to the current folder. The model assumes the ordinary deep-buffer flags, a matching 16-bit or unmatched 32-bit PCM format and the stock primary fallback. It checks selected instruction encodings and tables. It does not execute vendor code or measure the bus.

```python
import re
policy=read('audio_output_policy.conf','a19b5f63a86d6db26074e005451c479224f395c00cbd4c60fd63108fff021ac5').decode()
def profile13(name):
    body=re.search(r'(?m)^\s*'+name+r'\s*\{([^}]*)\}',policy).group(1)
    return dict(line.split() for line in body.splitlines() if line.strip())
deep,primary=map(profile13,('deep_buffer','default'))
assert deep['flags']=='AUDIO_OUTPUT_FLAG_DEEP_BUFFER'
assert primary['flags']=='AUDIO_OUTPUT_FLAG_PRIMARY'
def application13(rate,width):
    profile=deep if deep['formats']==f'AUDIO_FORMAT_PCM_{width}_BIT' else primary
    options=list(map(int,profile['sampling_rates'].split('|')))
    selected=next((x for x in options if x>=rate),None)
    if selected is None and any(x>=48000 for x in options):selected=48000
    return selected,int(profile['app_type'])
def op13(blob,pc):return fields(blob,124+pc,'I')[0]
assert [op13(platform,i) for i in (0x23e90,0x24ee0,0x24f90,0x2b080,0x2b160)]==[
    0xb900094c,0xb940011c,0x2a1c03e2,0xb9400114,0x2a1403e2]
assert [0x8bcf8+word(0x8bcf8+4*i) for i in (0,2,34)]==[0x8bd84]*3
assert word(0x96d2c)==0xe3a02000 and word(0x96d58)==0xe3a02003
assert op13(ko,0x600)==0x52800048 and op13(ko,0x784)==0x11000508
assert fields(ko,0x250f8+0x1008,'III')==(48000,2,2)
assert fields(ko,0x96a0+0x4eb8,'I')==(257,)
assert platform[0x35e40+0x118f+bin(3).count("1")]*4+0xeba0==0xebd0
assert platform[0x35e40+0x11b4+3]*4+0xf41c==0xf448
serial=fields(platform,data12+0xefc8,'Q5I')
codec=fields(kernel,0x2107420+0xd0,'Q5I')
assert serial[4:]==(1,4) and codec[4:]==(1,2)
assert not serial[0]&(1<<10) and serial[0]&codec[0]&(1<<2)
assert ko[0x96a0+0x8d40+161]&0xc0
assert op13(ko,0x3730)==0x1b0a7d29
for r in (705600,768000):
    assert serial[1]&codec[1]&(1<<known.index(r))
    assert rates[index(r)]==r
    for width,app in [(16,69936),(32,69937)]:
        assert application13(r,width)==(48000,app)
        print(r,width,app,48000,r*32)
```

</details>

## 14. FiiO playback services and startup order

### 14.1 Service selection and overrides

**Offline finding.** On the ordinary high-rate local PCM path, the HAL requests the stream rate at the serial mixer while retaining format index 0. I found no service write replacing the section 13 application-rate fallback. The fallback applies when that application profile is selected. Neither the fallback nor a serial request establishes the rate inside the DSP.

These are virtual addresses in the section 9.3 stock 32-bit HAL. `get_output_mode` at `0x96988–0x969b0` distinguishes local (0), USB (1) and A2DP (2). The physical selector in section 9.1 has a separate numbering scheme.

- At `0x3b634`, startup initializes processing flags. The reads at `0x9977c/0x997b0/0x997f8/0x9980c` cover All to DSD, DSD to PCM and EQ.
- Both the open helper (`0x98a40`) and service start (`0x99958`) call `0x98fa8`. For ordinary PCM with PCM-to-DSD, EQ and resampling marks clear, follow `0x9908c` to the unsigned comparison against 96,001 at `0x990a4–0x990b4`. Both 705,600 and 768,000 take `0x99134 → 0x99008 → 0x99018` and return false. A resampling mark can also take an earlier exit. This predicate alone cannot prove bypass.
- False selects the ordinary hardware update at `0x98ad4` and clears the processing mark at `0x99998` on service start. True sets the mark and starts processing at `0x99988–0x99990`. Worker creation appears at `0x9cf30/0x9cf90`. The write path tests the mark at `0x981ac` before the ring buffer at `0x981c4`.
- Ordinary PCM, DSD-to-PCM and MQA write format index 0 at `0x96d30/0x974bc/0x9772c`. PCM-to-DSD has its own branch at `0x98a5c`, open format 49 at `0x98a70` and mixer index 4 at `0x97b4c`. This exception does not establish wider native PCM.

**Scope of the service search.** Searching decompressed DEX and native libraries in `system/system/app/FiiOMusic/FiiOMusic.apk` found `setParameters` in classes3.dex and classes4.dex. None contained the literal strings `PRIM_MI2S_RX`, `App Type Cfg`, `mixer_ctl_set_value`, `/dev/snd/` or `tinyalsa`. The dynamic symbols of `vendor/lib/libfiioaqm.so` showed no direct mixer, open, write or ioctl calls. Indirect commands and other processes remain possible.

| Stock file | SHA-256 |
|---|---|
| FiiOMusic.apk | `2704b852a68bb081c9d9ded77a8167a6097c125ed6e35e7ece1962337a70d9f4` |
| libfiioaqm.so | `277d281a1e0a2034d1f1339717e4d04670dae024827ae37f375119f7668a67d9` |

### 14.2 Mixer and clock order

This trace follows a successful, fresh, local deep-buffer start with processing off and a route that needs enabling. Addresses follow call order across functions. Kernel addresses are Image offsets, and machine offsets refer to the section 13 module.

| Order | Stock path | Effect |
|---|---|---|
| 1 | HAL write at `0x4596c` → start_output_stream → `0x3b634` | Initialize flags. When the local device field at +476 is zero, `0x3b650 → 0x3b734` reaches update_deepbuffer_period_size at `0x3b74c`. For these high rates without PCM-to-DSD, `0x99fc4 → 0x99f90` sets 7,680 frames at stream +180. |
| 2 | select_devices at `0x3b90c` | Follow the application configuration update at `0x383fc` and route enable at `0x3861c` when required. The send at `0x35ea4` includes rate selection at `0x8c598` and the application mixer array at `0x8c70c`, before calibration at `0x35ec4` and route application at `0x36010`. |
| 3 | Local branch `0x3bd40–0x3bd48 → 0x3bdd4`, open helper at `0x3bdf0` | The helper copies stream +172…211 to stack +16…55 at `0x989ec–0x98a24`. It replaces format with 0 and channels with 4 at `0x98a20–0x98a30`, retaining rate, period and count. Stock vendor/lib/libtinyalsa.so maps format 0 to 16 bits in pcm_format_to_bits at Thumb `0x46e8–0x46fa`. |
| 4 | Ordinary update at `0x98ad4` | PRIM_MI2S_RX SampleRate at `0x96cc8` (index 11 or 12), then Format at `0x96d30` (0), then Channels at `0x96d60` (3). The playback info update at `0x98ce4` and change broadcast at `0x98cf0` precede the open. |
| 5 | pcm_open at `0x98de8` with stack +16 | DPCM frontend open calls backend startup at `0xdfc194`, then soc_pcm_open at `0xdf9750` and link startup at `0xdf9a94`. First user reaches machine +0x34d4 and the external clock request at +0x3750. An existing user can skip this at +0x3478. |
| 6 | Tinyalsa HW_PARAMS ioctl at `0x561c` inside pcm_open | Kernel `0xdfc7b0` calls backend hw_params, which reaches soc_pcm_hw_params at `0xdfaf20` for an eligible backend. Frontend parameters follow at `0xdfc7c0`. See sections 9.4 and 13.3 for fixup and interface setup. |
| 7 | pcm_is_ready at `0x98ea4`, pcm_prepare at `0x98eb4` | On successful return for local use case 0, the service start decision follows at `0x3c0e0–0x3c0f0`. Flag initialization and worker startup occur at different stages. |

**Implication.** Successful writes can replace the initial 48 kHz serial template before first-user clock setup. The expected requests are 22.5792 MHz and 24.576 MHz respectively. The separate application-rate decision occurs earlier. A broadcast can precede a failed open, and a shared backend can retain a previous clock. Neither case establishes the physical clock from the display.

### 14.3 Local PCM checks

**Revision to section 12.3.** Its stereo cases describe initial candidates. For the ordinary local helper in section 14.2, test the actual open request as four S16_LE channels. Both rates pass the checked host constraints. With two periods the results are as follows.

| Rate (Hz) | Period after update (frames) | Bytes per period | Buffer bytes | Bytes per period if initial 20 ms retained |
|---|---:|---:|---:|---:|
| 705600 | 7680 | 61440 | 122880 | 112896 |
| 768000 | 7680 | 61440 | 122880 | 122880 |

**Precision remains open.** Four 16-bit slots and two 32-bit samples both occupy eight bytes per frame. At HAL `0x98398 → 0x98870`, the format dispatch reads stream +248. Android PCM_32_BIT (3) takes `0x988e0 → 0x988e8`. For regular non-offload, non-mmap output, the buffer pointer and length go to pcm_write at `0x98980–0x98988` without a narrowing conversion in this helper. PCM_16_BIT (1) instead reaches `0x98918 → 0x9a25c` and pcm16_convert_pcm32 at `0x9a284`. This distinction warrants tracing sample order through the transport before inferring precision at the DAC.

Run after section 13.3 in the same Python session. These checks pin call sites, instructions and size limits. Branch reachability and ordering above come from static inspection. No live mixer, DSP or clock measurement was performed.

```python
def calls14(target,*sites):
    for pc in sites:
        assert word(pc)>>24==0xeb and branch(pc)==target
calls14(0x98fa8,0x98a40,0x99958)
assert [word(p) for p in range(0x990a4,0x990b8,4)]==[
    0xe59400f0,0xe3071701,0xe3401001,0xe1500001,0x2a00001e]
assert branch(0x990b4)==0x99134
for pc,target in [(0x3b634,0xaa240),(0x3b74c,0xaa270),(0x3b90c,0xa9f40),
                  (0x3bdf0,0xaa340),(0x98ad4,0xacd10),(0x98ce4,0xacd40),
                  (0x98cf0,0xacd50),(0x98de8,0xaa180),(0x98ea4,0xaa160),
                  (0x98eb4,0xaa1b0),(0x3c0f0,0xaa3d0)]:
    calls14(target,pc)
calls14(0xaa440,0x96cc8,0x96d30,0x96d60)
assert [word(p) for p in (0x98a20,0x98a28,0x98a2c,0x98a30,0x98dd0,0x98de4)]==[
    0xe3a00000,0xe58d0020,0xe3a00004,0xe58d0010,0xe28d7010,0xe1a03007]
assert word(0x99fc4)==0xe3a00c1e and branch(0x99fc8)==0x99f8c
assert word(0x99f90)==0xe58400b4
def kernel_call14(pc):
    w=fields(kernel,pc,'I')[0]
    assert w>>26==0x25
    return pc+4*(((w&0x3ffffff)^0x2000000)-0x2000000)
assert kernel_call14(0xdfc7b0)==0xdfae28
assert kernel_call14(0xdfaf20)==kernel_call14(0xdfc7c0)
assert max(cpu[4],cmin)<=4<=min(cpu[5],cmax)
assert cpu[0]&formats&(1<<2)
assert 4*16==2*32
for r,slot,initial in [(705600,11,14112),(768000,12,15360)]:
    assert index(r)==slot and application13(r,32)==(48000,69937)
    assert cpu[1]&mask&(1<<known.index(r)) and all(r in a for a in lists)
    assert max(cpu[2],low)<=r<=min(cpu[3],high)
    for frames in (7680,initial):
        size=frames*4*2
        assert pmin<=size<=pmax and size%32==0
        assert nmin<=count<=nmax and 256<=size*count<=bufmax
        print(r,slot,frames,size,size*count,r*32)
assert 15360*8==pmax and 15364*8>pmax
```
