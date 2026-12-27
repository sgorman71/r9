package io.github.sgorman71.rgblab;

import android.app.*;
import android.content.Context;
import android.content.Intent;
import android.os.IBinder;
import android.os.Build;
import android.content.pm.ServiceInfo;

/** Optional visible monitoring indicator. The notification listener owns playback. */
public final class Monitor extends Service {
    static boolean running;
    static boolean blocked;
    private static boolean stopping;

    static void sync(Context context) {
        Intent intent = new Intent(context,Monitor.class);
        if (!wanted(context)) {
            stopping = context.stopService(intent) || stopping;
            blocked = false;
        } else if (!running) {
            try {
                context.startForegroundService(intent);
                blocked = false;
            } catch (IllegalStateException | SecurityException denied) {
                blocked = true; // Background launches may be restricted. Retry from the UI.
            }
        }
    }

    private static boolean wanted(Context c) {
        return Now.connected != null && Now.connected.automatic && Now.verified
                && Startup.prefs(c).getBoolean("protect",false) && Now.granted(c);
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (!wanted(this)) {
            stopSelf();
            return START_NOT_STICKY;
        }
        NotificationManager manager = getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel("monitor","Playback monitoring",
                NotificationManager.IMPORTANCE_LOW));
        PendingIntent open = PendingIntent.getActivity(this,0,new Intent(this,Lab.class)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP),
                PendingIntent.FLAG_IMMUTABLE);
        Notification note = new Notification.Builder(this,"monitor")
                .setContentTitle("RGB Lab is monitoring playback")
                .setContentText("Tap to open lighting controls")
                .setSmallIcon(android.R.drawable.ic_menu_view).setOngoing(true)
                .setContentIntent(open).build();
        try {
            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(9,note,ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
            } else {
                startForeground(9,note);
            }
            running = true;
            blocked = false;
        } catch (IllegalStateException | SecurityException denied) {
            blocked = true;
            stopSelf();
        }
        Now.publish();
        return START_NOT_STICKY;
    }

    @Override public IBinder onBind(Intent intent) { return null; }
    @Override public void onDestroy() {
        running = false;
        boolean restart = stopping && !blocked && wanted(this);
        stopping = false;
        if (restart) sync(this);
        Now.publish();
        super.onDestroy();
    }
}
