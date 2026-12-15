package io.github.sgorman71.rgblab;

import java.util.ArrayList;
import java.util.List;

final class Colors {
    static final int[] FACTORY = {0xff0000, 0xff, 0xffff, 0xff00ff, 0xffff00, 0xffffff, 0xff00, 0xff8000};
    static final String[] TESTS = {"Hue sweep", "Grayscale", "Red ramp", "Green ramp",
                                   "Blue ramp", "Near black", "White balance", "Lime / warm white"};

    static int mix(int a, int b, float t) {
        if (t <= 0) return a;
        if (t >= 1) return b;
        int result = 0;
        for (int shift = 0; shift <= 16; shift += 8) {
            int x = (a >> shift) & 255, y = (b >> shift) & 255;
            result |= Math.round(x + (y - x) * t) << shift;
        }
        return result;
    }

    static int hsv(float hue, float saturation, float value) {
        float sector = ((hue % 360 + 360) % 360) / 60;
        int[] ring = {0xff0000, 0xffff00, 0x00ff00, 0xffff, 0xff, 0xff00ff, 0xff0000};
        int i = (int) sector;
        int color = mix(ring[i], ring[i+1], sector-i);
        return mix(0, mix(0xffffff, color, saturation), value);
    }

    static float[] hsv(int rgb) {
        int r = rgb >> 16, g = (rgb >> 8) & 255, b = rgb & 255;
        int max = Math.max(r, Math.max(g,b)), min = Math.min(r, Math.min(g,b));
        float d = max - min;
        float h = d == 0 ? 0 : max == r ? (g-b)/d : max == g ? 2+(b-r)/d : 4+(r-g)/d;
        return new float[]{(h * 60 + 360) % 360, max == 0 ? 0 : d/max, max/255f};
    }

    static int sample(int test, float t) {
        switch (test) {
            case 0: return hsv(360*t, 1, 1);
            case 1: return mix(0, 0xffffff, t);
            case 2: case 3: case 4: return mix(0, 255 << ((4-test)*8), t);
            case 5: return mix(0, 0x202020, t);
            case 6: return mix(0xffdfb5, 0xc9e2ff, t);
            case 7: return t < .5f ? 0xbfff00 : 0xffdfb5;
            default: throw new IllegalArgumentException("Unknown test");
        }
    }

    // Average occupied 4-bit RGB bins. Dominance uses area, vibrancy uses
    // chroma weighted by area. Ignore isolated saturated compression noise.
    static int[] palette(int[] pixels) {
        int[] count = new int[4096], red = new int[4096], green = new int[4096], blue = new int[4096];
        int largest = 0, total = 0;
        for (int pixel : pixels) {
            if ((pixel >>> 24) < 128) continue;
            int key = ((pixel >> 12) & 0xf00) | ((pixel >> 8) & 0xf0) | ((pixel >> 4) & 15);
            red[key] += (pixel >> 16) & 255;
            green[key] += (pixel >> 8) & 255;
            blue[key] += pixel & 255;
            if (++count[key] > count[largest]) largest = key;
            total++;
        }
        if (total == 0) throw new IllegalArgumentException("No visible pixels");
        int main = 0, vibrant = 0;
        double best = -1;
        for (int i = 0; i < count.length; i++) {
            int n = count[i];
            if (n == 0) continue;
            int rgb = ((red[i]/n) << 16) | ((green[i]/n) << 8) | (blue[i]/n);
            if (i == largest) main = rgb;
            if (n < total/1000 && i != largest) continue;
            float[] h = hsv(rgb);
            double score = Math.sqrt(n) * h[1] * h[2];
            if (score > best) { best = score; vibrant = rgb; }
        }
        if (best <= 0) vibrant = main;
        float[] base = hsv(main);
        int complement = hsv(base[0] + 180, base[1], base[2]);
        return new int[]{main, vibrant, complement};
    }

    static String pair(int knob, int strip) {
        return Lights.hex(knob) + "/" + Lights.hex(strip);
    }

    static String save(String history, String entry) {
        List<String> items = new ArrayList<>();
        items.add(entry);
        for (String item : history.split(",")) {
            if (items.size() == 12) break;
            if (item.matches("[0-9A-F]{6}(/[0-9A-F]{6})?") && !items.contains(item)) items.add(item);
        }
        return String.join(",", items);
    }
}
