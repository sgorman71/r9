package com.android.server.audio;

import android.media.AudioSystem;
import android.os.FileUtils;
import android.os.Handler;
import android.os.UEventObserver;
import android.provider.Settings;
import android.content.ContentResolver;

import java.io.File;
import java.io.IOException;
import java.util.Set;
import java.util.function.IntConsumer;
import java.util.function.Supplier;

/** The standard Android key and media-session paths remain in charge of the index. */
final class R9StockAudio extends UEventObserver {
    private static final File SELECTOR =
            new File("/sys/devices/virtual/misc/fiio_control/output_mode");
    private final IntConsumer resetIndex;
    private final Handler worker;
    private final ContentResolver settings;
    private final Supplier<Set<Integer>> devices;
    private volatile int generation;
    private volatile boolean offline;
    private final ThreadLocal<Integer> dispatchToken = new ThreadLocal<>();
    private int latest;
    private int requestedDevice;
    private int requestedIndex = -1;

    // Only an accepted volume change may authorize a matching nonzero apply.
    synchronized int request(int device, int tenths) {
        if (offline || !local(device)) return 0;
        revisions.incrementAndGet(device);
        requestedDevice = device;
        requestedIndex = tenths >= 0 && tenths <= 1200 ? (tenths + 5) / 10 : -1;
        if (++latest == 0) ++latest;
        return latest;
    }

    void dispatch(int token, Runnable apply) {
        dispatchToken.set(token);
        try {
            apply.run();
        } finally {
            dispatchToken.remove();
        }
    }

    private synchronized boolean consume(int device, int index, int epoch) {
        Integer token = dispatchToken.get();
        if (token == null || token != latest || epoch != generation
                || requestedDevice != device) return false;
        boolean match = requestedIndex == index;
        requestedIndex = -1;
        return match;
    }

    private final java.util.concurrent.atomic.AtomicIntegerArray revisions =
            new java.util.concurrent.atomic.AtomicIntegerArray(9);
    // Accessed only on the audio handler.
    private int readyEpoch = -1;
    private int activeGain = -1;
    private int readyDevice;
    private String readyName;

    R9StockAudio(Handler worker, ContentResolver settings, Supplier<Set<Integer>> devices,
            IntConsumer resetIndex) {
        this.resetIndex = resetIndex;
        this.worker = worker;
        this.settings = settings;
        this.devices = devices;
    }

    static String key(int mode) {
        switch (mode) {
            case 0: return "output_mode_po_pre";
            case 1: return "output_mod_pre"; // stock spelling
            case 3: return "output_mode_po";
            default: return null; // fixed line out, startup or unknown
        }
    }

    private static int mode() {
        try {
            return Integer.parseInt(FileUtils.readTextFile(SELECTOR, 16, null).trim());
        } catch (IOException | RuntimeException unavailable) {
            return -1;
        }
    }

    private static boolean local(int device) {
        return device == 2 || device == 4 || device == 8;
    }

    void start() {
        startObserving("OUTPUT_TYPE=");
        startObserving("HEADSET_STATE=");
        reset();
    }

    @Override public void onUEvent(UEvent event) {
        if ("change".equals(event.get("ACTION")) && (event.get("OUTPUT_TYPE") != null
                || event.get("HEADSET_STATE") != null)) reset();
    }

    synchronized void invalidate() {
        offline = true;
        int epoch = ++generation;
        worker.post(() -> {
            if (epoch == generation) publish(-1);
        });
    }

    synchronized void reset() {
        requestedIndex = -1;
        int epoch = ++generation;
        worker.post(() -> {
            if (epoch != generation || offline) return;
            Set<Integer> routes = devices.get();
            int device = routes.size() == 1 ? routes.iterator().next() : -1;
            int selector = local(device) ? mode() : -1;
            initialize(device, selector, epoch);
        });
    }

    synchronized void reconnected() {
        offline = false;
        reset();
    }

    private void initialize(int device, int selector, int epoch) {
        String name = key(selector);
        readyEpoch = -1;
        activeGain = -1;
        if (name != null && send(name, 0, 0, epoch)) {
            if (generation != epoch || offline) return;
            resetIndex.accept(device);
            readyDevice = device;
            readyName = name;
            readyEpoch = epoch;
        }
        if (generation != epoch) return;
        // Inform the system volume panel only. Never use this cache to select a route.
        int visible = (readyEpoch == epoch || selector == 2) ? selector : -1;
        publish(visible);
    }

    private void publish(int visible) {
        try {
            if (Settings.Secure.getInt(settings, "r9_local_output", -1) != visible) {
                Settings.Secure.putInt(settings, "r9_local_output", visible);
            }
        } catch (RuntimeException unavailable) {
            android.util.Slog.e("R9StockAudio", "Output display unavailable");
        }
    }

    void applied(int stream, int device, int index, int max, boolean muted) {
        if (stream != AudioSystem.STREAM_MUSIC || offline) return;
        if (!local(device)) {
            if (device == AudioSystem.DEVICE_OUT_DEFAULT && muted) reset();
            return;
        }
        boolean zero = muted || max != 1200 || index <= 0 || index > 120;
        int epoch = generation;
        boolean requested = consume(device, index, epoch);
        if (!zero && !requested) return;
        int revision = revisions.incrementAndGet(device);
        worker.post(() -> {
            if (epoch != generation || (!zero && revision != revisions.get(device))) return;
            Set<Integer> routes = devices.get();
            if (routes.size() != 1 || !routes.contains(device)) return;
            int selector = mode();
            String name = key(selector);
            if (readyEpoch != epoch || device != readyDevice || !readyName.equals(name)) {
                initialize(device, selector, epoch);
                return;
            }
            int level = zero ? 0 : index;
            int gain = 0;
            if (level != 0) {
                try {
                    gain = Settings.Secure.getInt(settings, name + "_gain", 0);
                } catch (RuntimeException unavailable) {
                    level = 0;
                }
                if (gain < 0 || gain > 4) {
                    level = 0;
                    gain = 0;
                }
            }
            if (!zero && revision != revisions.get(device)) return;
            // Never replay an old level on a newly selected gain or route.
            if (level > 1 && activeGain != gain) {
                level = 0;
                gain = 0;
                resetIndex.accept(device);
            }
            if (!send(name, level, gain, epoch)) {
                readyEpoch = -1;
                activeGain = -1;
                publish(-1);
            } else {
                activeGain = level == 0 ? -1 : gain;
            }
        });
    }

    private boolean send(String name, int level, int gain, int epoch) {
        if (!name.equals(key(mode())) || epoch != generation || offline) return false;
        if (AudioSystem.setParameters("r9_local=" + level + "," + gain) != AudioSystem.AUDIO_STATUS_OK) {
            android.util.Slog.e("R9StockAudio", "Primary DAC request failed");
            return false;
        }
        return true;
    }
}
