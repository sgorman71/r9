package io.github.sgorman71.rgblab;

/** In-memory track identity and write deduplication. No history or timers. */
final class Playback {
    private String track = "";
    private boolean manual, sent;
    private int lastArt;
    private long generation;

    static int playing(int[] states, int playingState) {
        for (int i = 0; i < states.length; i++) if (states[i] == playingState) return i;
        return -1;
    }

    long select(String key) {
        if (!track.equals(key)) {
            track = key;
            manual = false;
            sent = false;
        }
        return ++generation;
    }

    boolean current(long ticket) {
        return ticket == generation && !track.isEmpty();
    }

    void override() { manual = true; }
    void enable() { manual = false; sent = false; }

    boolean accept(long ticket, int artwork) {
        if (!current(ticket) || manual || (sent && lastArt == artwork)) return false;
        sent = true;
        lastArt = artwork;
        return true;
    }

    static int[] choose(int[] colors, int knob, int strip) {
        return new int[]{Lights.rgb(colors[knob]), Lights.rgb(colors[strip])};
    }
}
