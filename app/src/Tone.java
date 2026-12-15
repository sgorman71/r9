package io.github.sgorman71.rgblab;

import android.content.SharedPreferences;

final class Tone {
    static final String[] ZONES = {"knob", "strip"};
    static final String[] CHANNELS = {"Red", "Green", "Blue"};

    static int color(SharedPreferences p, Tuning.Palette palette, int zone, boolean original) {
        String prefix = ZONES[zone];
        int role = p.getInt(prefix+"Role", zone == 0 ? 1 : 0);
        if (original) return palette.raw[role];
        int[] selected = p.getBoolean("filter",true) ? palette.filtered : palette.all;
        return adjust(p, selected[role], zone);
    }

    static int adjust(SharedPreferences p, int color, int zone) {
        String key = ZONES[zone];
        return Tuning.tune(color,p.getInt("floor",20),p.getInt("saturation",100),
                p.getInt(key+"Red",100),p.getInt(key+"Green",100),p.getInt(key+"Blue",100));
    }
}
