package io.github.sgorman71.rgblab;

/** Preview-only picker state. The caller decides when to save or send its color. */
final class ColorChoice {
    private int color;
    private float hue, saturation, brightness;

    ColorChoice(int rgb) { select(rgb); }

    int color() { return color; }
    float hue() { return hue; }
    float saturation() { return saturation; }
    float brightness() { return brightness; }

    void select(int rgb) {
        if (rgb < 0 || rgb > 0xffffff) throw new IllegalArgumentException("Invalid RGB");
        color = rgb;
        float[] hsv = Colors.hsv(rgb);
        hue = hsv[0];
        saturation = hsv[1];
        brightness = hsv[2];
    }

    void hex(String value) { select(Lights.parse(value)); }

    void wheel(float h, float s) {
        hue = h;
        saturation = s;
        color = Colors.hsv(hue,saturation,brightness);
    }

    void level(int value) {
        brightness = Math.max(0,Math.min(255,value))/255f;
        color = Colors.hsv(hue,saturation,brightness);
    }
}
