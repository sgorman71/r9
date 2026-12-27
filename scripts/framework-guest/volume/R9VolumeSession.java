package com.android.server.audio;

import java.util.function.BooleanSupplier;

/** One AudioService instance. No Binder entry point or external control broadcasts. */
final class R9VolumeSession {
    interface Primary {
        int transact(int code, int argument);
    }

    // A real interlock must prevent a physical transition or silence it before
    // notification. A post-change uevent or cached mixer value cannot grant it.
    interface Interlock {
        boolean closedFor(int generation);
        boolean ownsLocalMusic(int generation);
        boolean trustedEncoder(int deviceId);
        boolean trustedPath(String path, boolean selector);
    }

    private final Interlock gate;
    private final BooleanSupplier local;
    private final Primary primary;
    private final int[] state = new int[4]; // owned by the serialized audio worker
    private volatile int generation = 1;
    private volatile boolean po;
    private volatile boolean balanced;
    private volatile boolean dead;
    private volatile int armed;
    private int keyDevice = -1;
    private int pressed;
    private static final long MAX_AGE_MS = 250;
    private long lastTime = -1;

    R9VolumeSession(Interlock gate, BooleanSupplier local, Primary primary) {
        this.gate = gate;
        this.local = local;
        this.primary = primary;
    }

    synchronized void invalidate() {
        armed = 0;
        po = balanced = false;
        pressed = 0;
        keyDevice = -1;
        if (generation == Integer.MAX_VALUE) dead = true;
        else generation++;
    }

    synchronized void died() {
        dead = true;
        invalidate();
    }

    // A route change always requires new evidence. Neither signal alone arms.
    synchronized int observe(String action, String path, String mode, String jack, String type) {
        boolean hasMode = mode != null;
        boolean hasJack = jack != null || type != null;
        if (dead || hasMode == hasJack || !"change".equals(action) || path == null
                || !gate.trustedPath(path, hasMode) || (hasMode && !"3".equals(mode))
                || (hasJack && (!"8".equals(jack) || !"8".equals(type)))) {
            invalidate();
            return 0;
        }
        if ((hasMode && po) || (hasJack && balanced)) invalidate();
        po |= hasMode;
        balanced |= hasJack;
        return po && balanced ? generation : 0;
    }

    private boolean valid(int epoch) {
        return epoch == generation && !dead && po && balanced && gate.closedFor(epoch)
                && gate.ownsLocalMusic(epoch) && local.getAsBoolean() && generation == epoch;
    }

    // Called by the native controller before and after every transaction.
    private int command(int epoch, int code, int value) {
        if (!valid(epoch)) return -1;
        if (code == 0) return 0;
        int result = primary.transact(code, value);
        if (result < 0) died();
        return result;
    }

    private static final class Native {
        static { System.loadLibrary("r9volume"); }
        static void load() {}
    }

    private native int apply(int[] state, int epoch, int direction);

    // Worker only, never make a HAL call holding the input or route lock.
    void run(int epoch, int direction, long eventTime) {
        if (epoch <= 0 || epoch != generation) return;
        int result;
        try {
            long now = android.os.SystemClock.uptimeMillis();
            if (!valid(epoch) || (direction != 0 && (armed != epoch || eventTime < 0
                    || now < eventTime || now - eventTime > MAX_AGE_MS))) {
                invalidate();
                return;
            }
            Native.load();
            result = apply(state, epoch, direction);
        } catch (LinkageError | RuntimeException failure) {
            died();
            return;
        }
        synchronized (this) {
            if (epoch != generation) return;
            if (result == 0) invalidate();
            else armed = epoch;
        }
    }

    interface Post {
        boolean enqueue(int generation, int direction, long eventTime);
    }

    synchronized boolean key(int id, int scan, int key, int action, int repeats,
            boolean cancelled, boolean injected, long time, Post post) {
        if (injected || id < 0 || armed == 0 || armed != generation
                || !gate.trustedEncoder(id) || (key != 24 && key != 25)) return false;
        if (cancelled || time < 0 || time < lastTime || scan != (key == 24 ? 115 : 114)) {
            invalidate();
            return true;
        }
        if (action == 0 && repeats == 0 && pressed == 0 && time > lastTime) {
            pressed = key;
            keyDevice = id;
        } else if (action == 1 && repeats == 0 && pressed == key && keyDevice == id
                && time - lastTime <= MAX_AGE_MS) {
            pressed = 0;
            if (!post.enqueue(armed, key == 24 ? 1 : -1, time)) invalidate();
        } else {
            invalidate();
        }
        lastTime = time;
        return true;
    }
}
