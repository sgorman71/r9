package com.android.systemui.statusbar;

public class R9PcmTest {
    public static void main(String[] args) {
        assert R9Pcm.label(44100, 2, 16, false).equals("OUT PCM 44.1 kHz · 16b · 1411.2 kb/s");
        assert R9Pcm.label(192000, 2, 24, false).equals("OUT PCM 192 kHz · 24b · 9216 kb/s");
        assert R9Pcm.label(48000, 2, 32, true).contains("32f");
        assert R9Pcm.label(0, 2, 24, false).isEmpty();
        assert R9Pcm.label(96000, 0, 24, false).isEmpty();
        assert R9Pcm.label(96000, 2, 16, true).isEmpty();
    }
}
