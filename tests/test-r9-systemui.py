"""Compile against Android SDK views with narrow stand-ins for hidden media APIs."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

HIDDEN = {
    "AudioManager": """
        public static final int SUCCESS=0;
        public interface OnAudioPortUpdateListener {
            void onAudioPortListUpdate(AudioPort[] ports);
            void onAudioPatchListUpdate(AudioPatch[] patches);
            void onServiceDied();
        }
        public static abstract class AudioPlaybackCallback {
            public void onPlaybackConfigChanged(java.util.List<AudioPlaybackConfiguration> c){}
        }
        public native void registerAudioPortUpdateListener(OnAudioPortUpdateListener v);
        public native void unregisterAudioPortUpdateListener(OnAudioPortUpdateListener v);
        public native void registerAudioPlaybackCallback(AudioPlaybackCallback c, android.os.Handler h);
        public native void unregisterAudioPlaybackCallback(AudioPlaybackCallback c);
        public native java.util.List<AudioPlaybackConfiguration> getActivePlaybackConfigurations();
        public static native int listAudioPatches(java.util.ArrayList<AudioPatch> p);
    """,
    "AudioPlaybackConfiguration": """
        public native boolean isActive();
        public native AudioAttributes getAudioAttributes();
        public native AudioDeviceInfo getAudioDeviceInfo();
    """,
    "AudioPatch": "public native AudioPortConfig[] sources(); public native AudioPortConfig[] sinks();",
    "AudioPort": "public native int id();",
    "AudioMixPort extends AudioPort": "",
    "AudioPortConfig": """
        public native AudioPort port();
        public native int samplingRate();
        public native int channelMask();
        public native int format();
    """,
}


def check(sdk, stage, temp):
    src = stage / "frameworks/base/packages/SystemUI"
    for name, body in HIDDEN.items():
        (temp / (name.split()[0] + ".java")).write_text(
            f"package android.media; public class {name} {{ {body} }}")
    (temp / "BackgroundThread.java").write_text(
        "package com.android.internal.os; public class BackgroundThread {"
        "public static native android.os.Handler getHandler();}")
    subprocess.run([Path(os.environ["JAVA_HOME"]) / "bin/javac", "-Xlint:all", "-Werror",
                    "-cp", sdk / "android-35/android.jar", "-d", temp, *temp.glob("*.java"),
                    *src.glob("src/com/android/systemui/*/R9*.java")], check=True)
    subprocess.run([sdk / "android-15/aapt2", "compile", *src.glob("res/layout/*.xml"),
                    "-o", temp / "layouts.zip"], check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as scratch:
        check(Path(sys.argv[1]), Path(sys.argv[2]), Path(scratch))
