package io.github.sgorman71.rgblab;

/** Immutable per-zone solid idle settings. No Android dependencies. */
final class Idle {
    final boolean enabled;
    final int color;

    Idle(boolean enabled, int color) {
        this.enabled = enabled;
        this.color = color & 0xffffff;
    }

    static boolean eligible(boolean automatic, boolean verified, boolean access,
            boolean playing, boolean manual) {
        return automatic && verified && access && !playing && !manual;
    }
}
