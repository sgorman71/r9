package io.github.sgorman71.rgblab;

/** Immutable per-zone idle settings and cyclic color sampling. No Android dependencies. */
final class Idle {
    static final String[] PALETTES = {"Full spectrum", "Red / White / Blue", "Blue / Purple",
            "Ocean", "Sunset"};
    static final int[] SECONDS = {5, 10, 20, 40, 60};
    private static final int[][] HUES = {{}, {0xff0000, 0xffffff, 0x0000ff},
            {0x0044ff, 0x9900ff}, {0x0044ff, 0x00ffff, 0x00aa88},
            {0xff2200, 0xff9900, 0xff3399}};
    final boolean enabled, sweep;
    final int color, palette, seconds;

    Idle(boolean enabled, boolean sweep, int color, int palette, int seconds) {
        this.enabled = enabled;
        this.sweep = sweep;
        this.color = color & 0xffffff;
        this.palette = Math.max(0, Math.min(PALETTES.length-1, palette));
        this.seconds = Math.max(5, Math.min(60, seconds));
    }

    int sample(long elapsedMillis) {
        if (!sweep) return color;
        float phase = Math.floorMod(elapsedMillis, seconds * 1000L) / (seconds * 1000f);
        if (palette == 0) return Colors.hsv(360 * phase, 1, 1);
        int[] hues = HUES[palette];
        float step = phase * hues.length;
        int index = (int) step;
        return Colors.mix(hues[index], hues[(index+1) % hues.length], step-index);
    }

    static boolean eligible(boolean automatic, boolean verified, boolean access,
            boolean playing, boolean manual) {
        return automatic && verified && access && !playing && !manual;
    }
}
