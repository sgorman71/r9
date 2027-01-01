package com.android.systemui.statusbar;

import java.math.BigDecimal;

/** PCM payload rate at an Android port, never an encoded file bitrate. */
final class R9Pcm {
    static String label(int hz, int channels, int bits, boolean floating) {
        if (hz < 8000 || hz > 768000 || channels < 1 || channels > 8
                || (bits != 16 && bits != 24 && bits != 32) || (floating && bits != 32)) return "";
        String rate = BigDecimal.valueOf(hz, 3).stripTrailingZeros().toPlainString();
        String kbps = BigDecimal.valueOf((long) hz * channels * bits, 3)
                .stripTrailingZeros().toPlainString();
        return "OUT PCM " + rate + " kHz · " + bits + (floating ? "f" : "b") + " · " + kbps + " kb/s";
    }
}
