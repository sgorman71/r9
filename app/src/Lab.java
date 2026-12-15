package io.github.sgorman71.rgblab;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;

import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class Lab extends Activity {
    private static final int PALE = 0xff9df1d5, INK = 0xff101216, PANEL = 0xff23272f,
            MUTED = 0xffb2bac6, WHITE = 0xfff5f7fb;
    private final Lights lights = new Lights(new File("/sys/devices/platform/leds_common_module"));
    private final ExecutorService writer = Executors.newSingleThreadExecutor();
    private final Button[] zones = new Button[3];
    private final SeekBar[] sliders = new SeekBar[3];
    private final TextView[] values = new TextView[3];
    private LinearLayout root;
    private TextView status, preview;
    private EditText hex;
    private Lights.Zone target = Lights.Zone.KNOB;
    private int color = 0xff69b4;
    private boolean verified;
    private int sequence;

    private int dp(int n) {
        return Math.round(n * getResources().getDisplayMetrics().density);
    }

    private GradientDrawable shape(int fill, int radius) {
        GradientDrawable result = new GradientDrawable();
        result.setColor(fill);
        result.setCornerRadius(dp(radius));
        return result;
    }

    private LinearLayout row(int height, int top) {
        LinearLayout box = new LinearLayout(this);
        box.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, dp(height));
        params.topMargin = dp(top);
        root.addView(box, params);
        return box;
    }

    private void add(LinearLayout parent, View view, int width, int gap) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(dp(width), -1, width == 0 ? 1 : 0);
        params.leftMargin = dp(gap);
        parent.addView(view, params);
    }

    private TextView label(String text, int size, int tint) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(size);
        view.setTextColor(tint);
        view.setGravity(Gravity.CENTER_VERTICAL);
        return view;
    }

    private Button button(String name, View.OnClickListener action) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(name);
        b.setTextSize(14);
        b.setPadding(0, 0, 0, 0);
        b.setBackground(shape(PANEL, 12));
        b.setTextColor(WHITE);
        b.setOnClickListener(action);
        return b;
    }

    private void select(Lights.Zone zone) {
        target = zone;
        for (int i = 0; i < zones.length; i++) {
            boolean selected = i == zone.ordinal();
            zones[i].setSelected(selected);
            zones[i].setTextColor(selected ? INK : MUTED);
            zones[i].setBackground(shape(selected ? PALE : PANEL, 12));
        }
    }

    private void render(int rgb) {
        color = rgb;
        String code = Lights.hex(rgb);
        preview.setText("#" + code);
        preview.setBackground(shape(0xff000000 | rgb, 16));
        preview.setTextColor(Color.luminance(0xff000000 | rgb) > 0.32 ? INK : WHITE);
        hex.setText(code);
        for (int i = 0; i < 3; i++) {
            int channel = (rgb >>> (16 - 8*i)) & 255;
            sliders[i].setProgress(channel);
            values[i].setText(Integer.toString(channel));
        }
    }

    private void send(Lights.Zone zone, int command, boolean probe) {
        int request = ++sequence;
        status.setText("Sending…");
        writer.execute(() -> {
            String message = lights.write(zone, command);
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed() || request != sequence) return;
                status.setText(message);
                if (probe && message.equals("Knob sent")) {
                    new AlertDialog.Builder(this).setTitle("Is the knob pink?")
                        .setMessage("Pink confirms the RGB test. If you see Rainbow or no change, use factory presets only.")
                        .setPositiveButton("Yes, pink", (d, w) -> {
                            verified = true;
                            status.setText("RGB enabled   ·   Knob set to pink");
                        })
                        .setNegativeButton("No", (d, w) -> status.setText("RGB unconfirmed. Use factory presets."))
                        .show();
                }
            });
        });
    }

    private void apply() {
        if (!verified) {
            confirm();
            return;
        }
        send(target, Lights.rgb(color), false);
    }

    private void confirm() {
        new AlertDialog.Builder(this).setTitle("Check RGB support")
            .setMessage("The R9 reports the same build with or without the RGB patch. Test pink on the knob first. This only changes the knob. Then choose your color again.")
            .setPositiveButton("Test pink", (d,w) -> {
                select(Lights.Zone.KNOB);
                render(0xff69b4);
                send(target, Lights.rgb(color), true);
            })
            .setNegativeButton("Cancel", null).show();
    }

    private void fromHex() {
        try {
            render(Lights.parse(hex.getText().toString()));
        } catch (IllegalArgumentException bad) {
            hex.setError(bad.getMessage());
            return;
        }
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(hex.getWindowToken(), 0);
        hex.clearFocus();
        apply();
    }

    private void presets() {
        new AlertDialog.Builder(this).setTitle("Factory presets")
            .setItems(Lights.PRESETS, (d, i) -> {
                int[] sample = {0xff0000, 0xff, 0xffff, 0xff00ff, 0xffff00, 0xffffff, 0xff00, 0xff8000};
                if (i < sample.length) render(sample[i]);
                send(target, i, false);
            }).setNegativeButton("Cancel", null).show();
    }

    private void channel(int i, String name, int tint) {
        LinearLayout line = row(46, 0);
        TextView key = label(name.substring(0,1), 16, tint);
        key.setTypeface(Typeface.DEFAULT_BOLD);
        add(line, key, 18, 0);
        SeekBar slider = sliders[i] = new SeekBar(this);
        slider.setMax(255);
        slider.setContentDescription(name);
        slider.setProgressTintList(ColorStateList.valueOf(tint));
        slider.setThumbTintList(ColorStateList.valueOf(tint));
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar bar, int n, boolean user) {
                if (user) {
                    int shift = 16 - 8*i;
                    render((color & ~(255 << shift)) | (n << shift));
                }
            }
            @Override public void onStartTrackingTouch(SeekBar bar) { }
            @Override public void onStopTrackingTouch(SeekBar bar) { apply(); }
        });
        add(line, slider, 0, 0);
        values[i] = label("", 15, WHITE);
        values[i].setTypeface(Typeface.MONOSPACE);
        values[i].setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        add(line, values[i], 34, 0);
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        ScrollView scroll = new ScrollView(this);
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(17), dp(8), dp(17), dp(16));
        root.setFocusableInTouchMode(true);
        scroll.addView(root);
        setContentView(scroll);
        LinearLayout head = row(46, 0);
        TextView title = label("RGB Lab", 25, WHITE);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        add(head, title, 0, 0);
        TextView version = label("R9  ·  0.1", 12, PALE);
        version.setTypeface(Typeface.MONOSPACE);
        version.setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        add(head, version, 104, 0);
        if (!"FiiO R9".equals(Build.MODEL) ||
                !("eng.FiiO.20260625.025021".equals(Build.VERSION.INCREMENTAL)
                || "eng.FiiO.20241105.121144".equals(Build.VERSION.INCREMENTAL))) {
            root.addView(label("Unsupported device or build. No writes enabled.", 16, MUTED));
            return;
        }
        LinearLayout controls = row(46, 6);
        String[] names = {"Knob", "Strip", "Both"};
        for (Lights.Zone zone : Lights.Zone.values()) {
            int i = zone.ordinal();
            zones[i] = button(names[i], v -> select(zone));
            add(controls, zones[i], 0, i == 0 ? 0 : 6);
        }
        select(target);
        preview = label("", 23, INK);
        preview.setGravity(Gravity.CENTER);
        preview.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        add(row(76, 12), preview, 0, 0);
        LinearLayout colors = row(42, 9);
        int[] swatches = {0xff69b4, 0xff7f50, 0xbfff00, 0x40e0d0, 0x599aff, 0xb57edc};
        String[] labels = {"Hot pink", "Coral", "Lime", "Turquoise", "Sky blue", "Lavender"};
        for (int i = 0; i < swatches.length; i++) {
            int rgb = swatches[i];
            Button swatch = button("", v -> { render(rgb); apply(); });
            swatch.setContentDescription(labels[i]);
            swatch.setBackground(shape(0xff000000 | rgb, 21));
            add(colors, swatch, 0, i == 0 ? 0 : 7);
        }
        channel(0, "Red", 0xffff8395);
        channel(1, "Green", 0xff8be6ad);
        channel(2, "Blue", 0xff84b5ff);
        LinearLayout entry = row(48, 6);
        add(entry, label("#", 18, MUTED), 18, 0);
        hex = new EditText(this);
        hex.setContentDescription("RGB hex");
        hex.setSingleLine();
        hex.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        hex.setTypeface(Typeface.MONOSPACE);
        hex.setTextSize(17);
        hex.setImeOptions(EditorInfo.IME_ACTION_DONE);
        hex.setOnEditorActionListener((v, action, event) -> {
            if (action != EditorInfo.IME_ACTION_DONE) return false;
            fromHex();
            return true;
        });
        add(entry, hex, 0, 0);
        Button apply = button("Apply", v -> fromHex());
        apply.setBackground(shape(PALE, 12));
        apply.setTextColor(INK);
        add(entry, apply, 94, 8);
        LinearLayout tools = row(46, 10);
        add(tools, button("Factory presets", v -> presets()), 0, 0);
        add(tools, button("Diagnostics", v -> new AlertDialog.Builder(this)
                .setTitle("Light access").setMessage(lights.diagnostics() + "\n\n" + Build.MODEL
                    + "   ·   Android " + Build.VERSION.RELEASE + "\n" + Build.VERSION.INCREMENTAL
                    + "\n\n" + (verified ? "Pink confirmed." : "RGB unconfirmed.")
                    + " Sent means the driver accepted a write. The LEDs have no color readback.")
                .setPositiveButton("Close", null)
                .setNeutralButton("Test pink", (d,w) -> confirm()).show()), 0, 8);
        status = label("Tap Apply to check RGB support", 13, MUTED);
        status.setPadding(0, dp(10), 0, 0);
        root.addView(status);
        render(color);
    }

    @Override protected void onDestroy() {
        writer.shutdown();
        super.onDestroy();
    }
}
