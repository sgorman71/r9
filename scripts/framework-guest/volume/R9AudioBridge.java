package com.android.server.audio;

import android.os.Handler;
import android.os.UEventObserver;
import android.view.KeyEvent;
import java.util.function.BooleanSupplier;

/** Source overlay for the R9 build of system_server. Observation only on the current kernel. */
public final class R9AudioBridge extends UEventObserver {
    private static volatile R9AudioBridge instance;
    private final Handler worker;
    private final R9VolumeSession session;

    // An unverified output must never be enabled by a property, app or shell command.
    private static final R9VolumeSession.Interlock UNAVAILABLE = new R9VolumeSession.Interlock() {
        public boolean closedFor(int epoch) { return false; }
        public boolean trustedPath(String path, boolean selector) { return false; }
        public boolean ownsLocalMusic(int epoch) { return false; }
        public boolean trustedEncoder(int id) { return false; }
    };

    private R9AudioBridge(Handler handler, BooleanSupplier local) {
        worker = handler;
        session = new R9VolumeSession(UNAVAILABLE, local, new R9Primary(this::dead));
    }

    static synchronized void start(Handler worker, BooleanSupplier local) {
        if (instance != null) return;
        instance = new R9AudioBridge(worker, local);
        instance.startObserving("KERNELEVENT=change");
    }

    private void dead() { session.died(); }

    static void serverDied() {
        R9AudioBridge bridge = instance;
        if (bridge != null) bridge.dead();
    }

    @Override public void onUEvent(UEvent event) {
        String mode = event.get("OUTPUT_TYPE");
        String jack = event.get("HEADSET_STATE");
        String type = event.get("HEADSET_TYPE");
        if (mode == null && jack == null && type == null) return;
        int epoch = session.observe(event.get("ACTION"), event.get("DEVPATH"), mode, jack, type);
        if (epoch != 0 && !post(epoch, 0, 0)) session.invalidate();
    }

    private boolean post(int epoch, int direction, long time) {
        return worker.post(() -> session.run(epoch, direction, time));
    }

    // Local policy only. The suggested-stream Binder path loses device identity.
    public static boolean consume(KeyEvent event, boolean injected) {
        R9AudioBridge bridge = instance;
        if (bridge == null) return false;
        int key = event.getKeyCode();
        if (key != KeyEvent.KEYCODE_VOLUME_UP && key != KeyEvent.KEYCODE_VOLUME_DOWN) return false;
        return bridge.session.key(event.getDeviceId(), event.getScanCode(), key,
                event.getAction(), event.getRepeatCount(), event.isCanceled(), injected,
                event.getEventTime(), bridge::post);
    }
}
