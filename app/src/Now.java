package io.github.sgorman71.rgblab;

import android.app.Notification;
import android.app.NotificationManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.Icon;
import android.media.MediaMetadata;
import android.media.session.MediaController;
import android.media.session.MediaSessionManager;
import android.media.session.PlaybackState;
import android.os.Handler;
import android.os.Looper;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;

import java.io.File;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Android binds this service only after notification access has been granted. */
public final class Now extends NotificationListenerService {
    interface Observer { void changed(); }
    static final Lights lights = new Lights(new File("/sys/devices/platform/leds_common_module"));
    static final Output output = new Output(lights);
    static boolean verified;
    static Now connected;
    static Observer observer;
    static void publish() { if (observer != null) observer.changed(); }

    String player = "", title = "", artist = "", album = "", source = "", result = "";
    Bitmap image;
    Tuning.Palette palette;
    private final Runnable noArt = this::fallbackColor;
    private boolean waiting;
    private boolean idleRunning, idleSuppressed;
    private final Idle.Delay idleDelay = new Idle.Delay();
    private final Runnable idleReady = () -> { syncIdle(false); publish(); };
    boolean automatic, writing;
    private String key = "";
    private long outputId;
    private final Playback playback = new Playback();
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService decoder = Executors.newSingleThreadExecutor();
    private final List<MediaController> controllers = new ArrayList<>();
    private final List<MediaController.Callback> callbacks = new ArrayList<>();
    private MediaSessionManager manager;
    private MediaController active;
    private SharedPreferences prefs;
    private final MediaSessionManager.OnActiveSessionsChangedListener sessions = this::bind;
    private final Runnable refresh = this::read;

    static boolean granted(Context context) {
        return context.getSystemService(NotificationManager.class)
            .isNotificationListenerAccessGranted(new ComponentName(context, Now.class));
    }

    @Override public void onListenerConnected() {
        super.onListenerConnected();
        if (connected == this) return;
        manager = getSystemService(MediaSessionManager.class);
        prefs = getSharedPreferences("studio", MODE_PRIVATE);
        connected = this;
        Startup.init(this);
        ComponentName component = new ComponentName(this, Now.class);
        try {
            manager.addOnActiveSessionsChangedListener(sessions, component, main);
            bind(manager.getActiveSessions(component));
            Startup.connected();
            restore();
            publish();
        } catch (SecurityException denied) {
            disconnect();
            Startup.reconnect(this);
        }
    }

    void restore() {
        if (connected != this) return;
        boolean resume = Recovery.resume(prefs.getBoolean("auto",false),verified,granted(this));
        if (resume && !automatic) {
            automatic = true;
            queue();
        }
        Monitor.sync(this);
    }

    private void unbind() {
        for (int i=0;i<controllers.size();i++) controllers.get(i).unregisterCallback(callbacks.get(i));
        controllers.clear();
        callbacks.clear();
    }

    private void bind(List<MediaController> list) {
        if (connected != this) return;
        unbind();
        if (list != null) for (MediaController c : list) {
            MediaController.Callback callback = new MediaController.Callback() {
                @Override public void onPlaybackStateChanged(PlaybackState state) { choose(); }
                @Override public void onMetadataChanged(MediaMetadata data) {
                    if (c == active) choose();
                }
                @Override public void onSessionDestroyed() {
                    if (connected != Now.this) return;
                    try { bind(manager.getActiveSessions(new ComponentName(Now.this, Now.class))); }
                    catch (SecurityException denied) { disconnect(); }
                }
            };
            controllers.add(c);
            callbacks.add(callback);
            c.registerCallback(callback, main);
        }
        choose();
    }

    private static String text(MediaMetadata m, String name) {
        if (m == null) return "";
        CharSequence s = m.getText(name);
        return s == null ? "" : s.toString();
    }

    private void choose() {
        if (connected != this) return;
        int[] states = new int[controllers.size()];
        for (int i=0;i<states.length;i++) {
            PlaybackState state = controllers.get(i).getPlaybackState();
            if (state != null) states[i] = state.getState();
        }
        int index = Playback.playing(states, PlaybackState.STATE_PLAYING);
        active = index < 0 ? null : controllers.get(index);
        MediaMetadata m = active == null ? null : active.getMetadata();
        title = text(m, MediaMetadata.METADATA_KEY_TITLE);
        if (title.isEmpty()) title = text(m, MediaMetadata.METADATA_KEY_DISPLAY_TITLE);
        artist = text(m, MediaMetadata.METADATA_KEY_ARTIST);
        if (artist.isEmpty()) artist = text(m, MediaMetadata.METADATA_KEY_ALBUM_ARTIST);
        album = text(m, MediaMetadata.METADATA_KEY_ALBUM);
        player = active == null ? "" : active.getPackageName();
        String next = active == null ? "" : player + "\n" + active.getSessionToken().hashCode()
                + "\n" + text(m, MediaMetadata.METADATA_KEY_MEDIA_ID) + "\n" + title + "\n" + artist + "\n" + album;
        if (!next.equals(key)) {
            idleSuppressed = false;
            cancelAuto();
            key = next;
            image = null;
            palette = null;
            result = "";
            source = active == null ? "" : "Looking for artwork…";
            publish();
        }
        queue();
    }

