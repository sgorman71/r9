package io.github.sgorman71.rgblab;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.ColorSpace;
import android.graphics.ImageDecoder;
import android.net.Uri;
import android.widget.ImageView;
import java.io.IOException;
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


import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class Lab extends Activity {
    private static final int PALE = 0xff9df1d5, INK = 0xff101216, PANEL = 0xff23272f,
            MUTED = 0xffb2bac6, WHITE = 0xfff5f7fb;
    private final Lights lights = Now.lights;
    private final ExecutorService images = Executors.newSingleThreadExecutor();
    private final Output output = Now.output;
    private final Button[] tabs = new Button[3], pairButtons = new Button[2], sampleButtons = new Button[3];
    private final ScrollView[] pages = new ScrollView[3];
    private final int[] pair = {0xff69b4,0x40e0d0};
    private final String[] sampleNames = {"Dominant","Vibrant","Opposite"};
    private int[] palette;
    private SharedPreferences prefs;
    private Wheel wheel;
    private Button stop, fadeButton, pairApply;
    private TextView levelText, testPreview;
    private SeekBar valueBar;
    private ImageView cover;
    private int fade, loadId;
    private float hue, saturation, brightness;
    private final Button[] zones = new Button[3];
    private final SeekBar[] sliders = new SeekBar[3];
    private final TextView[] values = new TextView[3];
    private LinearLayout root;
    private TextView status, preview;
    private EditText hex;
    private Lights.Zone target = Lights.Zone.KNOB;
    private int color = 0xff69b4;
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
        halt();
        target = zone;
        prefs.edit().putString("zone",zone.name()).apply();
        pairApply.setText(zone == Lights.Zone.BOTH ? "Apply pair" : zone == Lights.Zone.KNOB ? "Apply knob" : "Apply strip");
        for (int i = 0; i < zones.length; i++) {
            boolean selected = i == zone.ordinal();
            zones[i].setSelected(selected);
            zones[i].setTextColor(selected ? INK : MUTED);
            zones[i].setBackground(shape(selected ? PALE : PANEL, 12));
        }
    }

    private void render(int rgb) {
        color = rgb;
        float[] hsv = Colors.hsv(rgb);
        hue = hsv[0];
        saturation = hsv[1];
        brightness = hsv[2];
        wheel.set(hue,saturation,brightness);
        valueBar.setProgress(Math.round(brightness*255));
        levelText.setText(Math.round(brightness*100)+"%");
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

    private boolean sending;

    private void footer(boolean busy) {
        sending = busy;
        stop.setText(busy ? "Stop" : Now.verified ? "Ready" : "Verify");
        stop.setEnabled(busy || !Now.verified);
        stop.setTextColor(busy ? 0xffff949a : Now.verified ? MUTED : PALE);
    }

    private void halt() {
        sequence++;
        if (sending) output.stop();
        if (stop != null && sending) {
            footer(false);
            status.setText("Stopped");
        }
    }

    private void send(Lights.Zone zone, int left, int right, int ms, int test, boolean probe) {
        if (Now.connected != null) Now.connected.manual();
        int request = ++sequence;
        footer(true);
        status.setText(test >= 0 ? Colors.TESTS[test] : "Sending…");
        output.start(zone, left, right, ms, test, (message, rgb, done) -> runOnUiThread(() -> {
            if (isFinishing() || isDestroyed() || request != sequence) return;
            if (test >= 0 && rgb >= 0) {
                render(rgb);
                testPreview.setBackground(shape(0xff000000 | rgb, 12));
                testPreview.setTextColor(contrast(rgb));
                testPreview.setText("#" + Lights.hex(rgb));
            }
            if (!done) return;
            footer(false);
            status.setText(message);
            if (probe && message.equals("Knob sent")) {
                new AlertDialog.Builder(this).setTitle("Is the knob pink?")
                    .setMessage("Confirm only if pink. This remembers the build and slot. Clear verification in Settings before replacing the kernel.")
                    .setPositiveButton("Yes, pink", (d,w) -> {
                        Startup.verify(this,true);
                        footer(false);
                        status.setText("RGB enabled · Knob pink");
                    }).setNegativeButton("No", (d,w) -> { Startup.verify(this,false); status.setText("Use factory presets"); }).show();
            }
        }));
    }

    private int contrast(int rgb) {
        return Color.luminance(0xff000000 | rgb) > .32 ? INK : WHITE;
    }

    private void apply() {
        if (!Now.verified) { confirm(); return; }
        send(target, Lights.rgb(color), Lights.rgb(color), fade, -1, false);
    }

    private void live(boolean released) {
        if (Now.verified) send(target, Lights.rgb(color), Lights.rgb(color), 0, -1, false);
        else if (released) confirm();
    }

    private void updateWheel(float h, float s, float v, boolean released) {
        render(Colors.hsv(h,s,v));
        hue = h;
        saturation = s;
        brightness = v;
        wheel.set(h,s,v);
        live(released);
    }

    private void confirm() {
        halt();
        new AlertDialog.Builder(this).setTitle("Check RGB support")
            .setMessage("Test pink on the knob before using custom colors. This changes only the knob. Your zone and preview stay selected.")
            .setPositiveButton("Test pink", (d,w) ->
                send(Lights.Zone.KNOB, Lights.rgb(0xff69b4), 0, 0, -1, true))
            .setNegativeButton("Cancel", null).show();
    }

    private void fadeDialog() {
        halt();
        final SeekBar bar = new SeekBar(this);
        bar.setMax(50);
        bar.setProgress(fade / 100);
        TextView time = label("",16,PALE);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(20),dp(10),dp(20),dp(10));
        panel.addView(time);
        panel.addView(bar);
        time.setText(fadeName(fade));
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar b,int n,boolean user) { time.setText(fadeName(n*100)); }
            public void onStartTrackingTouch(SeekBar b) { }
            public void onStopTrackingTouch(SeekBar b) { }
        });
        new AlertDialog.Builder(this).setTitle("Transition · 0 to 5 s").setView(panel)
            .setPositiveButton("Save", (d,w) -> setFade(bar.getProgress()*100))
            .setNegativeButton("Cancel", null).show();
    }

    private String fadeName(int n) { return n == 0 ? "Instant" : "Fade " + n/1000 + "." + (n/100)%10 + " s"; }

    private void setFade(int n) {
        fade = n;
        fadeButton.setText(fadeName(n));
        prefs.edit().putInt("fade",n).apply();
    }

    private void save(String entry) {
        prefs.edit().putString("favorites",Colors.save(prefs.getString("favorites",""),entry)).apply();
        status.setText("Saved · " + entry);
    }

    private void favorites() {
        String items = prefs.getString("favorites","");
        if (items.isEmpty()) { status.setText("Save a color or pair first"); return; }
        String[] entries = items.split(",");
        new AlertDialog.Builder(this).setTitle("Saved colors & pairs")
            .setItems(entries,(d,i) -> {
                String[] parts = entries[i].split("/");
                if (parts.length == 1) {
                    showTab(0);
                    render(Lights.parse(parts[0]));
                    status.setText("Preview · Tap Apply");
                } else {
                    pair[0] = Lights.parse(parts[0]);
                    pair[1] = Lights.parse(parts[1]);
                    refreshPair();
                    showTab(1);
                    localMode(true);
                    status.setText("Preview · " + pairApply.getText());
                }
            }).setNegativeButton("Close",null).show();
    }

    private void showTab(int index) {
        halt();
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(root.getWindowToken(),0);
        for (int i=0; i<tabs.length; i++) {
            tabs[i].setTextColor(i==index ? PALE : MUTED);
            tabs[i].setBackground(shape(i==index ? 0xff203b36 : INK,10));
            tabs[i].setSelected(i==index);
            pages[i].setVisibility(i==index ? View.VISIBLE : View.GONE);
        }
    }

    private void refreshPair() {
        for (int i=0;i<2;i++) {
            pairButtons[i].setText((i==0 ? "Knob" : "Strip") + "\n#" + Lights.hex(pair[i]));
            pairButtons[i].setTextColor(contrast(pair[i]));
            pairButtons[i].setBackground(shape(0xff000000 | pair[i],12));
        }
    }

    private void assign(int i) {
        String[] items = {"Dominant", "Vibrant", "Complement", "Colors preview", "Other zone"};
        new AlertDialog.Builder(this).setTitle(i==0 ? "Knob color" : "Strip color")
            .setItems(items,(d,j) -> {
                if (j<3 && palette==null) { status.setText("Choose artwork first"); return; }
                pair[i] = j<3 ? palette[j] : j==3 ? color : pair[1-i];
                refreshPair();
            }).show();
    }

    private void applyPair() {
        if (!Now.verified) { confirm(); return; }
        send(target, Lights.rgb(pair[0]), Lights.rgb(pair[1]), fade, -1, false);
    }

    @SuppressWarnings("deprecation")
    private void pickImage() {
        Intent pick = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType("image/*").putExtra(Intent.EXTRA_LOCAL_ONLY, true);
        try { startActivityForResult(pick, 42); }
        catch (ActivityNotFoundException e) { status.setText("No document picker installed"); }
    }

    @SuppressWarnings("deprecation")
    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request,result,data);
        if (request != 42 || result != RESULT_OK || data == null || data.getData() == null || cover == null) return;
        Uri uri = data.getData();
        if (!"content".equals(uri.getScheme())) { status.setText("Choose a local image"); return; }
        int ticket = ++loadId;
        status.setText("Reading artwork…");
        images.execute(() -> {
            try {
                Bitmap bitmap = ImageDecoder.decodeBitmap(ImageDecoder.createSource(getContentResolver(),uri),
                    (decoder, info, source) -> {
                        int w = info.getSize().getWidth(), h = info.getSize().getHeight();
                        double scale = Math.min(1,320.0/Math.max(w,h));
                        decoder.setTargetSize(Math.max(1,(int)(w*scale)),Math.max(1,(int)(h*scale)));
                        decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
                        decoder.setTargetColorSpace(ColorSpace.get(ColorSpace.Named.SRGB));
                    });
                int width = bitmap.getWidth(), height = bitmap.getHeight();
                int[] pixels = new int[width*height];
                bitmap.getPixels(pixels,0,width,0,0,width,height);
                int[] samples = Colors.palette(pixels);
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed() || ticket != loadId) return;
                    cover.setImageBitmap(bitmap);
                    ((View)cover.getParent()).setVisibility(View.VISIBLE);
                    palette = samples;
                    pair[0] = samples[0];
                    pair[1] = samples[1] == samples[0] ? samples[2] : samples[1];
                    refreshPair();
                    for (int i=0;i<3;i++) {
                        sampleButtons[i].setBackground(shape(0xff000000 | samples[i],10));
                        sampleButtons[i].setTextColor(contrast(samples[i]));
                        sampleButtons[i].setText(sampleNames[i]+"\n"+Lights.hex(samples[i]));
                    }
                    status.setText("Preview ready · No writes");
                });
            } catch (IOException | RuntimeException e) {
                runOnUiThread(() -> {
                    if (ticket == loadId && !isDestroyed()) status.setText("Could not read artwork");
                });
            }
        });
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
        halt();
        new AlertDialog.Builder(this).setTitle("Factory presets")
            .setItems(Lights.PRESETS, (d, i) -> {
                int[] sample = Colors.FACTORY;
                if (i < sample.length) render(sample[i]);
                send(target, i, i, 0, -1, false);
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
                    live(false);
                }
            }
            @Override public void onStartTrackingTouch(SeekBar bar) { }
            @Override public void onStopTrackingTouch(SeekBar bar) { live(true); }
        });
        add(line, slider, 0, 0);
        values[i] = label("", 15, WHITE);
        values[i].setTypeface(Typeface.MONOSPACE);
        values[i].setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        add(line, values[i], 34, 0);
    }

    private LinearLayout livePanel;
    private TextView track, detail, playerName, liveStatus;
    private ImageView liveCover;
    private Button access, automatic, liveApply;
    private final Button[] roles = new Button[2];
    private final String[] roleKeys = {"knobRole","stripRole"};
    private final Now.Observer observer = this::updateLive;

    private void accessSettings() {
        new AlertDialog.Builder(this).setTitle("Notification access")
            .setMessage("Android grants broad notification access. RGB Lab uses the playing media session and its matching media notification for artwork. No history is saved. Enable RGB Lab in Settings, then come back.")
            .setPositiveButton("Open settings", (d,w) -> {
                try { startActivity(new Intent(android.provider.Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)); }
                catch (ActivityNotFoundException e) { status.setText("Open notification access in Settings"); }
            }).setNegativeButton("Cancel",null).show();
    }

    private Button comparison;
    private TextView health;
    private TextView report;

    private String serviceState() {
        if (!Now.granted(this)) return "Access off";
        if (Now.connected == null) return "Disconnected";
        if (!Now.verified) return "Verify RGB";
        if (!Now.connected.automatic) return "Auto off";
        return Now.connected.player.isEmpty() ? "Listening" : "Monitoring";
    }

    private String healthReport() {
        boolean exempt = getSystemService(android.os.PowerManager.class)
                .isIgnoringBatteryOptimizations(getPackageName());
        String protection = Monitor.running ? "Active" : Monitor.blocked ? "Restricted by Android"
                : prefs.getBoolean("protect",false) ? "Waiting for Auto" : "Off";
        return serviceState() + "   ·   " + Startup.scope
                + "\nBattery optimization: " + (exempt ? "Exempt" : "Standard")
                + "\nForeground service: " + protection
                + "\nAuto preference: " + (prefs.getBoolean("auto",false) ? "On" : "Off");
    }

    private void section(LinearLayout parent, String title) {
        TextView line = label(title,16,PALE);
        line.setTypeface(Typeface.DEFAULT_BOLD);
        line.setPadding(0,dp(18),0,dp(6));
        parent.addView(line);
    }

    private void toggleSetting(LinearLayout parent, String name, String key, boolean initial) {
        android.widget.CheckBox check = new android.widget.CheckBox(this);
        check.setText(name);
        check.setTextSize(14);
        check.setMinHeight(dp(46));
        check.setChecked(prefs.getBoolean(key,initial));
        check.setOnCheckedChangeListener((v,on) -> {
            prefs.edit().putBoolean(key,on).apply();
            if ("protect".equals(key)) Monitor.sync(this);
            updateLive();
        });
        parent.addView(check);
    }

    private void percent(LinearLayout parent, String name, String key, int initial, int max) {
        TextView line = label("",14,WHITE);
        line.setText(name + "   " + prefs.getInt(key,initial) + "%");
        parent.addView(line);
        SeekBar bar = new SeekBar(this);
        bar.setContentDescription(name);
        bar.setMax(max);
        bar.setProgress(prefs.getInt(key,initial));
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar b,int n,boolean user) {
                if (!user) return;
                line.setText(name + "   " + n + "%");
                prefs.edit().putInt(key,n).apply();
                updateLive();
            }
            public void onStartTrackingTouch(SeekBar b) { }
            public void onStopTrackingTouch(SeekBar b) { }
        });
        parent.addView(bar,new LinearLayout.LayoutParams(-1,dp(42)));
    }

    private void settingButton(LinearLayout parent, String name, View.OnClickListener click) {
        LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(-1,dp(44));
        size.topMargin = dp(6);
        parent.addView(button(name,click),size);
    }

    private void idleChanged() {
        if (Now.connected != null) Now.connected.idleChanged();
        updateLive();
    }

    private void idleSwatch(Button swatch, int rgb) {
        swatch.setText("Solid  #" + Lights.hex(rgb));
        swatch.setBackground(shape(0xff000000 | rgb,12));
        swatch.setTextColor(contrast(rgb));
    }

    private void idleColorPicker(int zone, Button swatch) {
        ColorChoice choice = new ColorChoice(Now.idleSettings(prefs,zone).color);
        ScrollView scroll = new ScrollView(this);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(16),dp(8),dp(16),dp(8));
        panel.setFocusableInTouchMode(true);
        scroll.addView(panel);
        TextView sample = label("",16,WHITE);
        sample.setGravity(Gravity.CENTER);
        panel.addView(sample,new LinearLayout.LayoutParams(-1,dp(48)));
        TextView level = label("",14,WHITE);
        SeekBar bar = new SeekBar(this);
        bar.setMax(255);
        bar.setContentDescription("Idle color value");
        EditText field = new EditText(this);
        field.setSingleLine();
        field.setSelectAllOnFocus(true);
        field.setHint("RRGGBB");
        field.setContentDescription("Idle color hex, six digits");
        field.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        class Preview {
            boolean updating;
            final Wheel disc = new Wheel(Lab.this,(h,s,released) -> {
                choice.wheel(h,s);
                render(true);
            });
            void render(boolean updateHex) {
                int rgb = choice.color();
                sample.setText("#" + Lights.hex(rgb));
                sample.setBackground(shape(0xff000000 | rgb,12));
                sample.setTextColor(contrast(rgb));
                disc.set(choice.hue(),choice.saturation(),choice.brightness());
                bar.setProgress(Math.round(choice.brightness()*255));
                level.setText("Color value   " + Math.round(choice.brightness()*100) + "%");
                if (updateHex) {
                    updating = true;
                    field.setText(Lights.hex(rgb));
                    field.setError(null);
                    updating = false;
                }
            }
        }
        Preview preview = new Preview();
        preview.disc.setContentDescription("Idle hue and saturation wheel. Drag or enter a hex color below.");
        panel.addView(preview.disc,new LinearLayout.LayoutParams(-1,dp(180)));
        panel.addView(level);
        panel.addView(bar,new LinearLayout.LayoutParams(-1,dp(42)));
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar b,int n,boolean user) {
                if (user) { choice.level(n); preview.render(true); }
            }
            public void onStartTrackingTouch(SeekBar b) { }
            public void onStopTrackingTouch(SeekBar b) { }
        });
        for (int row=0;row<2;row++) {
            LinearLayout presets = new LinearLayout(this);
            LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(-1,dp(44));
            size.topMargin = dp(6);
            panel.addView(presets,size);
            for (int column=0;column<4;column++) {
                int index = row*4+column;
                int rgb = Colors.FACTORY[index];
                Button preset = button("",v -> { choice.select(rgb); preview.render(true); });
                preset.setContentDescription("Idle preset: " + Lights.PRESETS[index]);
                preset.setBackground(shape(0xff000000 | rgb,12));
                add(presets,preset,0,column == 0 ? 0 : 6);
            }
        }
        panel.addView(label("Hex color",14,WHITE));
        panel.addView(field);
        field.addTextChangedListener(new android.text.TextWatcher() {
            public void beforeTextChanged(CharSequence text,int start,int count,int after) { }
            public void onTextChanged(CharSequence text,int start,int before,int count) {
                if (preview.updating) return;
                try {
                    choice.hex(text.toString());
                    field.setError(null);
                    preview.render(false);
                } catch (IllegalArgumentException incomplete) {
                    // Keep the last valid preview while the user finishes typing.
                }
            }
            public void afterTextChanged(android.text.Editable text) { }
        });
        preview.render(true);
        panel.requestFocus();
        AlertDialog dialog = new AlertDialog.Builder(this)
            .setTitle(zone == 0 ? "Volume knob idle color" : "Strip idle color")
            .setView(scroll).setPositiveButton("Apply",null).setNegativeButton("Cancel",null).create();
        dialog.show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            try {
                int rgb = Lights.parse(field.getText().toString());
                prefs.edit().putInt("idle" + zone + "Color",rgb).apply();
                idleSwatch(swatch,rgb);
                idleChanged();
                dialog.dismiss();
            } catch (IllegalArgumentException invalid) {
                field.setError("Use six hex digits");
                field.requestFocus();
            }
        });
    }

    private void idleControls(LinearLayout panel, int zone) {
        String key = "idle" + zone;
        section(panel,zone == 0 ? "Idle · Volume knob" : "Idle · Strip");
        android.widget.CheckBox enabled = new android.widget.CheckBox(this);
        enabled.setText("Enable idle for this light");
        enabled.setMinHeight(dp(46));
        enabled.setChecked(prefs.getBoolean(key + "Enabled",false));
        enabled.setOnCheckedChangeListener((v,on) -> {
            prefs.edit().putBoolean(key + "Enabled",on).apply();
            idleChanged();
        });
        panel.addView(enabled);
        Button swatch = button("",v -> idleColorPicker(zone,(Button)v));
        idleSwatch(swatch,Now.idleSettings(prefs,zone).color);
        LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(-1,dp(48));
        size.topMargin = dp(6);
        panel.addView(swatch,size);

        int saved = Now.idleSettings(prefs,zone).percent;
        TextView level = label(idleLevel(saved),14,MUTED);
        panel.addView(level);
        SeekBar dim = new SeekBar(this);
        dim.setContentDescription(zone == 0 ? "Idle knob brightness" : "Idle strip brightness");
        dim.setMin(1);
        dim.setMax(100);
        dim.setProgress(saved);
        dim.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            private boolean dragging;
            private void save(int value) {
                if (value == Now.idleSettings(prefs,zone).percent) return;
                prefs.edit().putInt(key + "Percent",value).apply();
                idleChanged();
            }
            public void onProgressChanged(SeekBar bar,int value,boolean user) {
                level.setText(idleLevel(value));
                if (user && !dragging) save(value);
            }
            public void onStartTrackingTouch(SeekBar bar) { dragging = true; }
            public void onStopTrackingTouch(SeekBar bar) {
                dragging = false;
                save(bar.getProgress());
            }
        });
        panel.addView(dim);
    }

    private static String idleLevel(int percent) {
        return "Idle brightness   " + percent + "% of playback";
    }

    private void settings() {
        halt();
        ScrollView scroll = new ScrollView(this);
        LinearLayout panel = new LinearLayout(this);
        panel.setPadding(dp(16),0,dp(16),dp(12));
        panel.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(panel);
        section(panel,"Playback health");
        report = label(healthReport(),13,MUTED);
        panel.addView(report);
        toggleSetting(panel,"Foreground monitoring","protect",false);
        panel.addView(label("Optional ongoing notification while Auto is on. Android may still stop the app.",13,MUTED));
        settingButton(panel,"Battery optimization",v -> {
            try {
                startActivity(new Intent(android.provider.Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS));
            } catch (ActivityNotFoundException e) {
                startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.parse("package:" + getPackageName())));
            }
        });
        settingButton(panel,"Reconnect listener",v -> {
            if (!Now.granted(this)) accessSettings();
            else if (Now.connected == null) Startup.retry(this);
            else report.setText(healthReport()+"\nAlready connected");
        });
        section(panel,"Idle Mode");
        panel.addView(label("With Auto on, idle starts when music pauses or stops. Music resumes artwork control. Manual output holds until playback changes or you edit idle settings.",13,MUTED));
        for (int zone=0;zone<2;zone++) idleControls(panel,zone);
        section(panel,"Now Playing colors");
        panel.addView(label("Applies on the next cover or Apply now. Original bypasses tuning. Manual controls stay exact.",13,MUTED));
        toggleSetting(panel,"Reduce black, white & gray","filter",true);
        percent(panel,"Minimum level","floor",20,100);
        percent(panel,"Saturation","saturation",100,200);
        section(panel,"Missing artwork");
        toggleSetting(panel,"Fallback after 2 seconds","fallback",false);
        panel.addView(label("Off keeps the last light. On uses a saved color only during playback.",13,MUTED));
        int old = prefs.getInt("fallbackColor",0xff8000);
        settingButton(panel,"Fallback  #" + Lights.hex(old),v -> {
            EditText field = new EditText(this);
            field.setText(Lights.hex(prefs.getInt("fallbackColor",0xff8000)));
            field.setSingleLine();
            field.setSelectAllOnFocus(true);
            new AlertDialog.Builder(this).setTitle("Fallback hex").setView(field)
                .setPositiveButton("Save",(d,w) -> {
                    try {
                        int rgb = Lights.parse(field.getText().toString());
                        prefs.edit().putInt("fallbackColor",rgb).apply();
                        ((Button)v).setText("Fallback  #" + Lights.hex(rgb));
                    } catch (IllegalArgumentException bad) {
                        android.widget.Toast.makeText(this,"Use six hex digits",android.widget.Toast.LENGTH_SHORT).show();
                    }
                }).setNegativeButton("Cancel",null).show();
        });
        for (int zone=0;zone<2;zone++) {
            section(panel,zone == 0 ? "Knob calibration" : "Strip calibration");
            for (String channel : Tone.CHANNELS)
                percent(panel,channel,Tone.ZONES[zone]+channel,100,150);
        }
        section(panel,"Firmware verification");
        panel.addView(label("Clear before replacing a kernel on this slot. A same-build replacement cannot be detected.",13,MUTED));
        settingButton(panel,"Forget verification & stop Auto",v -> {
            Startup.verify(this,false);
            footer(false);
            status.setText("Verify RGB to begin");
        });
        new AlertDialog.Builder(this).setTitle("Settings  ·  0.5.0").setView(scroll)
                .setPositiveButton("Done",null).setOnDismissListener(d -> {
                    report = null;
                    updateLive();
                }).show();
    }

    private void nowPage() {
        livePanel = root;
        access = button("Enable notification access", v -> accessSettings());
        root.addView(access,new LinearLayout.LayoutParams(-1,dp(48)));
        LinearLayout monitorRow = row(38,3);
        health = label("",12,PALE);
        add(monitorRow,health,0,0);
        comparison = button("Enhanced",v -> {
            prefs.edit().putBoolean("raw",!prefs.getBoolean("raw",false)).apply();
            updateLive();
            status.setText("Preview · Tap Apply now");
        });
        comparison.setTextSize(12);
        add(monitorRow,comparison,92,4);
        playerName = label("",13,MUTED);
        playerName.setMaxLines(1);
        add(row(32,0),playerName,0,0);
        liveCover = new ImageView(this);
        liveCover.setContentDescription("Current cover");
        liveCover.setScaleType(ImageView.ScaleType.FIT_CENTER);
        liveCover.setBackground(shape(PANEL,14));
        add(row(125,0),liveCover,0,0);
        track = label("",17,WHITE);
        track.setTypeface(Typeface.DEFAULT_BOLD);
        detail = label("",13,MUTED);
        for (TextView t : new TextView[]{track,detail}) {
            t.setSingleLine(true);
            t.setEllipsize(android.text.TextUtils.TruncateAt.END);
        }
        add(row(26,5),track,0,0);
        add(row(22,0),detail,0,0);
        LinearLayout mapping = row(54,6);
        for (int i=0;i<2;i++) {
            int index=i;
            roles[i] = button("", v -> new AlertDialog.Builder(this)
                .setTitle(index == 0 ? "Knob palette" : "Strip palette")
                .setItems(Tuning.ROLES, (d,j) -> {
                    prefs.edit().putInt(roleKeys[index],j).apply();
                    updateLive();
                    status.setText("Apply now or wait for a track");
                }).setNegativeButton("Cancel",null).show());
            roles[i].setTextSize(13);
            add(mapping,roles[i],0,i*6);
        }
        LinearLayout actions = row(45,7);
        automatic = button("Auto off", v -> {
            Now n = Now.connected;
            if (n == null) { accessSettings(); return; }
            if (!Now.verified && !n.automatic) { confirm(); return; }
            if (!n.automatic) halt();
            n.toggle(!n.automatic);
            status.setText(n.automatic ? "Following playback" : "Auto off");
        });
        liveApply = button("Apply now", v -> {
            Now n = Now.connected;
            if (n == null || n.palette == null) return;
            if (!Now.verified) { confirm(); return; }
            boolean raw = prefs.getBoolean("raw",false);
            send(target,Lights.rgb(Tone.color(prefs,n.palette,0,raw)),
                    Lights.rgb(Tone.color(prefs,n.palette,1,raw)),fade,-1,false);
        });
        add(actions,automatic,0,0);
        add(actions,liveApply,0,6);
        liveStatus = label("",12,MUTED);
        root.addView(liveStatus);
    }

    private int role(int i) { return prefs.getInt(roleKeys[i], i==0 ? 1 : 0); }

    private void updateLive() {
        if (livePanel == null) return;
        Now n = Now.connected;
        boolean enabled = Now.granted(this);
        if (!enabled) n = null;
        boolean playing = n != null && !n.player.isEmpty();
        boolean ready = playing && n.palette != null;
        boolean on = n != null && n.automatic;
        if (!sending) {
            footer(false);
            if (Now.verified && "Verify RGB to begin".contentEquals(status.getText()))
                status.setText(on ? "Following playback" : "RGB enabled");
        }
        if (report != null) report.setText(healthReport());
        health.setText("●  " + serviceState());
        comparison.setText(prefs.getBoolean("raw",false) ? "Original" : "Enhanced");
        access.setVisibility(n == null ? View.VISIBLE : View.GONE);
        access.setText(enabled ? "Reconnect in Settings" : "Enable notification access");
        String name = "";
        if (playing) {
            name = n.player;
            try { name = getPackageManager().getApplicationLabel(
                    getPackageManager().getApplicationInfo(name,0)).toString(); }
            catch (android.content.pm.PackageManager.NameNotFoundException ignored) { }
        }
        playerName.setText(playing ? name + "   /   " + n.source : "NOW PLAYING");
        liveCover.setImageBitmap(ready ? n.image : null);
        ((View)liveCover.getParent()).setVisibility(ready ? View.VISIBLE : View.GONE);
        track.setText(!playing ? "No active player" : n.title.isEmpty() ? "Playing" : n.title);
        detail.setText(playing ? n.artist + (n.album.isEmpty() ? "" : "  ·  " + n.album) :
                n == null ? "Allow access to see cover art" : "Start music in a player");
        for (int i=0;i<2;i++) {
            int k = role(i);
            int c = ready ? Tone.color(prefs,n.palette,i,prefs.getBoolean("raw",false)) : 0;
            roles[i].setText((i==0 ? "Knob · " : "Strip · ") + Tuning.ROLES[k]
                    + (ready ? "\n#" + Lights.hex(c) : ""));
            roles[i].setBackground(shape(ready ? 0xff000000 | c : PANEL,12));
            roles[i].setTextColor(ready ? contrast(c) : WHITE);
        }
        automatic.setText(on ? "Auto on" : "Auto off");
        automatic.setTextColor(on ? INK : WHITE);
        automatic.setBackground(shape(on ? PALE : PANEL,12));
        liveApply.setEnabled(ready);
        liveApply.setTextColor(ready ? WHITE : MUTED);
        liveStatus.setText(on && !n.result.isEmpty() ? n.result : "Tap a zone color to change its palette");
        if (n != null && n.writing && sending) {
            sequence++;
            footer(false);
            status.setText("Following playback");
        }
    }

    @Override protected void onResume() {
        super.onResume();
        if (livePanel == null) return;
        Now.observer = observer;
        if (Now.connected == null) Startup.reconnect(this);
        else Monitor.sync(this);
        updateLive();
    }

    @Override protected void onStop() {
        if (Now.observer == observer) Now.observer = null;
        if (liveCover != null) {
            liveCover.setImageDrawable(null);
            track.setText("");
            detail.setText("");
        }
        super.onStop();
    }

    private LinearLayout localPanel;
    private Button mode;

    private void localMode(boolean local) {
        livePanel.setVisibility(local ? View.GONE : View.VISIBLE);
        localPanel.setVisibility(local ? View.VISIBLE : View.GONE);
        mode.setText(local ? "Back to Now Playing" : "Manual artwork & saved pairs");
        pages[1].scrollTo(0,0);
    }

    private void artPage() {
        LinearLayout parent = root;
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        parent.addView(root);
        nowPage();
        root = parent;
        mode = button("",v -> localMode(livePanel.getVisibility()==View.VISIBLE));
        add(row(42,6),mode,0,0);
        localPanel = new LinearLayout(this);
        localPanel.setOrientation(LinearLayout.VERTICAL);
        parent.addView(localPanel);
        root = localPanel;
        localMode(false);
        add(row(44,6),button("Choose local artwork",v -> pickImage()),0,0);
        cover = new ImageView(this);
        cover.setContentDescription("Artwork preview");
        cover.setScaleType(ImageView.ScaleType.FIT_CENTER);
        cover.setBackground(shape(PANEL,12));
        add(row(110,8),cover,0,0);
        ((View)cover.getParent()).setVisibility(View.GONE);
        LinearLayout samples = row(54,8);
        for (int i=0;i<3;i++) {
            int item = i;
            Button chip = sampleButtons[i] = button(sampleNames[i],v -> {
                if (palette == null) { status.setText("Choose artwork first"); return; }
                if (target != Lights.Zone.STRIP) pair[0] = palette[item];
                if (target != Lights.Zone.KNOB) pair[1] = palette[item];
                refreshPair();
                status.setText("Preview · " + pairApply.getText());
            });
            chip.setTextSize(12);
            add(samples,chip,0,i==0?0:4);
        }
        add(row(29,5),label("Tap a zone below to choose its color",13,MUTED),0,0);
        LinearLayout previewRow = row(52,0);
        for (int i=0;i<2;i++) {
            int item=i;
            pairButtons[i]=button("",v -> assign(item));
            add(previewRow,pairButtons[i],0,i==0?0:6);
        }
        refreshPair();
        LinearLayout buttons = row(46,8);
        add(buttons,button("Save pair",v -> save(Colors.pair(pair[0],pair[1]))),0,0);
        pairApply = button("Apply pair",v -> applyPair());
        pairApply.setBackground(shape(PALE,12));
        pairApply.setTextColor(INK);
        add(buttons,pairApply,0,6);
        add(row(44,8),button("Saved colors & pairs",v -> favorites()),0,0);
    }

    private void labPage() {
        add(row(36,0),label("Calibration  /  8 seconds per run",15,WHITE),0,0);
        testPreview = label("Select a test",19,WHITE);
        testPreview.setGravity(Gravity.CENTER);
        testPreview.setBackground(shape(PANEL,12));
        add(row(64,5),testPreview,0,0);
        for (int i=0;i<Colors.TESTS.length;i+=2) {
            LinearLayout line = row(46,7);
            for (int j=0;j<2;j++) {
                int id = i+j;
                Button option = button(Colors.TESTS[id],v -> {
                    if (!Now.verified) { confirm(); return; }
                    send(target,0,0,8000,id,false);
                });
                option.setTextSize(13);
                add(line,option,0,j*6);
            }
        }
        add(row(44,8),label("Stop holds the last color. Switching tabs or zones also ends the test.",13,MUTED),0,0);
        add(row(46,8),button("Factory presets",v -> presets()),0,0);
        add(row(46,8),button("Diagnostics",v -> diagnostics()),0,0);
    }

    private void diagnostics() {
        halt();
        new AlertDialog.Builder(this).setTitle("Light access")
            .setMessage(lights.diagnostics() + (output.restoreFailed() ? "\nPlayback brightness restore failed" : "")+"\n\n"+Build.MODEL+"  ·  Android "+Build.VERSION.RELEASE
                +"\n"+Build.VERSION.INCREMENTAL+"\n\n"+(Now.verified ? "Pink confirmed." : "RGB unconfirmed.")
                +" Sent means the driver accepted a write. The LEDs have no color readback.")
            .setPositiveButton("Close",null).setNeutralButton("Test pink",(d,w) -> confirm()).show();
    }

    private void colorPage() {
        LinearLayout top = row(176,4);
        wheel = new Wheel(this,(h,s,up) -> updateWheel(h,s,brightness,up));
        add(top,wheel,0,0);
        LinearLayout stack = new LinearLayout(this);
        stack.setOrientation(LinearLayout.VERTICAL);
        add(top,stack,101,6);
        preview = label("",15,INK);
        preview.setGravity(Gravity.CENTER);
        preview.setTypeface(Typeface.MONOSPACE,Typeface.BOLD);
        preview.setContentDescription("Current color preview");
        stack.addView(preview,new LinearLayout.LayoutParams(-1,dp(62)));
        stack.addView(new View(this),new LinearLayout.LayoutParams(-1,dp(6)));
        stack.addView(button("Save color",v -> save(Lights.hex(color))),new LinearLayout.LayoutParams(-1,dp(46)));
        stack.addView(new View(this),new LinearLayout.LayoutParams(-1,dp(6)));
        stack.addView(button("Saved",v -> favorites()),new LinearLayout.LayoutParams(-1,dp(46)));
        LinearLayout level = row(42,0);
        add(level,label("Level",13,MUTED),42,0);
        valueBar = new SeekBar(this);
        valueBar.setMax(255);
        valueBar.setContentDescription("RGB brightness");
        valueBar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar b,int n,boolean user) {
                if (user) updateWheel(hue,saturation,n/255f,false);
            }
            public void onStartTrackingTouch(SeekBar b) { }
            public void onStopTrackingTouch(SeekBar b) { live(true); }
        });
        add(level,valueBar,0,0);
        levelText = label("",12,MUTED);
        add(level,levelText,42,0);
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
        add(row(46,10),button("Factory presets",v -> presets()),0,0);
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(17), dp(8), dp(17), dp(16));
        root.setFocusableInTouchMode(true);
        setContentView(root);
        LinearLayout head = row(46, 0);
        TextView title = label("RGB Lab", 22, WHITE);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        add(head, title, 0, 0);
        if (!Recovery.supported(Build.MODEL, Build.VERSION.INCREMENTAL)) {
            root.addView(label("Unsupported device or build. No writes enabled.", 16, MUTED));
            return;
        }
        prefs = Startup.prefs(this);
        Startup.init(this);
        fadeButton = button("",v -> fadeDialog());
        setFade(prefs.getInt("fade",0));
        add(head,fadeButton,80,0);
        Button settingsButton = button("Settings",v -> settings());
        settingsButton.setTextSize(13);
        add(head,settingsButton,68,5);
        LinearLayout nav = row(42,0);
        String[] names = {"Colors","Now Playing","Lab"};
        for (int i=0;i<3;i++) {
            int index = i;
            tabs[i] = button(names[i],v -> showTab(index));
            tabs[i].setTextSize(13);
            add(nav,tabs[i],0,0);
        }
        LinearLayout controls = row(42,6);
        String[] zoneNames = {"Knob","Strip","Both"};
        for (Lights.Zone zone : Lights.Zone.values()) {
            int i = zone.ordinal();
            zones[i] = button(zoneNames[i],v -> select(zone));
            add(controls,zones[i],0,i==0?0:6);
        }
        LinearLayout shell = root;
        for (int i=0;i<3;i++) {
            pages[i] = new ScrollView(this);
            root = new LinearLayout(this);
            root.setOrientation(LinearLayout.VERTICAL);
            root.setFocusableInTouchMode(true);
            pages[i].addView(root);
            shell.addView(pages[i],new LinearLayout.LayoutParams(-1,0,1));
        }
        root = shell;
        LinearLayout footer = row(48,4);
        status = label("Verify RGB to begin",12,MUTED);
        add(footer,status,0,0);
        if (Now.verified) status.setText("RGB enabled");
        stop = button("Verify",v -> {
            if (sending) halt();
            else if (!Now.verified) confirm();
        });
        footer(false);
        add(footer,stop,65,6);
        root = (LinearLayout)pages[0].getChildAt(0);
        colorPage();
        root = (LinearLayout)pages[1].getChildAt(0);
        artPage();
        root = (LinearLayout)pages[2].getChildAt(0);
        labPage();
        root = shell;
        select(Lights.Zone.valueOf(prefs.getString("zone","KNOB")));
        render(prefs.getInt("color",0xff69b4));
        showTab(1);
    }

    @Override protected void onPause() {
        halt();
        if (prefs != null) prefs.edit().putInt("color",color).apply();
        super.onPause();
    }

    @Override protected void onDestroy() {
        loadId++;
        images.shutdownNow();
        halt();
        super.onDestroy();
    }
}
