# Binder translation and guest replay

[Port index](../README.md) · Research record

Reproduce in a disposable guest. See the [build chapter](../01-build.md) for the different linkage used on A. A recording service cannot validate the DAC.

## 15. Android 14 audio compatibility shim

### 15.1 Reproduce the dispatch failure

The host test used extracted libraries only. No Binder driver, running Android guest or R9 was involved. Repeating the proxy and Thumb branch walks from section 7.2 gave the same failure on both device tables. Direct dispatch gets 1/25 IDevice and 1/41 IPrimaryDevice calls right, including inherited operations.

Run the Python blocks in section 15 in order in one normal Python 3 session with GNU binutils on PATH. Use a working directory beside the r9 checkout containing the three extracted trees below. The tests use the section 7.2 addresses and digests. They check the proxy ID instructions, primary jump table and named call targets. The links from cases to calls rely on the prior branch walk. No vendor code is executed.

```python
from pathlib import Path
import hashlib, re, struct, subprocess
report = Path('../r9/Android 14 port/README.md').read_text()
table = report.split('IPrimaryDevice method IDs and call sites')[1].split('</details>')[0]
rows = [line.split(' | ') for line in table.splitlines() if re.match(r'^\| \d+ ', line)]
assert len(rows) == 49
def library(root, digest):
    path = Path(root, 'android.hardware.audio@6.0.so')
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    return data
pins = re.findall(r'`([a-f0-9]{64})`', report.split('### 7.2')[1].split('<details>')[0])
stock, gsi, vendor = map(library, ['system/system/lib64','gsi/system/lib64','vendor/lib'], pins)
rel = subprocess.check_output(['readelf','-Wr','vendor/lib/android.hardware.audio@6.0.so'],text=True)
slots = [line.split()[4] for line in rel.splitlines() if 'JUMP_SLOT' in line]
def verify_proxy(blob, addr, code):
    assert struct.unpack_from('<I',blob,int(addr,16))[0] == 0x52800001 | code << 5
client, server = {}, {}
for i, row in enumerate(rows,1):
    num, name, ga, handler, sa, case, call = row
    assert num == f'| {i}'
    if i <= 41:
        verify_proxy(gsi,ga,i)
        client[i] = name
    verify_proxy(stock,sa,i)
    offset, = struct.unpack_from('<H',vendor,0x48e6a + 2*(i-1))
    assert 0x49e6a + 2*offset == int(case,16)
    pc = int(call.split()[0],16)
    a,b = struct.unpack_from('<HH',vendor,pc-4096)
    # Positive Thumb BLX immediates on this build only.
    assert a & 0xfc00 == 0xf000 and b & 0xf801 == 0xe800
    target = ((pc+4)&~3) + ((a&1023)<<12) + ((b&2046)<<1)
    idx, remainder = divmod(target-0x77610,16)
    assert idx >= 0 and remainder == 0
    server[i] = re.search(r'BnHw(?:Primary)?Device\d+_hidl_(\w+?)EPN',slots[idx])[1]
    assert server[i] == handler
assert [i for i in client if client[i] == server[i]] == [1]
```

### 15.2 Test a scoped transaction shim

**Pass for dispatch only.** A simulated Android 14 client can address every standard method on this R9 build. Keep ID 1, add six to IDs 2–7 and add eight to IDs 8–41. For example, master volume goes to 8, output open goes to 17 and setVoiceVolume goes to 34. The expected methods come independently from the ELF checks above. Testing both endpoints covers 25 base operations and 16 additional primary operations.

The model assumes a known R9 backend, synchronous device methods and an already validated HIDL 6.0 descriptor represented by its short name. Inherited methods carry the declaring interface token. A real adapter must distinguish objects returned by openDevice and openPrimaryDevice and support inherited calls on primary objects. Keep IBase operations such as interfaceChain on their generated path outside this translator. The ten rejection cases include an IBase ID, a stream object, a one-way call and incorrect tokens. No standard translation lands on a FiiO extension.

