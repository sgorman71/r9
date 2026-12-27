package io.github.sgorman71.rgblab;

/** Immutable per-zone solid idle settings. No Android dependencies. */
final class Idle {
    final boolean enabled;
    final int color, percent;

    Idle(boolean enabled, int color) {
        this(enabled,color,100);
    }

    Idle(boolean enabled, int color, int percent) {
        this.percent = percent >= 1 && percent <= 100 ? percent : 100;
        this.enabled = enabled;
        this.color = color & 0xffffff;
    }

    /** Monotonic deadline: duplicate no-playback events do not restart the grace period. */
    static final class Delay {
        static final long MILLIS = 4000;
        private long due = -1;

        boolean start(long now) {
            if (due >= 0) return false;
            due = now + MILLIS;
            return true;
        }

        long remaining(long now) { return due < 0 ? MILLIS : Math.max(0,due-now); }
        void cancel() { due = -1; }
    }

    static boolean eligible(boolean automatic, boolean verified, boolean access,
            boolean playing, boolean manual) {
        return automatic && verified && access && !playing && !manual;
    }
}
