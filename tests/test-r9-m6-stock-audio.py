"""Run offline R9 source integration regressions with JDK 17 and Clang."""
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT / "scripts/r9-m6-stock-audio.py"))
P = M["PROFILE"]
STUBS = {
    "os/UEventObserver": runpy.run_path(str(ROOT / "tests/test-r9-volume-service.py"))["STUBS"]["os/UEventObserver"],
    "os/Handler": """public class Handler {
        private final java.util.Queue<Runnable> q = new java.util.ArrayDeque<>();
        public boolean post(Runnable r){return q.add(r);}
        public void drain(){while(!q.isEmpty()) q.remove().run();}
    }""",
    "os/FileUtils": """public class FileUtils {
        public static int mode = 3;
        public static String readTextFile(java.io.File f,int max,String tail) throws java.io.IOException {
            if (mode < 0) throw new java.io.IOException();
            return Integer.toString(mode);
        }
    }""",
    "content/ContentResolver": "public class ContentResolver {}",
    "provider/Settings": """public class Settings {
        public static class Secure {
            public static int mode = -1;
            public static boolean putInt(android.content.ContentResolver r,String key,int value){
                assert key.equals("r9_local_output");
                mode=value;
                return true;
            }
            public static int gain;
            public static int getInt(android.content.ContentResolver resolver,String key,int def){
                if (key.equals("r9_local_output")) return mode;
                assert key.equals("output_mode_po_gain");
                return gain;
            }
        }
    }""",
    "util/Slog": "public class Slog {public static int e(String tag, String msg){return 0;}}",
    "media/AudioSystem": """public class AudioSystem {
        public static final int STREAM_MUSIC=3, AUDIO_STATUS_OK=0, DEVICE_OUT_DEFAULT=1073741824;
        public static String trace="";
        public static int status;
        public static int setParameters(String p){trace+=p+";";return status;}
    }""",
}


def verify(trial, source, work):
    stage = work / "stage"
    M["stage"](trial, source, stage)
    # Exercise the Linux source preparation step without a platform checkout.
    tree = work / "tree"
    for name in ("build/envsetup.sh", "build/soong/soong_ui.bash", "build/make/core/build_id.mk"):
        dest = tree / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("BUILD_ID=UQ1A.231205.015\n")
    for item in (stage / "frameworks").rglob("*"):
        if item.is_file():
            target = tree / item.relative_to(stage)
            target.parent.mkdir(parents=True, exist_ok=True)
            if item.name in M["PINS"]:
                target.write_bytes((source / item.name).read_bytes())
    command = ["bash", ROOT / "scripts/build-r9-audio.sh", tree, stage]
    env = dict(os.environ, R9_STAGE_ONLY="1")
    last = tree / M["HAL"] / "stock-hidl.h"
    last.write_text("local change")
    failed = subprocess.run(command, env=env, capture_output=True)
    assert failed.returncode and b"local edits" in failed.stderr
    assert (tree / M["AF"] / "AudioFlinger.cpp").read_bytes() == (source / "AudioFlinger.cpp").read_bytes()
    last.unlink()
    for _ in range(2):
        subprocess.run(command, env=env, check=True)
    for item in (stage / "frameworks").rglob("*"):
        if item.is_file():
            assert (tree / item.relative_to(stage)).read_bytes() == item.read_bytes()
    files = P["load"](trial / "vendor.img")
    before = ET.fromstring(files[P["FALLBACK"]])
    after = ET.parse(stage / P["FALLBACK"][1:]).getroot()
    path = './modules/module[@name="primary"]'
    primary = after.find(path)
    for sink in ("Wired Headphones", "Wired Headset"):
        route = primary.find(f'./routes/route[@sink="{sink}"]')
        assert route.get("sources").split(",") == list(M["PCM"])
        primary.find("routes").remove(route)
        port = primary.find(f'./devicePorts/devicePort[@tagName="{sink}"]')
        assert port.get("role") == "sink"
        primary.find("devicePorts").remove(port)
    for name in M["PCM"]:
        port = path + f'/mixPorts/mixPort[@name="{name}"]'
        profiles = after.find(port).findall("profile")
        rates = {p.get("format"): P["rates"](p) for p in profiles}
        assert 192000 in rates["AUDIO_FORMAT_PCM_16_BIT"]
        if name == "deep_buffer":
            assert 768000 in rates["AUDIO_FORMAT_PCM_32_BIT"]
            assert rates["AUDIO_FORMAT_PCM_24_BIT_PACKED"] == (44100, 48000)
        after.find(port)[:] = before.find(port)[:]
    assert ET.tostring(after) == ET.tostring(before)
    files[P["STOCK"]] += b" "
    try:
        M["policy"](files)
    except ValueError:
        pass
    else:
        raise AssertionError("modified policy accepted")
    java = stage / M["JAVA"]
    svc = (java / "AudioService.java").read_text()
    assert svc.count("mR9StockAudio.request(") == 2 and "mR9StockAudio.reconnected()" in svc
    assert "int maxMusicVolume = 120;" in svc and "int defaultMusicVolume = 0;" in svc
    assert "isFixedVolumeDevice(device) || isFullVolumeDevice(device)" in svc
    af = (stage / M["AF"] / "AudioFlinger.cpp").read_text()
    assert "Mutex::Autolock _l(mLock);" in af and "AutoMutex lock(mHardwareLock);" in af
    assert "mPrimaryHardwareDev.load()" not in af
    assert "mPrimaryHardwareDev->hwDevice()->setParameters(keyValuePairs)" in af
    hal = (stage / M["HAL"] / "DeviceHalHidl.cpp").read_text()
    assert "u:r:system_server:s0" in hal and "getCallingUid() != 1000" in hal
    assert "r9::apply(command" in hal and "openPrimaryDevice(" not in hal
    ui = stage / M["VOLUME_UI"]
    status = stage / M["STATUS_UI"]
    assert 'level.update(ss.levelMax == 120' in (ui / 'VolumeDialogImpl.java').read_text()
    for name, tag in (("status_bar.xml", "com.android.systemui.statusbar.R9Playback"),
                      ("volume_dialog_row.xml", "com.android.systemui.volume.R9Level")):
        layout = ET.parse(stage / M["LAYOUT"] / name)
        assert len(layout.findall(".//" + tag)) == 1
    jdk = Path(os.environ["JAVA_HOME"]) / "bin"
    for name, stub in STUBS.items():
        folder, cls = name.split("/")
        (work / (cls + ".java")).write_text(f"package android.{folder};\n" + stub)
    subprocess.run([jdk / "javac", "-Xlint:all", "-Werror", "-d", work, *work.glob("*.java"),
                    java / "R9StockAudio.java", ROOT / "tests/volume/R9StockTest.java",
                    status / "R9Pcm.java", ROOT / "tests/volume/R9PcmTest.java"], check=True)
    subprocess.run([jdk / "java", "-ea", "-cp", work, "com.android.server.audio.R9StockTest"], check=True)
    subprocess.run([jdk / "java", "-ea", "-cp", work, "com.android.systemui.statusbar.R9PcmTest"], check=True)
    subprocess.run(["clang++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                    ROOT / "tests/stock-audio.cpp", "-o", work / "native"], check=True)
    subprocess.run([work / "native"], check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(sys.argv[1]), Path(sys.argv[2]), Path(tmp))
    print("PASS pinned staging, wired policy, Java routes and 605 DAC/gain combinations with faults")
