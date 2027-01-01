package com.android.systemui.volume;

import android.content.Context;
import android.database.ContentObserver;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.util.AttributeSet;
import android.view.View;
import android.widget.PopupMenu;
import android.widget.TextView;

/** Music row only. The selector owns the route. A gain selection never raises volume. */
public final class R9Level extends TextView {
    private static final String MODE = "r9_local_output";
    private static final String[] OUTPUTS = {"PO+PRE", "PRE", "LO", "PO"};
    private static final String[] GAINS = {"Low", "Medium", "High", "Super High", "Ultra High"};
    private static final String[] SHORT = {"Low", "Med", "High", "SH", "UH"};
    private static final String[] KEYS = {
        "output_mode_po_pre_gain", "output_mod_pre_gain", null, "output_mode_po_gain"
    };
    private final ContentObserver observer = new ContentObserver(new Handler(Looper.getMainLooper())) {
        @Override public void onChange(boolean selfChange) { refresh(); }
    };
    private int index = -1;
    private PopupMenu menu;

    public R9Level(Context context, AttributeSet attrs) {
        super(context, attrs);
        setOnClickListener(v -> choose());
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        getContext().getContentResolver().registerContentObserver(
                Settings.Secure.getUriFor(MODE), false, observer);
        refresh();
    }

    @Override protected void onDetachedFromWindow() {
        getContext().getContentResolver().unregisterContentObserver(observer);
        closeMenu();
        super.onDetachedFromWindow();
    }

    void update(int value) {
        if (index == value) return;
        index = value;
        refresh();
    }

    private void closeMenu() {
        if (menu != null) menu.dismiss();
        menu = null;
    }

    private int mode() {
        return Settings.Secure.getInt(getContext().getContentResolver(), MODE, -1);
    }

    private void refresh() {
        closeMenu();
        int output = mode();
        boolean visible = index >= 0 && index <= 120 && output >= 0 && output < OUTPUTS.length;
        setVisibility(visible ? View.VISIBLE : View.GONE);
        if (!visible) return;
        setEnabled(output != 2 && index == 0);
        if (output == 2) {
            setContentDescription("Fixed line output");
            setText("LO\nFixed");
            return;
        }
        int gain = Settings.Secure.getInt(getContext().getContentResolver(), KEYS[output], 0);
        String label = gain >= 0 && gain < GAINS.length ? GAINS[gain] : "?";
        String compact = gain >= 0 && gain < SHORT.length ? SHORT[gain] : "?";
        setText((output == 0 ? "PO+P" : OUTPUTS[output]) + "\n" + index + "\n" + compact + (index == 0 ? " ▾" : ""));
        setContentDescription(OUTPUTS[output] + ", volume " + index + " of 120, "
                + label + " gain. Change gain at zero volume.");
    }

    private void choose() {
        int output = mode();
        if (index != 0 || output < 0 || output >= KEYS.length || KEYS[output] == null) return;
        closeMenu();
        menu = new PopupMenu(getContext(), this);
        for (int i = 0; i < GAINS.length; i++) menu.getMenu().add(0, i, i, GAINS[i]);
        menu.setOnMenuItemClickListener(item -> {
            if (index != 0 || output != mode() || !isAttachedToWindow()) return false;
            Settings.Secure.putInt(getContext().getContentResolver(), KEYS[output], item.getItemId());
            refresh();
            return true;
        });
        menu.show();
    }
}