    private long ticket;
    private void queue() {
        ticket = playback.select(key);
        main.removeCallbacks(refresh);
        if (active != null) main.postDelayed(refresh, 200);
        else { syncIdle(false); publish(); }
    }

    @SuppressWarnings("deprecation")
    private boolean matches(StatusBarNotification entry) {
        if (active == null || !active.getPackageName().equals(entry.getPackageName())) return false;
        Notification n = entry.getNotification();
        if (n.extras == null) return false;
        Object token = n.extras.getParcelable(Notification.EXTRA_MEDIA_SESSION);
        return active.getSessionToken().equals(token);
    }

    @Override public void onNotificationPosted(StatusBarNotification entry) {
        if (connected == this && matches(entry)) queue();
    }

    @Override public void onNotificationRemoved(StatusBarNotification entry) {
        if (connected == this && matches(entry)) queue();
    }

    private Icon fallback() {
        StatusBarNotification[] entries = getActiveNotifications();
        if (entries == null) return null;
        for (StatusBarNotification entry : entries) {
            if (!matches(entry)) continue;
            Notification n = entry.getNotification();
            CharSequence caption = n.extras.getCharSequence(Notification.EXTRA_TITLE);
            if (!title.isEmpty() && (caption == null || !title.contentEquals(caption))) continue;
            Icon icon = n.getLargeIcon();
            if (icon != null && (icon.getType() == Icon.TYPE_BITMAP ||
                    icon.getType() == Icon.TYPE_ADAPTIVE_BITMAP)) return icon;
        }
        return null;
    }

    private void read() {
        if (connected != this || active == null) return;
        if (!granted(this)) { disconnect(); return; }
        MediaMetadata m = active.getMetadata();
        long id = ticket;
        Bitmap bitmap = null;
        if (m != null) for (String field : new String[]{MediaMetadata.METADATA_KEY_ALBUM_ART,
                MediaMetadata.METADATA_KEY_ART, MediaMetadata.METADATA_KEY_DISPLAY_ICON}) {
            bitmap = m.getBitmap(field);
            if (bitmap != null && !bitmap.isRecycled()) break;
            bitmap = null;
        }
        if (bitmap != null) {
            decode(id, bitmap, null);
        } else tryFallback(id);
    }

    private void tryFallback(long id) {
        if (connected != this || !playback.current(id)) return;
        try {
            Icon icon = fallback();
            if (icon != null) decode(id, null, icon);
            else missing();
        } catch (SecurityException denied) { disconnect(); }
    }

    private void fallbackColor() {
        waiting = false;
        if (connected != this || !automatic || active == null || palette != null
                || !verified || !granted(this) || !prefs.getBoolean("fallback",false)) return;
        if (!playback.accept(ticket,0)) return;
        int fallback = prefs.getInt("fallbackColor",0xff8000);
        write(Tone.adjust(prefs,fallback,0),Tone.adjust(prefs,fallback,1));
    }

    private void missing() {
        if (palette != null) cancelAuto();
        image = null;
        palette = null;
        source = "No cover available";
        if (automatic && !waiting && prefs.getBoolean("fallback",false)) {
            waiting = true;
            main.postDelayed(noArt,2000);
        }
        publish();
    }

    private void decode(long id, Bitmap raw, Icon icon) {
        main.removeCallbacks(noArt);
        waiting = false;
        decoder.execute(() -> {
            try {
                Bitmap small;
                if (raw != null) {
                    float scale = Math.min(1f, 320f / Math.max(raw.getWidth(),raw.getHeight()));
                    Bitmap scaled = Bitmap.createScaledBitmap(raw, Math.max(1,Math.round(raw.getWidth()*scale)),
                            Math.max(1,Math.round(raw.getHeight()*scale)),true);
                    small = scaled.copy(Bitmap.Config.ARGB_8888,false);
                } else {
                    Drawable drawable = icon.loadDrawable(this);
                    if (drawable == null) throw new IllegalArgumentException("Missing image");
                    small = Bitmap.createBitmap(320,320,Bitmap.Config.ARGB_8888);
                    drawable.setBounds(0,0,320,320);
                    drawable.draw(new Canvas(small));
                }
                int w = small.getWidth(), h = small.getHeight();
                int[] pixels = new int[w*h];
                small.getPixels(pixels,0,w,0,0,w,h);
                Tuning.Palette colors = Tuning.extract(pixels);
                int hash = Arrays.hashCode(pixels);
                main.post(() -> {
                    if (connected != this || !playback.current(id)) return;
                    if (!granted(this)) { disconnect(); return; }
                    main.removeCallbacks(noArt);
                    waiting = false;
                    image = small;
                    palette = colors;
                    source = raw == null ? "Media notification" : "Media session";
                    if (automatic && playback.accept(id,hash)) apply();
                    publish();
                });
            } catch (RuntimeException unusable) {
                main.post(() -> {
                    if (connected != this || !playback.current(id)) return;
                    if (raw != null) tryFallback(id);
                    else missing();
                });
            }
        });
    }

