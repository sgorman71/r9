"""Summarize bounded serial observations without inferring service health from PIDs."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys


def summarize(raw):
    text = raw.decode(errors="replace")
    profile = re.findall(r"^R9LAB profile=(ab|single|headless|memfd|netfilter|audio|virt)$", text, re.M)
    if len(profile) != 1 or "R9 LAB enforcing=1" not in text:
        raise ValueError("Missing unique guest profile or SELinux enforcement marker")
    if "permissive=1" in text or "Kernel panic" in text:
        raise ValueError("Unexpected permissive denial or kernel panic")
    triggers = re.findall(r"init\.fiio\.common\.rc: \d+: ParseTriggers\(\) failed: "
                          r"unexported property trigger found: ([\w.]+)", text)
    starts = Counter(re.findall(r"init: \.\.\. started service '([\w@.-]+)' has pid \d+", text))
    failures = Counter()
    for name, kind, num in re.findall(
            r"init: Service '([\w@.-]+)' \(pid \d+\) (received signal|exited with status) (\d+)", text):
        if num != "0":
            failures[f"{name} {kind} {num}"] += 1
    properties = re.findall(r"^\[\s*\d+\.\d+\] R9LAB ([\w.]+)=([\w.-]+)$", text, re.M)
    checks = {
        "selinux_policy_loaded": "lsm=selinux res=1" in text,
        "vndk31_mounted": "onto /apex/com.android.vndk.v31\n" in text,
        "linker_config": bool(re.search(r"Command 'update_linker_config'.*and succeeded", text)),
        "device_manifest": "getDeviceHalManifest: Successfully processed" in text,
        "framework_manifest": "getFrameworkHalManifest: Successfully processed" in text,
        "factory_probe": bool(re.search(r"Service 'r9_factory_probe'.*exited with status 0", text)),
        "art_boot": bool(re.search(r"Service 'art_boot'.*exited with status 0", text)),
        "zygote_runtime": "START com.android.internal.os.ZygoteInit" in text,
        "zygote_preload_end": "Called ZygoteHooks.endPreload()" in text,
        "system_server": bool(re.search(r"^[VDIWEF]/SystemServer\s*\(\s*\d+\)|^system\s+\d+ .* system_server$",
                                         text, re.M)),
        "boot_completed": ("sys.boot_completed", "1") in properties,
    }
    return dict(profile=profile[0], log_sha256=hashlib.sha256(raw).hexdigest(),
                observed=checks, last_properties=dict(properties), starts=starts, failures=failures,
                boot_control_waits=text.count("Waited one second for android.hardware.boot@"),
                keymaster_misses=text.count("Could not find 'android.hardware.keymaster@"),
                fmq_null_read_pointer=text.count('assertion "mReadPtr is null" failed'),
                egl_failure="no suitable EGLConfig found" in text,
                rejected_fiio_triggers=Counter(triggers),
                binder_services_seen=sorted(set(re.findall(
                    r"^\s*\d+\s+([\w.]+): \[", text, re.M))),
                binder_counts=[int(n) for n in re.findall(r"^Found (\d+) services:", text, re.M)],
                preloaded_classes=[int(n) for n in re.findall(r"I/Zygote .*preloaded (\d+) classes", text)],
                jit_suspend_timeout="Thread not suspended:" in text and "Jit thread pool" in text,
                audio_loaded=sorted(set(re.findall(
                    r"I/AudioFlinger.*loadHwModule\(\) Loaded ([\w.-]+) audio interface", text))),
                audio_errors=Counter(re.findall(
                    r"E/AudioFlinger.*loadHwModule\(\) error (-?\d+ loading module [\w.-]+)", text)),
                crash_commands=Counter(re.findall(r"^F/DEBUG .*Cmdline: (\S+)$", text, re.M)),
                aborts=Counter(re.findall(r"Abort message: '(.{1,240})'$", text, re.M)))


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1]).read_bytes()), indent=2, sort_keys=True))
