package io.github.sgorman71.r9settings;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Bundle;
import android.provider.Settings;
import android.widget.Toast;

public final class Shortcut extends Activity {
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        try {
            startActivity(new Intent(Settings.ACTION_SETTINGS)
                    .setPackage("com.android.settings")
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } catch (ActivityNotFoundException | SecurityException unavailable) {
            Toast.makeText(this, "Android Settings is unavailable", Toast.LENGTH_LONG).show();
        } finally {
            finish();
        }
    }
}
