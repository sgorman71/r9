# VINTF and service declarations

[Port index](../README.md) · Research record

Use the [§16.2 runtime](15-binder.md#162-offline-replay) first. Follow with [policy](../../docs/android-14-policy.md) and [service validation](../06-fiio-experience.md).

## 18. Framework and vendor VINTF compatibility

**The pinned Google Android 14 framework and R9 Android 12 vendor descriptors pass in both directions.** No additional mandatory HAL mismatch surfaced. The build must include the system_ext VNDK 31 declaration. The section 17 audio mismatch remains possible even with a VINTF pass.

### 18.1 Guest matrix tests

The [guest probe](../../scripts/audio-guest/vintf.cpp) calls the Google image's ARM64 libvintf.so. It loads both manifests and both matrices through VintfObject, checks each manifest against the opposite matrix with HalManifest::checkCompatibility, then runs VintfObject::checkCompatibility. The [staging script](../../scripts/audio-guest/vintf.py) pins the XML trees by file count and SHA-256 over sorted relative paths and file hashes. The candidate used 20 vendor, 16 Google system and one Google system_ext XML files. No separate product or vendor/odm VINTF XML appeared in the inspected images. The stock comparison uses 12 stock system XML files and one stock system_ext file with the same Android 14 checker.

| Profile | Input change | Device vs framework | Framework vs device | Combined return |
|---|---|---|---|---|
| stock | R9 Android 12 descriptors throughout | Pass | Pass | 0 |
| gsi | Google system and bundled system_ext with R9 vendor | Pass | Pass | 0 |
| mixed | Google system with stock system_ext XML | Pass | Pass | 0 |
| kernel | Google candidate with stock kernel facts added | Pass | Pass | 0 |
| no-ext | Omit system_ext XML | Pass | Fail, VNDK 31 absent | 1 |
| missing-hal | Remove Google allocator fragment | Pass | Fail, IAllocator/ashmem absent | 1 |
| bad-policy | Change vendor policy version to 99.0 | Fail, unsupported version | Pass | 1 |
| bad-kernel | Limit Binder devices to binder alone | Fail, missing hwbinder and vndbinder | Pass | 1 |

The last four rows are deliberate negative controls on temporary guest copies. All eight tests produced their expected results. Both system_ext variants declare VNDK 31. Only the XML was swapped in the mixed test. This gives no assurance about using stock system_ext binaries with Android 14.

**Framework requirements.** The R9 manifest targets framework compatibility matrix (FCM) level 4. The Google image includes levels 4–8. All 61 HAL entries in its level 4 matrix are optional. The vendor SELinux policy version 31.0 is listed in compatibility_matrix.device.xml. This checks the version declaration only.

**Vendor requirements.** The R9 device matrix requires VNDK 31, system SDK 29 and six HIDL instances. The Google framework supplies ISensorManager/default, IAllocator/ashmem, IServiceManager/default, IMapper/ashmem, ITokenManager/default and Wi-Fi IKeystore/default. The service manager's 1.2 declaration satisfies the requested 1.0 interface.

### 18.2 Kernel requirements

QEMU runs a Debian kernel. To check the R9 independently, the kernel profiles read the exact decompressed stock Image from section 8.4, extract the embedded IKCONFIG and place its settings and version 4.19.157 into a temporary device manifest. The library's kernel check is enabled with flag 4. RuntimeInfo is excluded so the guest cannot supply its own kernel or AVB measurements.

The 4.19 branch at FCM 4 requires at least 4.19.42. A separate XML comparison matched all 227 settings from three applicable groups including the ARM64 conditions. Removing the two additional Binder device names from the synthetic manifest triggered the expected failure in libvintf. Keep the declared target level for upgrade planning. Raising the target would change the requirements. For example, the level 5 4.19 rules require CONFIG_DEBUG_FS=n while the R9 has y, and level 6 requires at least 4.19.191 for that kernel family.

### 18.3 Other services and feature risks

The 88 vendor HAL XML entries include repeated packages and multiple versions. A declaration says what the image advertises. It cannot establish that a service starts, registers or works with Android 14.

| Area | R9 declarations or finding | Follow-up |
|---|---|---|
| Audio | HIDL 6.0 audio and effect factories | Preserve the section 17 translation test. The VINTF pass did not detect the transaction collision. |
| Display | Composer 2.1, allocator and mapper 3.0 and 4.0 | Test the graphics libraries and both mapper architectures in the intended linker namespaces. |
| Connectivity | Bluetooth HCI 1.0, Bluetooth audio 2.0, Wi-Fi 1.5, supplicant 1.4, hostapd 1.3, USB 1.0 | Confirm framework client support and vendor service startup. |
| Power and lighting | AIDL IPower/default and ILights/default | Check registration and policy before any functional trial. |
| Security and boot | Keymaster 4.0, Gatekeeper 1.0, boot control 1.1 fragment | Key storage, verified boot and rollback remain separate gates. |

**Two optional framework services disappear in the Google candidate.** The R9 device matrix marks both optional. The stock system manifest declares them. Neither the Google framework XML nor the GSI file listing contains the corresponding service. The mixed XML profile does not restore the missing stock system manifest entries.

- The stock system_ext executable qccsyshalservice provides the QCC service. The vendor executable qcc-trd and both architectures of libqcc_file_agent.so and libqdma_file_agent.so import IQccsyshal::getService.
- The stock system executable sigma_miracasthalservice provides the Sigma Miracast service. Both vendor architectures of libmiracast.so import Isigma_miracast::getService.

These imports establish possible callers. Whether the R9 uses them, retries indefinitely or tolerates absence is unknown. Inspect init triggers and failure handling before deciding whether to port either provider.

**Vendor extension.** android.hardware.quectelat@1.0::IQuectelat/default is present on vendor but absent from the Google framework matrices. The stock system clients mango-lwm2m and libquecteltel.so import its getService method. Neither client was found in the GSI. This requires a separate extension and unused-HAL review if those features matter. The guest did not run the full VTS suite or metadata-based deprecation and unused-HAL checks.

### 18.4 Replay

Use the section 16.2 clean setup with the current runtime list. Keep inputs outside Git. Under the input root, preserve the extracted etc/vintf directories beneath vendor, system/system, system_ext, gsi/system and gsi/system/system_ext. Add the section 8.4 decompressed Image as kernel at that root. The runner stages only the required XML and reads the kernel locally for the two kernel profiles. It never boots the R9 image.

```bash
inputs=/absolute/path/to/input-root
for profile in stock gsi mixed kernel no-ext missing-hal bad-policy bad-kernel; do
    bash "$guest/run.sh" vintf "$inputs" "$profile" || exit 1
done
```

The runner requires the expected direction and diagnostic on each negative control. A clean preparation also passed the kernel profile and all three section 17 modes. To repeat the optional caller checks with GNU binutils, include the binaries below under the same partition roots.

```bash
(
    cd "$inputs" || exit 1
    for file in vendor/bin/qcc-trd vendor/lib{,64}/lib{qcc_file_agent,qdma_file_agent,miracast}.so \
                system/system/bin/mango-lwm2m system/system/lib64/libquecteltel.so; do
        printf '%s\n' "$file"
        nm -DC "$file" | grep -E '::(IQccsyshal|Isigma_miracast|IQuectelat)::getService' || exit 1
    done
)
```
