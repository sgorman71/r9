"""Summarize bounded serial observations without inferring service health from PIDs."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys


def canvas_observations(text, servers):
    """Separate a resumed launcher drawing pixels from display focus or presentation."""
    posts = Counter()
    bound, resumed, drawn = set(), set(), set()
    for line in text.splitlines():
        if "R9Canvas" in line:
            post = re.search(r"I/R9Canvas\s*\(\s*(\d+)\): post app=(\S+) frame=\d+ "
                             r"size=(\d+x\d+) varied=(\d+)\b", line)
            if post:
                pid, app, size, varied = post.groups()
                posts[app] += 1
                if (pid in resumed and app == "com.android.launcher3" and
                        size == "1280x720" and int(varied) > 100):
                    drawn.add(pid)
        elif "am_proc_" in line:
            event = re.search(r"I/am_proc_(bound|died)\(\s*(\d+)\): \[0,(\d+),com\.android\.launcher3[,\]]", line)
            if event and event[2] in servers:
                resumed.discard(event[3])
                if event[1] == "bound":
                    bound.add(event[3])
                else:
                    bound.discard(event[3])
        elif "wm_on_resume_called" in line:
            resume = re.search(r"I/wm_on_resume_called\(\s*(\d+)\): \[\d+,"
                               r"com\.android\.launcher3\.uioverrides\.QuickstepLauncher,", line)
            if resume and resume[1] in bound:
                resumed.add(resume[1])
    return dict(canvas_post_samples=posts, launcher_draw_pids=sorted(drawn),
                launcher_focus_seen=bool(re.search(
                    r"mCurrentFocus=Window\{\w+ u0 com\.android\.launcher3/"
                    r"(?:com\.android\.launcher3)?\.uioverrides\.QuickstepLauncher\}", text)),
                render_thread_aborts=len(re.findall(r"Fatal signal .*?\(RenderThread\)", text)),
                display_boot_finished=bool(re.search(r"I/R9Display\s*\(\s*\d+\): bootFinished\b", text)))


def match_pcm(message, *, music=False):
    """Decode a complete 32-frame tap excerpt, including packed signed PCM24."""
    # Kernel console lines can follow a complete logcat record without a newline.
    message = re.split(r"\[\s*\d+\.\d+\] ", message, maxsplit=1)[0]
    sample = re.fullmatch(r"accepted=(\d+) bits=(16|24) pcm=([0-9a-f]{256,384})", message)
    if not sample:
        return None
    width = int(sample[2]) // 8
    if (int(sample[1]) < 64*width or int(sample[1]) % (2*width)
            or len(sample[3]) != 128*width):
        return None
    raw = bytes.fromhex(sample[3])
    values = [int.from_bytes(raw[i:i+width], "big", signed=True) for i in range(0, len(raw), width)]
    # One positive gain and phase for both channels. The reference client and
    # the WAV have different sequences, even after arbitrary frame rotation.
    left, right, offset = (9, 5, 3) if music else (13, 7, 5)
    for phase in range(32):
        pattern = [v * (1024 if width == 2 else 262144) for i in range(phase, phase + 32)
                   for v in ((left*i) % 32 - 16, (right*i + offset) % 32 - 16)]
        gain = sum(a*b for a, b in zip(values, pattern)) / sum(b*b for b in pattern)
        if gain >= 0.001 and all(abs(a - b*gain) <= 2 for a, b in zip(values, pattern)):
            return dict(phase=phase, gain=round(gain, 6), bits=8*width,
                        exact=values == pattern, accepted_bytes=int(sample[1]))
    return None


def music_evidence(text):
    """Keep WAV, volume and control observations separate from package launch."""
    excerpts = []
    tap = source = requested = level = readback = None
    for tag, pid, message in re.findall(r"[IDWE]/(R9Music|R9Tap)\s*\(\s*(\d+)\): ([^\n]+)", text):
        if tag == "R9Music":
            if message.startswith("volume-request="):
                requested = re.match(r"volume-request=(5|10)\b", message)
                level = readback = None
            elif message.startswith("volume-key-"):
                level = readback = None
            elif message.startswith("readback="):
                value = re.match(r"readback=(\d+)\b", message)
                readback = int(value[1]) if value else None
            elif message.startswith("volume-rc="):
                if requested and re.match(r"volume-rc=0\b", message):
                    level = int(requested[1])
                requested = None
            elif message.startswith("view="):
                source = "wav"
            elif message.startswith("reference"):
                source = "reference"
            elif message.startswith(("launch", "done=stop")):
                source = None
            continue
        if message.startswith("software primary opened"):
            tap = pid
        if pid != tap or source is None:
            continue
        match = match_pcm(message, music=source == "wav")
        if match:
            excerpts.append(dict(source=source, tap_pid=tap, volume_request=level, readback=readback, **match))
    # Compare amplitudes only within one format and one HAL lifetime.
    def gain_step(source):
        low = {}
        for sample in excerpts:
            if sample["source"] != source or sample["volume_request"] != sample["readback"]:
                continue
            key = sample["tap_pid"], sample["bits"]
            if sample["readback"] == 5:
                low[key] = sample["gain"]
            if sample["readback"] == 10 and key in low and sample["gain"] > low[key] * 1.01:
                return True
        return False

    # Other vendor processes also abort in minijail. Require the same tombstone PID.
    def debug_pids(fragment):
        return set(re.findall(r"F/DEBUG\s*\(\s*(\d+)\): [^\n]*" + re.escape(fragment), text))

    extractor = (debug_pids(">>> media.extractor <<<") & debug_pids("log_sigsys_handler")
                 & debug_pids("__has_memfd_support"))
    return dict(samples=excerpts,
                extractor_memfd_sigsys_pids=sorted(extractor, key=int),
                splash_displayed=bool(re.search(r"Displayed com\.fiio\.music/\.activity\.SplashActivity\b", text)),
                media_audio_modes=re.findall(r"Uid mode: READ_MEDIA_AUDIO: (\w+)", text),
                reference_gain_step=gain_step("reference"),
                wav_gain_step=gain_step("wav"),
                gate_registered=bool(re.search(r"I/R9Gate\s*\(\s*\d+\): registration=0\b", text)),
                gate_visible_to_shell="Service android.service.gatekeeper.IGateKeeperService: found" in text,
                setup_reported="Reporting device setup complete to IGateKeeperService" in text,
                package_ready=text.count("R9MUSIC package-ready"),
                install_results=re.findall(r"R9MUSIC install-rc=(\d+)", text),
                install_failures=re.findall(r"Failure \[(INSTALL_[A-Z_]+):", text),
                missing_v2="signed using APK Signature Scheme v2, but no such signature was found" in text,
                gatekeeper_setup_crash=bool(re.search(
                    r"NullPointerException:.*IGateKeeperService.reportDeviceSetupComplete.*null object", text)),
                create_track_timeout="TimeCheck timeout for IAudioFlinger::createTrack" in text,
                readbacks=[int(i) for i in re.findall(r"R9MUSIC readback=(\d+)", text)],
                app_domains=sorted(set(re.findall(
                    r"(u:r:\w+:s0(?::[c\d,]+)?)\s+u0_a\d+\s+\d+[^\n]*\scom\.fiio\.music\b", text))),
                process_starts=re.findall(r"Start proc (\d+):com\.fiio\.music/", text),
                crashes=re.findall(r"Process: com\.fiio\.music, PID: (\d+)", text))


def pcm_evidence(text):
    """Compare one complete period in both channels. Never infer PCM from open/write alone."""
    # The console and logcat are buffered independently. Bracket HAL records
    # with AAudio messages from logcat, never with console timestamps.
    evidence = []
    tap = client = None
    pending = []
    if not re.search(r"R9PCM stream rate=48000 channels=2 format=1 mmap=0 device=\d+", text):
        return []
    for tag, pid, message in re.findall(
            r"[ID]/(R9Tap|AAudio|AudioTrack)\s*\(\s*(\d+)\): ([^\n]+)", text):
        if tag == "AAudio" and re.match(r"AAudioStream_requestStart\(s#\d+\) called", message):
            client = pid
            pending = []
        if pid == client and tag == "AudioTrack" and re.match(
                r"stop\(\d+\): called with 48000 frames delivered\b", message):
            evidence.extend(pending)
            client = None
        if pid == client and tag == "AAudio" and "AAudioStream_close(" in message:
            client = None
        if tag != "R9Tap":
            continue
        if message == "software primary opened":
            tap = pid
        if tap != pid or client is None:
            continue
        match = match_pcm(message)
        if match:
            pending.append(dict(pid=pid, client=client, **match))
    return evidence


def primary_open(text):
    """Require the same process, primary handle and stream interval for every event."""
    handles = {}
    active = {}
    for pid, message in re.findall(r"(?:I/AudioFlinger|V/APM_AudioPolicyManager)\s*\(\s*(\d+)\): ([^\n]+)", text):
        loaded = re.search(r"Loaded primary audio interface, handle (\d+)", message)
        if loaded:
            handles[pid] = loaded[1]
            active.pop(pid, None)
        if message.startswith("openOutput()"):
            active.pop(pid, None)
            request = re.search(r"module (\d+) Device AUDIO_DEVICE_OUT_SPEAKER, .*SamplingRate 48000, "
                                r"Format 0x000001, Channels 0x3, flags 0x6\b", message)
            if request and handles.get(pid) == request[1]:
                active[pid] = 1
        elif active.get(pid) == 1 and "HAL output buffer size 480 frames" in message:
            active[pid] = 2
        elif active.get(pid) == 2 and "AudioFlinger's thread" in message and "ready to run" in message:
            active[pid] = 3
        elif active.get(pid) == 3 and re.search(r"AF::createAudioPatch returned 0 patchHandle [1-9]\d*", message):
            return True
    return False


def permission_bindings(text, attached):
    """Keep complete user-0 service records with a matching system client."""
    samples = []
    component = r"com\.android\.permissioncontroller/\.permission\.service\.PermissionControllerServiceImpl"
    for frame in text.split("R9-BIND begin=")[1:]:
        start = re.match(r"(\d+)\b", frame)
        body, end, pid = frame.partition("R9-BIND end=")
        if not start or not end or not re.match(start[1] + r"\b", pid):
            continue
        child = start[1]
        for record in re.split(r"(?m)^\s*\* (?=(?:Pending )?ServiceRecord\{)", body):
            if not re.match(r"ServiceRecord\{\w+ u0 " + component + r"\}", record):
                continue
            if not re.search(r"app=ProcessRecord\{\w+ " + child + r":com\.android\.permissioncontroller/u0a\d+\}", record):
                continue
            for binding in re.split(r"(?m)^\s*\* IntentBindRecord\{", record)[1:]:
                flags = re.search(r"requested=(true|false) received=(true|false) hasBound=(true|false)", binding)
                if not flags:
                    continue
                # A serial log can interrupt an otherwise valid Binder line.
                binder = re.search(r"(?m)^ +binder=(null|android\.os\.BinderProxy@[0-9a-f]+) *$", binding)
                proxy = binder[1] != "null" if binder else None
                clients = re.findall(r"Client AppBindRecord\{\w+ ProcessRecord\{\w+ (\d+):system/1000\}", binding)
                for server in clients:
                    if (server, child) in attached:
                        samples.append(dict(server=server, controller=child, requested=flags[1] == "true",
                                            received=flags[2] == "true", has_bound=flags[3] == "true",
                                            binder_proxy=proxy))
    return samples


def permission_workers(text, attached):
    """Match app progress to user-0 process events and cumulative UID statistics."""
    workers = []
    for start in re.finditer(
            r"I/am_proc_start\s*\(\s*(\d+)\): \[0,(\d+),(1\d{4}),com\.android\.permissioncontroller,", text):
        server, child, uid = start.groups()
        if (server, child) not in attached:
            continue
        # Stop attribution if the PID dies or a new controller starts.
        trace = re.split(rf"I/am_proc_died\s*\(\s*\d+\): \[0,{child},|"
                         r"I/am_proc_start\s*\(\s*\d+\): \[0,\d+,\d+,com\.android\.permissioncontroller,",
                         text[start.end():], maxsplit=1)[0]
        sources = re.findall(
            rf"I/RuntimePermissions\s*\(\s*{child}\): observing (\w+) for 0 in RuntimePermissionsUpgradeController\b",
            trace)
        account = rf"com\.android\.permissioncontroller/u0a{int(uid) - 10000}"
        calls = {}
        samples = 0
        for frame in trace.split("R9-CALLS begin=")[1:]:
            body, end, pid = frame.partition("R9-CALLS end=")
            if not re.match(rf"{child} uid={uid}\b", body) or not end or not re.match(rf"{child}\b", pid):
                continue
            # Both direct caller and work source must identify this app.
            rows = re.findall(rf"(?m)^ +{account},{account},([\w.$]+#[\w$]+),(?:true|false),"
                              r"(?:\d+,){8}(\d+) *$", body)
            if rows:
                samples += 1
                # Repeated dumps are cumulative. Never add them together.
                for method, count in rows:
                    calls[method] = max(calls.get(method, 0), int(count))
        if samples or sources:
            workers.append(dict(server=server, controller=child, uid=uid, observed_sources=sources,
                                binder_samples=samples, max_call_counts=calls))
    return workers


def summarize(raw):
    text = raw.decode(errors="replace")
    profile = re.findall(r"^R9LAB profile=(ab|single|headless|memfd|netfilter|audio|virt|framework|direct|nodisplay|composition|music|pcm|virtual)$", text, re.M)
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
    properties = re.findall(r"\[\s*\d+\.\d+\] R9LAB ([\w.-]+)=([\w./-]+)$", text, re.M)
    forked = re.findall(r"I/Zygote\s*\(\s*\d+\): System server process (\d+) has been created", text)
    entered = re.findall(r"I/SystemServer\s*\(\s*(\d+)\): Entered the Android system server!", text)
    terminated = re.findall(r"Exit zygote because system server \(pid (\d+)\) has terminated", text)
    # Require client-side delivery and init success. A send or registration
    # alone cannot establish that Android consumed any events.
    receivers = set(re.findall(r"I/R9Display\s*\(\s*(\d+)\): libgui receiver check status=0\b", text))
    passed = set(re.findall(r"Service 'r9eventcheck' \(pid (\d+)\) exited with status 0\b", text))
    tunnel_checks = set(re.findall(
        r"I/R9Display\s*\(\s*(\d+)\): tunnel callback check status=0\b", text))
    # Serial output can interrupt a timing line. Android also records the
    # phase in SystemServiceManager before dispatching per-service callbacks.
    phases = [(pid, int(number)) for pid, number in re.findall(
        r"(?:D/SystemServerTiming|I/SystemServiceManager)\s*\(\s*(\d+)\): "
        r"(?:OnBootPhase_|Starting phase )(\d+)\b", text)]
    servers = set(forked) & set(entered)

    def later_phase(base):
        return {pid for i, (pid, phase) in enumerate(phases)
                if phase > base and (pid, base) in phases[:i] and pid in servers}

    beyond, beyond_200, beyond_500 = (later_phase(n) for n in (100, 200, 500))
    permission_waits = servers & set(re.findall(
        r"D/SystemServerTiming\s*\(\s*(\d+)\): Permission_callback_waiting-0\b", text))
    permission_stalls = permission_waits & set(re.findall(
        r"W/Watchdog\s*\(\s*(\d+)\):\s+at com\.android\.server\.policy\.PermissionPolicyService"
        r"\.grantOrUpgradeDefaultRuntimePermissionsIfNeeded\(", text))
    controller_starts = re.findall(
        r"I/ActivityManager\s*\(\s*(\d+)\): Start proc (\d+):com\.android\.permissioncontroller/", text)
    bound_events = set(re.findall(
        r"I/am_proc_bound\s*\(\s*(\d+)\): \[0,(\d+),com\.android\.permissioncontroller\]", text))
    attached = {(pid, child) for pid, child in controller_starts if pid in servers and (pid, child) in bound_events}
    controller_bound = {pid for pid, _ in attached}
    # In this GSI onStartUser starts synchronization after the grant future returns.
    synchronized = {pid for pid in permission_waits if re.search(
        rf"D/SystemServerTiming\s*\(\s*{pid}\): Permission_callback_waiting-0\b.*?"
        rf"D/SystemServerTiming\s*\(\s*{pid}\): Permission_synchronize_permissions-0\b", text, re.S)}
    # A listed HAL can have an empty descriptor from shell. Check registration
    # and the consumer's selected security level independently.
    def started_with_log(service, tag, message):
        launched = set(re.findall(rf"init: \.\.\. started service '{service}' has pid (\d+)\b", text))
        return launched & set(re.findall(rf"I/{tag}\s*\(\s*(\d+)\): [^\n]*{message}", text))

    keymint = started_with_log("r9keymint", "R9KeyMint", r"software registration status=0\b")
    registered = started_with_log("keystore2", "keystore2", r"Successfully registered Keystore 2\.0 service\.")
    software = registered & started_with_log("keystore2", "keystore2", r"security_level=r#SOFTWARE\b")
    # Require ordered observations in a single system_server, not just a
    # service startup log or a different process after a Zygote restart.
    initialized = set()
    phase600 = set()
    ui_after_locksettings = set()
    for pid, step in re.findall(
            r"(?:I/SystemServiceManager|D/SystemServerTiming|I/LockSettingsService)\s*\(\s*(\d+)\): "
            r"(Starting phase 600|OnBootPhase_600|Successfully initialized synthetic password for user 0|StartSystemUI)\b",
            text):
        if pid not in servers:
            continue
        if step in ("Starting phase 600", "OnBootPhase_600"):
            phase600.add(pid)
        elif step.startswith("Successfully") and pid in phase600:
            initialized.add(pid)
        elif step == "StartSystemUI" and pid in initialized:
            ui_after_locksettings.add(pid)
    # A Keystore daemon PID alone does not establish Binder availability.
    keystore_failures = {pid for pid in servers if re.search(
        rf"E/AndroidRuntime\s*\(\s*{pid}\): java\.lang\.NullPointerException:[^\n]*"
        r"android\.system\.keystore2\.IKeystoreService\.asBinder\(\)' on a null object", text)
        and re.search(rf"E/AndroidRuntime\s*\(\s*{pid}\):\s+at com\.android\.server\.locksettings\."
                      r"LockSettingsService\.initializeSyntheticPassword\(", text)}
    past_550 = later_phase(550)
    support = set(re.findall(r"I/R9Display\s*\(\s*\d+\): backlight support pid=(\d+)\b", text))
    panel = re.findall(
        r"I/R9Display\s*\(\s*\d+\): backlight (power|brightness) pid=(\d+) mode=([0-4]) "
        r"requested=(-?\d+\.\d+) effective=(\d+\.\d+)", text)
    panel_pids = servers & support
    for action in ("power", "brightness"):
        panel_pids &= {pid for op, pid, *_ in panel if op == action}
    # These calls follow the phase 500 dispatch but precede the next phase.
    ready_steps = re.findall(
        r"D/SystemServerTiming\s*\(\s*(\d+)\): "
        r"(OnBootPhase_500_com.android.server.testharness.TestHarnessModeService|"
        r"MakeWindowManagerServiceReady|MakePackageManagerServiceReady)\b", text)
    after_callbacks = {pid for pid in panel_pids if (pid, 500) in phases and
                       [step for process, step in ready_steps if process == pid] ==
                       ["OnBootPhase_500_com.android.server.testharness.TestHarnessModeService",
                        "MakeWindowManagerServiceReady", "MakePackageManagerServiceReady"]}
    light_errors = re.findall(
        r"E/AndroidRuntime\s*\(\s*(\d+)\):\s+at android\.hardware\.light\.ILights\$Stub\$Proxy\.setLightState\(", text)
    window_steps = re.findall(
        r"D/SystemServerTiming\s*\(\s*(\d+)\): "
        r"(OnBootPhase_200|SetWindowManagerService|WindowManagerServiceOnInitReady|MakeDisplayReady)\b", text)
    window_ready = {pid for pid in set(forked) & set(entered)
                    if [step for process, step in window_steps if process == pid] ==
                    ["OnBootPhase_200", "SetWindowManagerService",
                     "WindowManagerServiceOnInitReady", "MakeDisplayReady"]}
    startup = re.findall(r"D/SystemServerTiming\s*\(\s*(\d+)\): "
                         r"(WaitForDisplay|OnBootPhase_100|StartPackageManagerService)\b", text)
    continued = {pid for pid in set(forked) & set(entered)
                 if [name for process, name in startup if process == pid] ==
                 ["WaitForDisplay", "OnBootPhase_100", "StartPackageManagerService"]}
    # Tombstones interleave with other crashes on the serial console.
    commands = {}
    egl_crashes = Counter()
    for dump, message in re.findall(r"F/DEBUG\s*\(\s*(\d+)\): (Cmdline: [^\s\[]+|Abort message: [^\n]+)", text):
        if message.startswith("Cmdline: "):
            commands[dump] = message.split()[1]
        elif dump in commands and "Failed to create context, error = EGL_NOT_INITIALIZED" in message:
            egl_crashes[commands.pop(dump)] += 1
    checks = {
        "package_scan_after_display_wait": any(
            re.search(r"I/PackageManager\s*\(\s*" + pid + r"\): /system/.*collecting certs", text)
            for pid in continued),
        "display_service": bool(re.search(r"\bdisplay:\s*\[android.hardware.display.IDisplayManager\]", text)),
        "libgui_receiver": bool(receivers & passed),
        "tunnel_callback": bool(tunnel_checks & receivers & passed),
        "window_service": bool(re.search(r"^\s*\d+\s+window:\s*\[android.view.IWindowManager\]", text, re.M)),
        "disposable_block": ("R9LAB disposable persistent block ready" in text and
                             ("ro.frp.pst", "/dev/block/vda") in properties),
        "virtual_backlight": bool(panel_pids),
        "after_phase_500_callbacks": bool(after_callbacks),
        "software_keymint": bool(keymint and software),
        "keystore_service": bool(re.search(
            r"^\d+\s+android\.system\.keystore2\.IKeystoreService/default: "
            r"\[android\.system\.keystore2\.IKeystoreService\]", text, re.M)),
        "past_phase_550": bool(past_550),
        "past_phase_500": bool(beyond_500),
        "past_phase_200": bool(beyond_200),
        "past_phase_100": bool(beyond),
        "software_primary_open": ("ro.hardware.audio.primary", "default") in properties and primary_open(text),
        "matched_system_server_entry": bool(set(forked) & set(entered)),
        "fiio_stop_dispatched": bool(re.search(
            r"processing action \(fiio.output.logs=0\) from \(/vendor/etc/init/hw/init.fiio.common.rc:\d+\)", text)),
        "numservice": bool(re.search(r"Service 'numservice' \(pid \d+\) exited with status 0\b", text)),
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
    samples = []
    if profile[0] in ("pcm", "music"):
        samples = pcm_evidence(text)
        checks["software_primary_open"] = (
            ("ro.hardware.audio.primary", "sdm660") in properties and primary_open(text)
            and bool(re.search(r"I/R9Tap\s*\(\s*\d+\): software primary opened", text)))
        checks["pcm_delivery"] = checks["software_primary_open"] and bool(samples)  # Reference client only
        checks["pcm_queue_error"] = ("call prepareForWriting twice" in text or
                                     "prepareForWriting: Status(EX_TRANSACTION_FAILED)" in text or
                                     bool(re.search(r"avc:.*denied.*audioserver:s0.*r9_lab_audio_tmpfs", text)))
        checks["pcm_client_closed"] = bool(re.search(r"R9PCM closed written=48000 read=[1-9]\d*", text))
    return dict(profile=profile[0], pcm_samples=samples, log_sha256=hashlib.sha256(raw).hexdigest(),
                music=music_evidence(text) if profile[0] == "music" else None,
                observed=checks, last_properties=dict(properties), starts=starts, failures=failures,
                system_server_forks=forked, system_server_entries=entered,
                system_server_terminations=terminated,
                display_control=profile[0] in ("nodisplay", "composition"),
                package_manager_start_pids=sorted(continued),
                window_ready_pids=sorted(window_ready),
                watchdog_kill_pids=re.findall(
                    r"W/Watchdog\s*\(\s*(\d+)\): \*\*\* WATCHDOG KILLING SYSTEM PROCESS", text),
                after_phase_500_callback_pids=sorted(after_callbacks),
                backlight_pids=sorted(panel_pids),
                backlight_requests=Counter(op for op, *_ in panel),
                backlight_modes=sorted({int(mode) for op, _, mode, *_ in panel if op == "power"}),
                backlight_levels=sorted({float(level) for op, _, _, level, _ in panel if op == "brightness"}),
                block_checksum_failure_pids=re.findall(
                    r"E/AndroidRuntime\s*\(\s*(\d+)\): Caused by: java.lang.IllegalStateException: invalid checksum", text),
                lights_failure_pids=sorted(set(light_errors)),
                software_keymint_pids=sorted(keymint),
                keystore_registered_pids=sorted(registered),
                keystore_software_pids=sorted(software),
                strongbox_early_boot_failure="Call to earlyBootEnded failed for security level STRONGBOX" in text,
                locksettings_initialized_pids=sorted(initialized),
                system_ui_after_locksettings_pids=sorted(ui_after_locksettings),
                gatekeeper_unavailable_pids=sorted(servers & set(re.findall(
                    r"E/LockSettingsService\s*\(\s*(\d+)\): Unable to acquire GateKeeperService", text))),
                gatekeeper_misses=text.count("Could not find 'android.hardware.gatekeeper@"),
                rollback_resistance_unavailable="Error::Km(r#ROLLBACK_RESISTANCE_UNAVAILABLE)" in text,
                locksettings_keystore_failure_pids=sorted(keystore_failures),
                permission_hold_observed="R9-PERMISSION held-ready" in text,
                permission_start_statuses=re.findall(r"R9-PERMISSION start-status=(\d+)\b", text),
                controller_bound_server_pids=sorted(controller_bound),
                permission_service_samples=permission_bindings(text, attached),
                permission_workers=permission_workers(text, attached),
                permission_sync_after_wait_pids=sorted(synchronized),
                permission_wait_pids=sorted(permission_waits),
                permission_watchdog_pids=sorted(permission_stalls),
                permission_controller_pids=[child for pid, child in controller_starts if pid in servers],
                past_phase_550_pids=sorted(past_550),
                past_phase_500_pids=sorted(beyond_500),
                past_phase_200_pids=sorted(beyond_200),
                headless_layers=len(re.findall(r"I/R9Display.*created headless layer id=\d+", text)),
                surface_init_failure_pids=re.findall(
                    r"E/Zygote\s*\(\s*(\d+)\): android.view.Surface\$OutOfResourcesException: NO_INIT", text),
                tunnel_adds=len(re.findall(r"I/R9Display.*tunnel listener added enabled=0", text)),
                tunnel_removes=len(re.findall(r"I/R9Display.*tunnel listener removed", text)),
                past_phase_100_pids=sorted(beyond),
                display_requests=Counter(re.findall(r"I/R9Display.*virtual request (\d+)", text)),
                received_events=Counter(re.findall(r"I/R9Display.*client received (hotplug|vsync) sequence=", text)),
                display_metadata=Counter(re.findall(r"I/R9Display.*headless metadata (\d+)", text)),
                unsupported_display_calls=Counter(re.findall(r"I/R9Display.*unsupported transaction (\d+)", text)),
                secondary_socket_failure="Failed to connect to Zygote through socket zygote_secondary" in text,
                socket_listeners=sorted(set(re.findall(
                    r"I/Zygote\s*\(\s*(\d+)\): Accepting command socket connections", text))),
                boot_phases=sorted({phase for _, phase in phases}),
                tunnel_listener_failure_pids=re.findall(
                    r"E/AndroidRuntime\s*\(\s*(\d+)\): java.lang.RuntimeException: Couldn't addTunnelModeEnabledListener", text),
                display_event_errors=Counter(re.findall(
                    r"Failed to initialize display event receiver\.\s+status=(-?\d+)", text)),
                display_constructor_failure="Failed to create service com.android.server.display.DisplayManagerService" in text,
                surfaceflinger_waits=text.count("Since 'SurfaceFlingerAIDL' could not be found"),
                audio_adapter_errors=text.count("Failed to dlopen libaudiohal@6.0.so"),
                audio_rpc_errors=len(re.findall(r"E/DeviceHalHidl.*EX_TRANSACTION_FAILED", text)),
                output_statuses=Counter(re.findall(
                    r"I/AudioHwDevice.*openOutputStream\(\).*status (-?\d+)", text)),
                boot_control_waits=text.count("Waited one second for android.hardware.boot@"),
                keymaster_misses=text.count("Could not find 'android.hardware.keymaster@"),
                fmq_null_read_pointer=text.count('assertion "mReadPtr is null" failed'),
                **canvas_observations(text, servers),
                phase_1000_pids=sorted({pid for pid, phase in phases if phase == 1000 and pid in servers}),
                egl_context_crashes=egl_crashes,
                egl_failure="EGL_NOT_INITIALIZED" in text or "no suitable EGLConfig found" in text,
                rejected_fiio_triggers=Counter(triggers),
                binder_services_seen=sorted(set(re.findall(
                    r"^\s*\d+\s+([\w./]+): \[", text, re.M))),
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