```python
device, primary = 'IDevice', 'IPrimaryDevice'
def translate(endpoint, token, code, flags=0):
    if flags != 0 or type(code) is not int:
        raise ValueError
    if endpoint == device and not 1 <= code <= 25:
        raise ValueError
    if endpoint not in (device,primary) or not 1 <= code <= 41:
        raise ValueError
    if token != (device if code <= 25 else primary):
        raise ValueError
    return code if code == 1 else code + (6 if code <= 7 else 8)

for endpoint, limit in [(device,25),(primary,41)]:
    outputs = set()
    for code in range(1,limit+1):
        token = device if code <= 25 else primary
        mapped = translate(endpoint,token,code)
        assert server[mapped] == client[code]
        outputs.add(mapped)
    assert len(outputs) == limit
    assert set(range(1,limit+9))-outputs == {2,3,4,5,6,7,14,15}
for bad in [(device,device,0),(device,primary,26),(primary,device,26),
            (primary,primary,1),(primary,primary,42),(primary,primary,49),
            ('IStream',device,2),(device,'IStream',2),(device,device,2,1),
            (device,device,256067662)]:
    try:
        translate(*bad)
    except ValueError:
        continue
    raise AssertionError(bad)
```

### 15.3 Parcel calls and adapter placement

**A narrow client adapter is worth guest testing.** The R9 manifest declares android.hardware.audio@6.0::IDevicesFactory/default over hwbinder. The GSI HAL adapter and stock vendor implementation each depend on their respective audio 6.0 bindings and libhidlbase. These are declared dependencies. Confirm the selected version and loaded library paths in the guest.

For all 41 shared methods the two ARM64 client libraries have the same declaring proxy and ordered list of direct calls through the procedure linkage table to Parcel and embedded helpers. Each includes a token write. In particular the effect IDs use writeUint64, consistent with the vendor readUint64 in both effect handlers (entries 0x3913c and 0x39260). ARM64 unsigned long and ARM32 unsigned long long in these signatures both carry 64 bits.

This strengthens the section 7.6 sample checks. It does not compare token values, buffer contents, indirect reply readers, runtime object ownership or error paths. The test scans instructions in address order. Include the extracted manifest and two additional libraries named below from the section 7.1 images.

```python
def proxy_calls(path, blob, plt):
    def output(*args):
        return subprocess.check_output([*args,path],text=True)
    jumps = [line.split()[4].split('@')[0] for line in output('readelf','-Wr').splitlines()
             if 'JUMP_SLOT' in line]
    targets = {plt+32+16*j:name for j,name in enumerate(jumps)}
    symbols = output('nm','-DSC')
    result = {}
    for pc,size,owner,name in re.findall(
            r'^(\w+) (\w+) T .*::BpHw((?:Primary)?Device)::_hidl_(\w+)\(',symbols,re.M):
        start = int(pc,16)
        calls = []
        for pos in range(start,start+int(size,16),4):
            op, = struct.unpack_from('<I',blob,pos)
            if op >> 26 != 0x25:
                continue
            dest = pos + 4*(((op&0x3ffffff)^0x2000000)-0x2000000)
            symbol = targets.get(dest,'')
            if 'Parcel' in symbol or 'Embedded' in symbol:
                calls.append(symbol)
        assert sum('writeInterfaceToken' in s for s in calls) == 1
        result[name] = (owner,calls)
    return result
old = proxy_calls('system/system/lib64/android.hardware.audio@6.0.so',stock,0xa3f40)
new = proxy_calls('gsi/system/lib64/android.hardware.audio@6.0.so',gsi,0xad470)
assert set(new) == set(client.values()) and set(old) == set(server.values())
for code,name in client.items():
    assert new[name][0] == ('Device' if code <= 25 else 'PrimaryDevice')
    assert new[name] == old[name], name
for name in ('addDeviceEffect','removeDeviceEffect'):
    assert any('writeUint64' in s for s in new[name][1])

import xml.etree.ElementTree as ET
manifest = ET.parse('vendor/etc/vintf/manifest.xml')
audio, = [h for h in manifest.findall('hal') if h.findtext('name') == 'android.hardware.audio']
assert audio.get('format') == 'hidl' and audio.findtext('transport') == 'hwbinder'
assert audio.findtext('fqname') == '@6.0::IDevicesFactory/default'
for path,digest in [
    ('gsi/system/lib64/libaudiohal@6.0.so','c7be8a4becd1270098c327525220cb2be5e61aaa12d6f51340f2e9afb379250e'),
    ('vendor/lib/hw/android.hardware.audio@6.0-impl.so','ae93a74175603e31aa1e44452ec5943ac159f25605476e1ffe4cfee3d9156e73')]:
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
    dynamic = subprocess.check_output(['readelf','-d',path],text=True)
    for soname in ('android.hardware.audio@6.0.so','libhidlbase.so'):
        assert f'Shared library: [{soname}]' in dynamic
```

