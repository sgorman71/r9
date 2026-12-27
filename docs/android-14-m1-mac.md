# Reproduce the R9 Android 14 lab on an Apple M1 Mac

This runbook is for an agent working on a Mac with the owner's authorization. **Keep the R9 disconnected.** The goal is a repeatable Android 14 API 34 guest with the November 2024 Android 12 FiiO vendor stack, API 31 and VNDK 31. M1 in the milestone names means inventory. It is independent of the Mac chip.

## Decide what to test

This is a reproduction reference. For routine changes, select only the steps that can change a decision about a functional R9 port. Before starting, write down the unresolved behavior, the result that would change the next implementation step, the cheapest way to observe it and a stop condition. Skip a run when success and failure would lead to the same action.

| Question | Start here | When to run a full guest |
| --- | --- | --- |
| Did a report or capture parser improve? | Synthetic failures and existing private logs | Only if a required event was never captured and that event affects the port decision. |
| Do ABI, service actions or audio requests match? | Pinned image inspection, policy tests or a short Binder recorder run | When real framework dispatch, service ordering or audio queue behavior is the uncertainty. |
| Does a graphics fix let Android apps run? | Host buffer tests and the smallest affected guest profile | Confirm a meaningful change in app startup or stability. Stop once there is evidence for the decision. |
| Is the integrated build ready for milestone review? | Review existing evidence against [M5](../backlog.md#android-14-port) | Cold boot the candidate after relevant changes. Repeat for a specific reproducibility question. |

Prefer evidence about boot stability, usable apps, FiiO service behavior and audio delivery. Treat improvements to emulation as useful when they unlock one of those checks. A saved VM state is only diagnostic and must match the exact build. This runner currently starts fresh. Never use a resumed session to certify cold boot or infer physical hardware compatibility.

## Choose the host

The verified host is Debian 13 amd64 on x86-64 Linux. The Mac setup below is a proposed way to reproduce that environment. It has not been run on Apple silicon. Do a timing trial before promising completion.

| Layer | Configuration | Reason |
| --- | --- | --- |
| Mac | [UTM](https://mac.getutm.app/) in **Emulate** mode | The pinned host binaries and library paths require Linux amd64. |
| Build VM | Debian 13 trixie **amd64**, minimal installation, ext4 | Runs the repository scripts, Clang 19, secilc, ext4 tools and pinned QEMU. |
| Android guest | QEMU virt, TCG, ARM64 kernel, ARM64 and 32-bit ARM userspace | Replays both Zygotes, Binder and the original ABI checks. The framework guest uses 3 virtual CPUs and 4 GiB RAM. |

This involves two layers of CPU emulation. Apple silicon cannot directly execute the 32-bit ARM side. An ARM64 VM with HVF or a stock Android Studio emulator changes the test. A future speed experiment could run native ARM64-hosted QEMU with TCG against the same images. Record new tool hashes and repeat the controls in a separate branch before comparing results. Never substitute a different binary under a trusted filename or skip a hash check.

1. Read [AGENTS.md](../AGENTS.md), [roadmap](android-14-roadmap.md) and [backlog](../backlog.md). Get permission before installing software on the Mac. Use an existing approved UTM installation if available. Obtain the Debian 13 amd64 netinst ISO from [Debian](https://www.debian.org/CD/netinst/) or the [Debian CD archive](https://cdimage.debian.org/cdimage/archive/). Check the signed SHA256SUMS using [Debian's verification instructions](https://www.debian.org/CD/verify) and compare the ISO with `shasum -a 256`. Record macOS, chip, RAM, UTM version and ISO digest.
2. Create a new emulated x86_64 Linux VM using Q35, UEFI, a multi-core CPU model such as max, and 4 vCPUs if available. Prefer 8–12 GiB guest RAM on a 16 GiB or larger Mac. The cloud reference had 16 GiB available. On an 8 GiB Mac, memory pressure may prevent a full run. Measure before proceeding. Keep the Mac powered and awake. Use `caffeinate -i` in a Mac terminal during long runs.
3. Use a sparse **32 GiB** virtual disk, guided ext4 partitioning and a minimal OS without a desktop. Keep at least 32 GiB physical space available for disk growth plus the installer. Avoid duplicate VM snapshots. Check actual free space at every stage. Keep one working set and run guests serially. Use a case-sensitive Linux filesystem with executable files and symlinks. Avoid macOS shared folders, cloud sync and USB sharing. Disable clipboard sharing, port forwarding and device passthrough. Use temporary NAT only to fetch dependencies. Eject the installer after installation.
4. Use a normal Linux user and Bash. Only OS package installation needs root. If sudo is absent, run the two apt commands from an administrator shell. Do not run any Android init script on the host. Never use ADB, fastboot, real block devices, signing keys, device credentials or physical peripherals. No full AOSP tree, Android SDK, NDK or KVM is required.

## Fetch and verify inputs

Inside Debian, use one Bash session. The distro QEMU package below supplies host shared-library dependencies. The launchers select the separately extracted, hash-checked executable. Use an authorized GitHub login for a private checkout. Keep tokens out of command lines, scripts and logs.

```bash
set -euo pipefail
umask 077
test "$(dpkg --print-architecture)" = amd64
test "$(uname -m)" = x86_64
sudo apt-get update
sudo apt-get install --no-install-recommends git ca-certificates curl python3 bash coreutils \
  findutils grep sed gawk diffutils make build-essential binutils dpkg xz-utils bzip2 gzip \
  cpio unzip file openssl libsepol2 libllvm19 qemu-system-arm e2fsprogs libasan8 libubsan1 iproute2
git clone https://github.com/sgorman71/r9.git
cd r9
git status --short --branch
git rev-parse HEAD
test -f scripts/framework-guest/canvas.c
git check-ignore -q inbox/private-test
mkdir -p inbox/cache inbox/lab/tools inbox/tmp
export TMPDIR="$PWD/inbox/tmp"
python3 -c 'import sys, bz2, lzma, zlib; assert sys.version_info >= (3,11)'
readelf --version
df -h .
free -h
```

Record the exact commit. For later replays check out that commit in a fresh clone. The reference used Python 3.12.14, binutils 2.44 and libsepol2 3.8.1-1. Debian's Python may differ. Resolve any generated hash difference before advancing. Reuse owner-provided unmodified archives if present. Download only with entitlement to the source material. The [input manifest](../scripts/r9-inputs.json) pins both ZIPs and individual image contents.

```bash
fetch() {
    local url=$1 dest=$2
    if [[ ! -f $dest ]]; then
        curl --fail --location --retry 3 --proto '=https' --proto-redir '=https' \
          --output "$dest.part" "$url"
        mv "$dest.part" "$dest"
    fi
}
fetch https://fiio-test.fiio.net/R9-A12beta-20241105.zip inbox/R9-A12beta-20241105.zip
gsi=aosp_arm64-exp-UQ1A.231205.015-11084887-e291b838.zip
fetch "https://dl.google.com/developers/android/udc/images/gsi/$gsi" "inbox/$gsi"
python3 - <<'PY'
import hashlib, json, pathlib
for entry in json.loads(pathlib.Path('scripts/r9-inputs.json').read_text()).values():
    path = pathlib.Path('inbox', entry['archive'])
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    if digest != entry['sha256']:
        raise SystemExit(f'Wrong archive {path}')
    print(path, digest)
PY
fetch 'https://android.googlesource.com/platform/external/avb/+/refs/tags/android-14.0.0_r1/avbtool.py?format=TEXT' inbox/avbtool.b64
base64 -d inbox/avbtool.b64 >inbox/avbtool.py
echo '1f1fddd2764eba76dc659415406062251edcf2eb6b4e83b0f01d0224cd631281  inbox/avbtool.py' | sha256sum -c -
echo 'e7d3980298e4c1375f17b987d98006d6969c1a439d4e3ead74ac3c1276493b9c  /usr/lib/x86_64-linux-gnu/libsepol.so.2' | sha256sum -c -
```

Use both [lab](../scripts/r9-lab.sha256) and [audio](../scripts/audio-guest/packages.sha256) manifests. Together they pin the Debian kernel and modules, static ARM64 BusyBox, QEMU, cpio, filesystem tools, Clang, LLD, libc++ headers and cross development packages. Extract locally with dpkg-deb. Never install the ARM64 kernel on the Mac or build VM.

```bash
{
    cat scripts/r9-lab.sha256 scripts/audio-guest/packages.sha256
    echo '6654e0322d678e51cb2ce0d741c3feac44fe38c234a567a7cbb3c1ccc838dc5a pool/main/s/secilc/secilc_3.8.1-1_amd64.deb'
} | awk 'NF == 2 {print $1, $2}' | sort -u >inbox/packages.lock
while read -r digest path; do
    deb="inbox/cache/${path##*/}"
    fetch "https://deb.debian.org/debian/$path" "$deb"
    printf '%s  %s\n' "$digest" "$deb" | sha256sum -c -
    dpkg-deb -x "$deb" inbox/lab/tools
done <inbox/packages.lock
tools=$PWD/inbox/lab/tools
compiler=$tools/usr/bin/secilc
(
    cd "$tools"
    for manifest in compiler runtime netlink netfilter; do
        sha256sum -c "../../../scripts/framework-guest/$manifest.sha256"
    done
    export LD_LIBRARY_PATH="$PWD/usr/lib/x86_64-linux-gnu"
    usr/bin/qemu-system-aarch64 --version
    usr/bin/clang-19 --version
    usr/bin/ld.lld-19 --version
    usr/sbin/mke2fs -V
    usr/bin/secilc --help >/dev/null || test "$?" = 1
)
df -h .
```

If a URL has expired, use the exact version at [Debian Snapshot](https://snapshot.debian.org/) or the owner's verified cache. For a Debian snapshot use `https://snapshot.debian.org/archive/debian/YYYYMMDDThhmmssZ/` followed by the listed pool path for a date when the package existed. Verify the same digest. Never accept an HTML login page or substitute newer firmware. Check missing shared libraries with `ldd` on verified amd64 tools using the same library path. Keep LD_LIBRARY_PATH scoped to those tools. The ARM64 BusyBox is guest-only.

**Disconnect the VM network in UTM now.** Check `ip route` for no default route. Keep the Mac offline from the guest, including during troubleshooting. From this point run as an unprivileged user at the checkout root. On shell restart restore `set -euo pipefail`, `umask 077`, TMPDIR, tools and compiler above. Keep outputs in ignored inbox paths. Use new names for repeated runs. Never delete the owner's inputs to free space.

## Host tests

Run these before spending hours on emulation. The C tests use local buffers and Unix socket pairs. They need no network or Android device. A synthetic-only Python run skips capture-dependent tests. Run the fixture-backed checks below as well.

```bash
mkdir inbox/host
sh -n scripts/framework-guest/init.sh
sh -n scripts/framework-guest/permission-check.sh
for script in scripts/{service,audio,framework}-guest/run.sh; do bash -n "$script"; done
python3 -B tests/test-r9-inventory.py
python3 -B tests/test-r9-startup.py
python3 -B tests/test-r9-canvas.py
flags=(-Wall -Wextra -Werror -O1 -ffunction-sections -Wl,--gc-sections)
gcc "${flags[@]}" tests/test-r9-display.c -o inbox/host/display
inbox/host/display
for mode in control canvas; do
    extra=()
    if [[ $mode == canvas ]]; then extra=(-DR9_CANVAS); fi
    gcc "${flags[@]}" "${extra[@]}" -std=gnu11 -fsanitize=undefined -fno-sanitize-recover=all \
        tests/test-r9-virtual-display.c -o "inbox/host/$mode"
    "inbox/host/$mode"
done
gcc -std=c11 -Wall -Wextra -Werror -no-pie -fsanitize=address,undefined \
    tests/test-r9-canvas.c -o inbox/host/buffers
inbox/host/buffers
```

## M1 through M3

Use one private workspace. Allow about 5 GiB for run1 beyond the ZIPs. The clean GSI path needs another 7,571,714,048 free bytes. The cached path below revalidates the inputs and needs space for a temporary GSI. Check disk space before each build. If space is tight, stop and retain all evidence. Only reclaim disposable outputs created by this run after successful comparisons.

```bash
python3 -B scripts/r9-inventory.py inbox inbox/run1
python3 -B tests/test-r9-inventory.py inbox/run1
sha256sum inbox/run1/*.jsonl
rc=0
python3 -B scripts/r9-policy.py inbox/run1 "$compiler" inbox/policy || rc=$?
test "$rc" = 1
python3 -B tests/test-r9-policy.py inbox/policy
python3 -B scripts/r9-candidate.py inbox/run1 "$compiler" inbox/candidate1
python3 -B tests/test-r9-candidate.py inbox/candidate1 "$compiler"
python3 -B scripts/r9-gsi.py inbox inbox/gsi-a --cache inbox/run1 inbox/candidate1
make -C inbox/gsi-a verify
python3 -B tests/test-r9-gsi.py inbox/gsi-a
python3 -B scripts/r9-resolve.py inbox/run1 inbox/candidate1 inbox/gsi-a "$compiler" inbox/final-a
python3 -B tests/test-r9-resolve.py inbox/final-a
sha256sum inbox/final-a/SHA256SUMS
df -h .
```

Check the [inventory](android-14-inventory.md), [initial policy matrix](android-14-policy.md), [candidate](android-14-candidate.md), [GSI](android-14-gsi.md) and [resolution](android-14-resolution.md). Only the original policy matrix should return 1. Its stock profile must succeed and the regression test must recognize the expected failures. The corrected candidate must compile with neverallow checks. Confirm 76 conflicts resolved and six service restrictions addressed. The reference resolved checksum list hashes to `91e5de3b8ba4d2265aa94ca8ef2414362a73128fe80097d5ff9da7e62c15368a`.

For the original two-run reproducibility check, budget a second 5 GiB inventory temporarily. Run each comparison before proceeding. A second clean GSI export can be done separately when the free-space gate permits it. Use the same options for both exports.

```bash
python3 -B scripts/r9-inventory.py inbox inbox/run2
python3 -B tests/test-r9-inventory.py inbox/run2
for file in components.jsonl gaps.jsonl; do cmp "inbox/run1/$file" "inbox/run2/$file"; done
python3 -B scripts/r9-candidate.py inbox/run2 "$compiler" inbox/candidate2
cmp inbox/candidate1/candidate.policy inbox/candidate2/candidate.policy
python3 -B scripts/r9-gsi.py inbox inbox/gsi-b --cache inbox/run2 inbox/candidate2
make -C inbox/gsi-b verify
diff -qr inbox/gsi-a inbox/gsi-b
python3 -B scripts/r9-resolve.py inbox/run2 inbox/candidate2 inbox/gsi-b "$compiler" inbox/final-b
diff -qr inbox/final-a inbox/final-b
```

### Partition and service timing trial

Allow 4 GiB free. Read the [partition acceptance criteria](android-14-partitions.md). The service recorder receives Android Binder requests inside the guest. No real package removal or factory reset is authorized. Time the first boot and check the serial log before launching the rest. If the VM cannot finish within the stock limits, see the timing section below.

```bash
python3 -B scripts/r9-partitions.py inbox/run1 inbox/final-a "$tools" inbox/parts >inbox/parts.log 2>&1
python3 -B scripts/r9-review.py inbox/run1 inbox/final-a inbox/parts/review.json
time bash scripts/service-guest/run.sh inbox/run1 inbox/final-a inbox/parts "$tools" inbox/service-a
python3 -B tests/test-r9-partitions.py inbox/final-a inbox/parts inbox/service-a
bash scripts/service-guest/run.sh inbox/run1 inbox/final-a inbox/parts "$tools" inbox/service-b
python3 -B tests/test-r9-partitions.py inbox/final-a inbox/parts inbox/service-b
df -h .
```

Require both rebuilt partitions, a disposition for each of the 974 exclusions, 134 VNDK 31 libraries per architecture and all six service-script checks. Review the expected Binder commands, negative fixtures and read-only checks in the test. For a second independent partition build use a fresh parts directory and compare the two product and system_ext image hashes and review reports. No stock APK or service should be silently added back.

## M4 offline image and controls

Allow 5.5 GiB free before assembly. The [M4 builder](android-14-image.md) runs two passes per partition. Preserve build.json, the checksum list, AVB records and logs. The lab AVB algorithm is NONE. These four images have no trusted device boot chain.

```bash
python3 -B scripts/r9-image.py inbox/run1 inbox/final-a "$tools" inbox/avbtool.py inbox/m4 >inbox/m4.log 2>&1
python3 -B tests/test-r9-image.py inbox/run1 inbox/final-a inbox/m4 "$compiler" inbox/avbtool.py
verify_m4() (
    cd inbox/m4
    echo '672f068399f94a3b0d34eddd2098656259908d56416d5da007c545368ecbd836  SHA256SUMS' | sha256sum -c -
    sha256sum -c SHA256SUMS --strict
)
verify_m4
bash scripts/service-guest/run.sh inbox/run1 inbox/final-a inbox/m4 "$tools" inbox/m4-services image
python3 -B scripts/audio-guest/image.py inbox/run1 inbox/m4 "$tools" inbox/m4-controls
(
    run=$PWD/scripts/audio-guest/run.sh
    cd inbox/m4-controls
    export TMPDIR="$PWD"
    for profile in baseline control bindings; do
        bash "$run" "$profile" >"$profile.log" 2>&1
    done
    for profile in gsi stock mixed kernel no-ext missing-hal bad-policy bad-kernel; do
        bash "$run" vintf "$PWD/inputs" "$profile" >"$profile.log" 2>&1
    done
    grep -h 'VINTF result' *.log
)
verify_m4
```

Check all four hashes against [the M4 table](android-14-image.md#measured-result). Total size is 3,720,101,888 bytes within 5,314,772,992. Verify runtime bindings and the deliberate wrong-volume control. The generated bindings must open both devices. The first four VINTF profiles must produce `1 1 0`, no-ext and missing-hal must produce `1 0 1`, and bad-policy and bad-kernel must produce `0 1 1`. The runner checks the exact failure reasons. A mock transaction does not validate the DAC.

For M5.2, reuse these controls for the [isolated PCM playback check](android-14-audio.md#offline-replay).

## M5 integrated framework

For the targeted M5.2 run, follow the [integrated playback replay](android-14-audio.md#integrated-playback-replay) after preparing M4 controls. The earlier framework profiles can be reused from existing logs.

For a repeat run with already authorized inputs, restore inbox/m4, inbox/m4-controls and the extracted tools in the same layout. Regenerate m4-controls if its absolute tools symlink is stale. Restore run1 and final-a for source and policy checks. Verify the tools and M4 hashes again. Never copy a running VM or reuse its mutable state.

Use fresh output directories and keep each log beside its lab.img, persistent.raw when present, and report.json. The runner checks image hashes before and after QEMU. It uses no network, monitor, display or device passthrough. The virtual profile uses a disposable snapshot over a zero-filled 1 MiB file. A timeout merely ends observation.

```bash
mkdir inbox/m5
runner=scripts/framework-guest/run.sh
libc=inbox/m4-controls/android/apex/com.android.runtime/lib64/bionic/libc.so
test -s "$libc"
python3 -B tests/test-r9-audio-policy.py inbox/final-a "$compiler" inbox/m5
for p in ab single headless memfd netfilter audio virt; do
    time bash "$runner" inbox/m4 "$tools" "inbox/m5/$p" "$p"
done
python3 -B tests/test-r9-framework.py inbox/m5/{ab,single,headless,memfd,netfilter,audio,virt}/log
for p in framework nodisplay composition; do
    time bash "$runner" inbox/m4 "$tools" "inbox/m5/$p" "$p"
done
python3 -B tests/test-r9-startup.py inbox/m5/{framework,nodisplay,composition}/log
time bash "$runner" inbox/m4 "$tools" inbox/m5/virtual virtual "$libc"
for probe in permission keymint canvas; do
    time bash "$runner" inbox/m4 "$tools" "inbox/m5/$probe" virtual "$libc" "--${probe}-probe"
done
verify_m4
for p in virtual permission keymint canvas; do
    cmp -n 1048576 "inbox/m5/$p/persistent.raw" /dev/zero
    python3 -B scripts/framework-guest/report.py "inbox/m5/$p/log" >"inbox/m5/$p/review.json"
done
python3 -B tests/test-r9-startup.py inbox/m5/{virtual,permission,keymint,canvas}/log
```

For M5.1, reuse the virt and canvas logs with the [FiiO service checks](android-14-fiio-services.md#replay). The combined policy test above already covers all 299 service and probe decisions. Repeat it only when the policy or inputs change.

For the opt-in service candidate and private Music handoff, use the [short optical event replay](android-14-fiio-candidate.md#replay). It requires the M4 inputs and controls. It can run without a full M5 boot.

### What to validate

Use the [framework controls](android-14-framework.md), [startup traces](android-14-startup.md), [virtual display](android-14-display.md) and [permission evidence](android-14-permissions.md). Older experiments intentionally fail at different steps. The current scripts reproduce the supported profiles. Historical intermediate edits and private serial logs are not in Git. For an exact historical replay use a separate checkout of the corresponding commit and its tests.

| Profile or check | Required evidence |
| --- | --- |
| ab, single, headless | Boot HAL wait, dual Zygote startup and headless audio failure respectively. Check the seven-profile test against matched log and disk pairs. |
| memfd, netfilter, audio, virt | Track FMQ failures, netd exits, policy changes and virtual network support. Networking stays disconnected. |
| framework, nodisplay, composition | Compare audio adapter loading and primary output. Verify metadata requests and the phase 100 display-event failure. The optional direct profile uses the same command as composition with direct substituted. |
| virtual | Require enforcing SELinux, mounted VNDK 31, both Zygote listeners, same-server phase progression, libgui hotplug and vsync, tunnel callback, window creation, virtual lights and disposable block. Expect the default permission wait. |
| permission | Verify controller binding, callback delivery, permission synchronization and phase 600. The original LockSettings failure belongs to this control. |
| keymint | Verify software provider registration, Keystore2 consumption, user 0 initialization and System UI launch. The earlier EGL aborts are the comparison baseline. |
| canvas | Verify boot phase 1000 and the boot property independently, track server death and watchdog events, inspect app posts, wait for user 0 unlock, then verify the real launcher. |

Inspect the graphics capture even if an earlier regression failed. Do not mark the suite passed if any required evidence is missing.

```bash
d=inbox/m5/canvas
grep -aE 'Starting phase |BOOT TIMEOUT|bootFinished|sys.boot_completed=1|R9-SCREEN|mStayOn=|mWakefulness=|User #0:|mCurrentFocus=|wm_on_resume_called|R9Canvas|EGL_NOT_INITIALIZED|RenderThread|WATCHDOG' "$d/log" | cut -c1-200
python3 -B scripts/framework-guest/canvas-frame.py "$d/log" "$d/previews"
```

In review.json require observed.boot_completed, phase_1000_pids matching the original server, no server termination or watchdog kill, no egl_failure or RenderThread aborts, and sampled Settings and System UI posts. For home, require a bound and resumed Launcher3 process posting nonuniform pixels, launcher_draw_pids, a focused QuickstepLauncher window and a complete recognizable PNG. Open the private preview locally in an approved offline viewer. Reject a blank, splash-only or incomplete image. FallbackHome, a selected ActivityRecord, or connection to TouchInteractionService alone cannot pass. The preview shows one app layer. Full composition, input, audio output, FiiO hardware, credential storage and repeatable device boot remain separate acceptance checks.

### Timing, recovery and handoff

- The service guest has 100 seconds and audio controls have 90 seconds. The framework windows are 100 seconds for ab, 240 for the other six controls, 390 for startup, 2,400 for virtual, 3,200 each for permission and keymint, and 5,400 for canvas. Budget about five hours for the full M5 windows alone. A slower host may time out earlier in Android startup.
- If the short service guest times out, record the last kernel timestamp, elapsed wall time, VM load, disk space and swap. Compare with the reference before running longer profiles. Stop on a hash mismatch, missing ABI, unexpected writable partition, kernel panic, policy regression or disk pressure. Never turn off SELinux, reduce the ABI set or treat expiry as a pass. If an approved diagnostic needs longer, change only the outer observation limit in a separate worktree, record the diff and label the run non-reference. Preserve the Android watchdog.
- If QEMU hangs in s2idle, inspect the screen and power logs. If serial lines interleave, report incomplete evidence and rerun in a fresh directory. Never stitch together a pass from different PIDs or boots. Recheck M4 hashes and the zero disk after any interrupted run. Stop after two failed fixes per repository instructions.
- Record the Git commit, machine and tool versions, checksums, free space, profile, wall time, server and app PIDs, phase timeline, failures, missing checks and next action. Keep images, tools, logs, previews and APKs under inbox. Report only sanitized findings. Run `git status --short --branch` and `git diff --check`. Leave the VM disconnected and shut it down after saving results. No hardware test follows automatically.

## Local build environment

On 2026-12-27 the owner approved a local build environment on the Mac. QEMU 11.2.0 runs Debian 13.8 amd64 under TCG with 4 CPUs, 8 GiB RAM and a 32 GiB private qcow2 overlay. This is a Linux build VM, not an Android framework emulator. M5 stays paused. It has no USB passthrough, no physical block device and no R9 connection. SSH is forwarded only on localhost port 22222 with a private task key. The stock cloud kernel lacks 9p, so inputs are copied through SSH or a temporary localhost-only HTTP server; no shared-folder driver or host privacy permission was installed.

The Debian genericcloud amd64 base was downloaded from the official trixie cloud directory and matched SHA-512 `95353a3ba8480eb3560ccbb6cff82738d9d0fb066cc30fff9ce8d6978468f8cb82d5b935b8f150d3f481f33dba62be6b2236e7a79111e33569762269867a2e42`. Preserve the checked base image, cloud-init seed, private SSH key, host-key file, package-version lock and writable overlay privately if reusing this VM. Do not put these artifacts or credentials in Git. The Mac has 32 GiB physical RAM; the VM does not consume the older cloud lab's remaining disk space.

Debian packages include gcc `4:14.2.0-1`, binutils `2.44-3`, Make `4.4.1-2`, secilc/libsepol2/libsepol-dev `3.8.1-1` and LLVM runtime `1:19.1.7-3+b1`. The secilc and libsepol2 bytes match the original project pins. Filesystem tools and Clang/LLD are extracted separately from the checked-in Debian package manifests; their binary/configuration hashes remain enforced by the existing builders. The small `scripts/r9-genfs.c` verifier links libsepol.a because the genfs lookup API is absent from the shared library. It reads policy in userspace and never loads policy into a kernel. No ARM64 Android executable runs on the host or Linux build VM during assembly.

The Mac uses Temurin `17.0.21.1+2` (archive SHA-256 `2a88ccb044a8fb00957be93245da6357c11b55717511509d147cbcc5d93b2109`), Android SDK Platform 35 revision 2 (`0988cacad01b38a18a47bac14a0695f246bc76c1b06c0eeb8eb0dc825ab0c8e0`) and Build Tools 35.0.0 for macOS (`530cdbd1ec315e1477624d7ed2f0f2962108d69f36eddba5894cef9ea2cedb48`). They are private workspace extracts, not a system-wide SDK/JDK installation. Google's repository checksums and the Adoptium archive checksum were checked before use.

Native Mac GNU binutils 2.47 accelerates input inventory. Put its bin directory on the invocation's PATH; do not modify shell profiles. The inventory and candidate readers now preserve that PATH when launching readelf while forcing LC_ALL=C. The native inventory reproduced all 15,381 components and exact components.jsonl hash `9d3900b4c26dbcce03d3147b8a557b9094fb846d5870d8662b81bed547837436`; the unchanged Linux M2 report and M3 resolution reproduced their original pins. A slower unpublished inventory job in the VM was stopped and its already verified extracted input files reused with the matching native JSON. Original archives and prior cloud artifacts were preserved.

Use the original extraction/staging recipes above and the [candidate replay](android-14-fiio-candidate.md#replay-1). The native command is an optimization, not permission to weaken hash checks or substitute different binaries. Keep the private VM and host paths explicit, shut down the VM when finished and stop temporary input servers. Never attach the R9 to this VM.