    static Idle idleSettings(SharedPreferences prefs, int zone) {
        String key = "idle" + zone;
        return new Idle(prefs.getBoolean(key + "Enabled",false),
                prefs.getInt(key + "Color",0x0044ff),prefs.getInt(key + "Percent",100));
    }

    void idleChanged() {
        if (active != null) return;
        idleSuppressed = false;
        syncIdle(idleRunning);
        publish();
    }

    private void syncIdle(boolean immediate) {
        if (idleRunning && !immediate) return;
        if (connected != this || !Idle.eligible(automatic,verified,
                granted(this),active != null,idleSuppressed)) {
            if (idleRunning) cancelAuto();
            return;
        }
        Idle left = idleSettings(prefs,0), right = idleSettings(prefs,1);
        if (!left.enabled && !right.enabled) {
            if (idleRunning) {
                cancelAuto();
                result = "";
            } else {
                main.removeCallbacks(idleReady);
                idleDelay.cancel();
            }
            return;
        }
        if (!immediate) {
            long now = android.os.SystemClock.uptimeMillis();
            if (idleDelay.start(now)) main.postDelayed(idleReady,Idle.Delay.MILLIS);
            if (idleDelay.remaining(now) > 0) return;
        }
        main.removeCallbacks(idleReady);
        idleRunning = true;
        writing = true;
        long request = ++outputId;
        output.idle(left,right,(message,rgb,done) -> {
            if (done) main.post(() -> {
                if (request != outputId || connected != this) return;
                writing = false;
                result = message;
                publish();
            });
        });
        result = "Idle mode";
    }

    void cancelAuto() {
        main.removeCallbacks(idleReady);
        idleDelay.cancel();
        if (writing || idleRunning) output.stop();
        idleRunning = false;
        main.removeCallbacks(noArt);
        waiting = false;
        outputId++;
        writing = false;
    }

    void manual() {
        idleSuppressed = true;
        cancelAuto();
        playback.override();
        result = "";
    }

    void toggle(boolean on) {
        cancelAuto();
        automatic = on && verified && connected == this && granted(this);
        prefs.edit().putBoolean("auto",automatic).apply();
        Monitor.sync(this);
        result = "";
        if (automatic) { idleSuppressed = false; playback.enable(); queue(); }
        publish();
    }

    private void apply() {
        if (!verified || !automatic || !granted(this)) return;
        boolean raw = prefs.getBoolean("raw",false);
        write(Tone.color(prefs,palette,0,raw),Tone.color(prefs,palette,1,raw));
    }

    private void write(int knob, int strip) {
        Lights.Zone zone = Lights.Zone.valueOf(prefs.getString("zone","KNOB"));
        long request = ++outputId;
        writing = true;
        result = "Applying…";
        output.start(zone,Lights.rgb(knob),Lights.rgb(strip),prefs.getInt("fade",0),-1,(message,rgb,done) -> {
            if (done) main.post(() -> {
                if (request != outputId || connected != this) return;
                writing = false;
                result = message;
                publish();
            });
        });
    }

    private void disconnect() {
        if (connected != this) return;
        automatic = false;
        cancelAuto();
        connected = null;
        Monitor.sync(this);
        main.removeCallbacks(refresh);
        unbind();
        try {
            if (manager != null) manager.removeOnActiveSessionsChangedListener(sessions);
        } catch (SecurityException revoked) { /* Access was already removed. */ }
        playback.select("");
        active = null;
        image = null;
        palette = null;
        player = title = artist = album = key = source = result = "";
        publish();
    }

    @Override public void onListenerDisconnected() {
        disconnect();
        Startup.reconnect(this);
        super.onListenerDisconnected();
    }

    @Override public void onDestroy() {
        disconnect();
        Startup.reconnect(this);
        decoder.shutdownNow();
        super.onDestroy();
    }
}
