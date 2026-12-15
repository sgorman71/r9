package io.github.sgorman71.rgblab;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.service.notification.NotificationListenerService;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.concurrent.TimeUnit;

/** Boot and listener callbacks are event driven. No ongoing watchdog. */
public final class Startup extends BroadcastReceiver {
    private static final Handler main = new Handler(Looper.getMainLooper());
    private static boolean started;
    private static String identity;
    private static int attempt;
    private static boolean pending;
    static String scope = "Checking firmware";

    static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences("studio", Context.MODE_PRIVATE);
    }

    private static String slot() {
        Process process = null;
        try {
            process = new ProcessBuilder("/system/bin/getprop","ro.boot.slot_suffix").start();
            if (process.waitFor(2,TimeUnit.SECONDS) && process.exitValue()==0) {
                try (BufferedReader in = new BufferedReader(new InputStreamReader(process.getInputStream()))) {
                    return in.readLine();
                }
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (java.io.IOException | SecurityException unavailable) {
            // Some builds restrict boot properties to system processes.
        } finally {
            if (process != null) process.destroy();
        }
        return "";
    }

    static void init(Context context) {
        if (started) return;
        started = true;
        Context app = context.getApplicationContext();
        new Thread(() -> {
            String suffix = slot();
            int boot = Settings.Global.getInt(app.getContentResolver(),Settings.Global.BOOT_COUNT,-1);
            String id = Recovery.identity(Build.MODEL,Build.VERSION.INCREMENTAL,suffix,boot);
            main.post(() -> {
                identity = id;
                scope = id.endsWith("_b") ? "Build + slot B" : id.endsWith("_a") ? "Build + slot A"
                        : id.isEmpty() ? "This process" : "This boot only";
                SharedPreferences p = prefs(app);
                if (Now.verified) p.edit().putString("confirmed",id).apply();
                else Now.verified = Recovery.verified(id,p.getString("confirmed",""));
                if (!Now.verified && !p.getString("confirmed","").isEmpty())
                    p.edit().remove("confirmed").putBoolean("auto",false).apply();
                if (Now.connected != null) Now.connected.restore();
                Now.publish();
            });
        },"RGB-build-check").start();
    }

    static void verify(Context context, boolean ok) {
        Now.verified = ok;
        SharedPreferences.Editor editor = prefs(context).edit();
        if (ok) {
            if (identity != null) editor.putString("confirmed",identity);
        } else {
            editor.remove("confirmed").putBoolean("auto",false);
            if (Now.connected != null) Now.connected.toggle(false);
        }
        editor.apply();
        Now.publish();
    }

    static void connected() { attempt = 0; }

    static void retry(Context context) {
        attempt = 0;
        if (Now.connected != null || !Now.granted(context)) return;
        try {
            NotificationListenerService.requestRebind(new ComponentName(context,Now.class));
        } catch (SecurityException denied) { return; }
        reconnect(context);
    }

    static void reconnect(Context context) {
        Context app = context.getApplicationContext();
        if (pending || attempt >= 3 || Now.connected != null || !Now.granted(app)) return;
        pending = true;
        main.postDelayed(() -> {
            pending = false;
            if (Now.connected != null || !Now.granted(app)) return;
            try {
                NotificationListenerService.requestRebind(new ComponentName(app,Now.class));
            } catch (SecurityException denied) { return; }
            reconnect(app);
        }, new int[]{1000,5000,20000}[attempt++]);
    }

    @Override public void onReceive(Context context, Intent intent) {
        if (Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())
                || Intent.ACTION_MY_PACKAGE_REPLACED.equals(intent.getAction())) {
            if (prefs(context).getBoolean("auto",false) && Now.granted(context)) {
                init(context);
                retry(context);
            }
        }
    }
}
