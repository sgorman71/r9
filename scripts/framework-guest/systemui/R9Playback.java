package com.android.systemui.statusbar;

import android.content.Context;
import android.media.*;
import android.os.Handler;
import android.os.Looper;
import android.util.AttributeSet;
import android.widget.TextView;
import com.android.internal.os.BackgroundThread;
import java.util.ArrayList;
import java.util.List;

/** Only display a single active media player's unambiguous local output patch. */
public final class R9Playback extends TextView implements AudioManager.OnAudioPortUpdateListener {
    private final AudioManager manager;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final AudioManager.AudioPlaybackCallback callback = new AudioManager.AudioPlaybackCallback() {
        @Override public void onPlaybackConfigChanged(List<AudioPlaybackConfiguration> configs) {
            refresh();
        }
    };
    private int generation;

    public R9Playback(Context context, AttributeSet attrs) {
        super(context, attrs);
        manager = context.getSystemService(AudioManager.class);
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        try {
            manager.registerAudioPlaybackCallback(callback, main);
            manager.registerAudioPortUpdateListener(this);
            refresh();
        } catch (RuntimeException unavailable) {
            stop();
        }
    }

    @Override protected void onDetachedFromWindow() {
        stop();
        super.onDetachedFromWindow();
    }

    private void stop() {
        ++generation;
        setVisibility(GONE);
        try {
            manager.unregisterAudioPlaybackCallback(callback);
        } catch (RuntimeException unavailable) {
            android.util.Log.w("R9Playback", "Playback service unavailable");
        }
        try {
            manager.unregisterAudioPortUpdateListener(this);
        } catch (RuntimeException unavailable) {
            android.util.Log.w("R9Playback", "Audio ports unavailable");
        }
    }

    @Override public void onAudioPortListUpdate(AudioPort[] ports) { main.post(this::refresh); }
    @Override public void onAudioPatchListUpdate(AudioPatch[] patches) { main.post(this::refresh); }
    @Override public void onServiceDied() { main.post(() -> { ++generation; setVisibility(GONE); }); }

    private void refresh() {
        int pending = ++generation;
        setVisibility(GONE);
        if (!isAttachedToWindow()) return;
        BackgroundThread.getHandler().post(() -> {
            String text;
            try {
                text = current();
            } catch (RuntimeException unavailable) {
                return;
            }
            if (text.isEmpty()) return;
            main.post(() -> {
                if (generation != pending || !isAttachedToWindow()) return;
                setContentDescription(text);
                int split = text.lastIndexOf(" · ");
                setText(text.substring(0, split) + "\n" + text.substring(split + 3));
                setVisibility(VISIBLE);
            });
        });
    }

    private String current() {
        AudioDeviceInfo device = null;
        for (AudioPlaybackConfiguration config : manager.getActivePlaybackConfigurations()) {
            if (!config.isActive() || config.getAudioAttributes().getUsage() != AudioAttributes.USAGE_MEDIA)
                continue;
            if (device != null) return "";
            device = config.getAudioDeviceInfo();
            if (device == null) return "";
        }
        if (device == null) return "";
        int type = device.getType();
        if (type != AudioDeviceInfo.TYPE_BUILTIN_SPEAKER && type != AudioDeviceInfo.TYPE_WIRED_HEADSET
                && type != AudioDeviceInfo.TYPE_WIRED_HEADPHONES) return "";
        ArrayList<AudioPatch> patches = new ArrayList<>();
        if (AudioManager.listAudioPatches(patches) != AudioManager.SUCCESS) return "";
        AudioPortConfig match = null;
        for (AudioPatch patch : patches) {
            for (AudioPortConfig sink : patch.sinks()) {
                if (sink.port().id() != device.getId()) continue;
                if (match != null || patch.sources().length != 1 || patch.sinks().length != 1
                        || !(patch.sources()[0].port() instanceof AudioMixPort)) return "";
                match = sink;
            }
        }
        if (match == null) return "";
        int bits;
        switch (match.format()) {
            case AudioFormat.ENCODING_PCM_16BIT: bits = 16; break;
            case AudioFormat.ENCODING_PCM_24BIT_PACKED: bits = 24; break;
            case AudioFormat.ENCODING_PCM_32BIT:
            case AudioFormat.ENCODING_PCM_FLOAT: bits = 32; break;
            default: return "";
        }
        if (match.channelMask() != AudioFormat.CHANNEL_OUT_STEREO
                && match.channelMask() != AudioFormat.CHANNEL_OUT_MONO) return "";
        return R9Pcm.label(match.samplingRate(), Integer.bitCount(match.channelMask()), bits,
                match.format() == AudioFormat.ENCODING_PCM_FLOAT);
    }
}