### 15.4 Guest test plan

Select the private binding only for a verified R9 backend. The HIDL version alone cannot identify it. Keep system Binder libraries unchanged and avoid competing registrations for the factory name.

- [x] Exercise the R9 layout with a 64-bit client and 32-bit recording service over hwbinder. Verify the standard control, the original mismatch, all 41 translated method IDs, typed control examples, stream metadata, rejected configurations and service restart. See [section 16](#161-results-per-service).
- [x] Test generated client discovery, both factory returns and live input and output Binder references against guest fixtures. See [section 17](#17-generated-audio-bindings-in-the-guest).
- [ ] Verify full payloads and error paths beyond the tested examples. Test callback registration, shared queues, reference cleanup and recovery of cached handles.
- [x] The [A trial](../../docs/android-14-handoff.md#physical-audio-binding-trial) loaded the primary through a direct private dependency.
- [ ] Repeat the loaded-path and unrelated-client checks on rebuilt r17 libraries and verify actual output.

## 16. Isolated Android 14 Binder guest

**The scoped translation worked over real kernel Binder with a recording service.** The unmodified mapping still fails. Three independent guest boots passed after a clean offline preparation. Each boot used one ARM64 client and two successive ARM32 service processes. Each service received 135 synchronous calls with replies and one final call interrupted deliberately. No R9, USB connection, ADB session or device image change was involved.

### 16.1 Results per service

| Guest test | Observed |
|---|---|
| Standard IDs against standard layout | 41/41 names and descriptors matched |
| Standard IDs against R9 layout | 1/41 matched, reproducing section 7.2 |
| Translated IDs against R9 layout | 41/41 matched, including inherited operations |
| Master volume and mute | Eight calls set and read back 0.25 and 0.75, then true and false in the corresponding rounds |
| Input and output buffer fixtures | Both directions transferred a 48-byte address, 88-byte config and 16-byte header with a nested 32-byte test buffer. Both echoed 48000 Hz and rejected zero Hz with fixture status −22 |
| Exit during initCheck | The client received BR_DEAD_REPLY. After the first exit it launched a replacement service and repeated every check on the same client connection |

The [probe](../../scripts/audio-guest/probe.c) uses Android 14 libhidlbase Parcel routines and Binder scatter/gather transactions on /dev/hwbinder. It checks the relocated child pointer and contents in the receiving process. The 41-method sweep sends only a descriptor and code and checks a diagnostic name reply. The two method lists come from section 7.2. The service selects handlers using its own table, independently of the translation arithmetic. The twelve typed calls use test replies and synthetic metadata. No stream object or sound is produced.

**Scope.** QEMU 10.0.13 emulates a Cortex-A57 with 512 MiB RAM, no NIC, no host disk and no passthrough. The guest runs the Google UQ1A.231205.015 linkers, Bionic and HIDL libraries on Debian ARM64 Linux 6.12.117 with its matching Binder module, protocol 8. Both sides use the Google runtime. The test supplies a minimal init and explicit library paths. The linker warns about the missing generated linkerconfig. This guest did not exercise Android framework startup, production namespaces or SELinux enforcement.

The recording process occupies Binder handle zero directly in this private guest. The client explicitly selects the translation for the R9 fixture. This setup exercises actual cross-process IPC without hwservicemanager, generated audio proxies, the FiiO HAL or automatic discovery. The restart check covers a new context manager, not recovery of cached factory or stream handles.

### 16.2 Offline replay

Use a fresh directory outside Git on Debian 13 x86-64 with Bash, Python 3, coreutils, findutils, dpkg-deb, xz, Linux UAPI headers, libLLVM19 and the distribution runtime libraries. The [package list](../../scripts/audio-guest/packages.sha256) records SHA-256 and Debian archive paths for the additional tools and kernel. Supply the original .deb basenames in a flat cache. Package hashes were checked against signed Debian trixie indexes. Use the section 7.1 Google image extracted with system/lib, system/lib64 and system/system_ext/apex under its root. The [runtime list](../../scripts/audio-guest/runtime.sha256) pins all 36 guest files including the section 17 and 18 libraries. Keep all extracted files outside the checkout.

```bash
guest=/absolute/path/to/r9/scripts/audio-guest
bash "$guest/prepare.sh" /absolute/path/to/deb-cache /absolute/path/to/extracted-gsi
bash "$guest/run.sh"
```

[Preparation](../../scripts/audio-guest/prepare.sh) unpacks locally without installing packages. The [runner](../../scripts/audio-guest/run.sh) verifies the runtime, kernel and module, builds both test binaries, boots a temporary ramdisk and requires the R9 GUEST PASS marker. Repeat only the runner for subsequent boots. No network access or root privileges are needed for replay.

Section 17 follows up on the generated client, registration and stream references.

## 17. Generated audio bindings in the guest

**The guest client discovered the registered factory and used both returned streams.** The Android 14 proxy sent master volume to the wrong R9 handler without translation. The private binding corrected that call and completed both stream paths. This supports continuing with a scoped client adapter. For subsequent physical primary initialization see the [A trial](../../docs/android-14-handoff.md#physical-audio-binding-trial).

### 17.1 Registration and discovery

Three processes used the section 16 guest kernel. The ARM64 [client](../../scripts/audio-guest/client.cpp) called the GSI's generated HIDL service manager 1.0 and audio 6.0 proxy methods. Two separate ARM32 processes ran the [test registry and recording factory](../../scripts/audio-guest/registry.c). Only the registry held context handle zero. The kernel transferred the factory, device and stream references between processes.

1. The factory sent an IServiceManager add request with an embedded default instance name and a strong local Binder node. The fixture constructs this wire request manually. The registry issued a nested IBase interfaceChain call and checked IDevicesFactory followed by IBase before accepting the handle. The fixture rejected a duplicate registration by design.
2. The generated BpHwServiceManager::get returned null for the missing instance and a non-null remote object for android.hardware.audio@6.0::IDevicesFactory/default. The client used that object's Binder reference to construct the factory proxy.
3. Generated openDevice("primary") and openPrimaryDevice callbacks supplied distinct device proxies. The client called the generated control and stream methods while their callback references were live.

### 17.2 Control and stream results

| Path | Guest observation |
|---|---|
| Original GSI control | The 0.375 volume request reached ID 2, assigned to setMasterVolumeDac on the R9. The mock deliberately returned an error. This establishes the collision only. |
| Translated IDevice | ID 8 decoded volume 0.375. ID 17 carried the output open to device node 102. |
| Translated IPrimaryDevice | Inherited ID 12 decoded mute true. ID 18 carried the input open to primary node 103. |
| Output | Node 105 received IStream getSampleRate at ID 4 and close at ID 26. The proxy returned the fixture's 48000 Hz. |
| Input | Node 104 received the same two operations and returned the fixture's 44100 Hz. |

The generated clients serialized device strings, a 48-byte address, an 88-byte config and a nonempty metadata vector. The service checked a 12-byte output track or 64-byte input track, then returned a strong stream node and echoed the config. The client checked both callback results and used the returned proxies for the query and close. Rates are test values. No samples were transferred.

### 17.3 Replay and limitations

Start with section 16.2 preparation in a fresh directory. The updated lists include the four GSI binding libraries and three compile-time header packages. Older prepared directories lack these files. Run all three modes in the prepared directory.

```bash
bash "$guest/run.sh" control
bash "$guest/run.sh" bindings
bash "$guest/run.sh" baseline
```

All three boots passed. Control requires evidence of the expected rejection. Bindings requires successful callbacks on both paths. Baseline reruns section 16, including service death and replacement. Check the runner exit status because the generic guest completion line alone does not distinguish the two generated-client outcomes.

The [binding builder](../../scripts/audio-guest/bindings.py) verifies the section 7.2 GSI hash and each original transaction instruction. In the temporary guest copy it remaps 40 device constants by method name and confirms the changed instruction set. ID 1, factory and stream methods stay unchanged. The guest variant SHA-256 was `5c9908fd2590b901b62eba6f4855f58a61877c3b1f487508b499c5e5ec166e23`. The extracted original stays intact. No modified binary is checked in.

The client uses build-specific C++ ABI declarations and pins its top-level references until guest exit. This tests generated methods against a small registry and mock service. It does not establish compatibility with production hwservicemanager, VINTF, SELinux, the Android linker namespaces or the vendor HAL. The section 16 linker warning is still present. Stream close does not establish reference cleanup, queue operation or playback.

Section 18 checks the wider platform requirements before further audio work.
