package io.github.sgorman71.rgblab;

/** Palette selection and transformations for artwork only. Inputs are sRGB. */
final class Tuning {
    static final String[] ROLES = {"Dominant", "Vibrant", "Opposite", "Secondary"};
    static final class Palette {
        final int[] raw, all, filtered;
        Palette(int[] raw, int[] all, int[] filtered) {
            this.raw = raw;
            this.all = all;
            this.filtered = filtered;
        }
    }

    static int distance(int a, int b) {
        int r = (a >> 16) - (b >> 16);
        int g = ((a >> 8) & 255) - ((b >> 8) & 255);
        int blue = (a & 255) - (b & 255);
        return r*r + g*g + blue*blue;
    }

    static Palette extract(int[] pixels) {
        int[] original = Colors.palette(pixels);
        int[] count = new int[512], r = new int[512], g = new int[512], b = new int[512];
        int total = 0;
        for (int pixel : pixels) {
            if ((pixel >>> 24) < 128) continue;
            int i = ((pixel >> 15) & 448) | ((pixel >> 10) & 56) | ((pixel >> 5) & 7);
            count[i]++;
            r[i] += pixel >> 16 & 255;
            g[i] += pixel >> 8 & 255;
            b[i] += pixel & 255;
            total++;
        }
        int[] bins = new int[512];
        for (int i=0;i<bins.length;i++) {
            int n = count[i];
            if (n != 0) bins[i] = (r[i]/n << 16) | (g[i]/n << 8) | b[i]/n;
        }
        int[] all = choose(bins,count,total,false,original[0]);
        int[] filtered = choose(bins,count,total,true,original[0]);
        return new Palette(new int[]{original[0],original[1],original[2],all[3]},all,filtered);
    }

    private static int[] choose(int[] bins, int[] count, int total, boolean filter, int fallback) {
        int main = fallback, vivid = fallback, most = 0;
        double best = 0;
        for (int i=0;i<bins.length;i++) {
            if (count[i] == 0) continue;
            float[] h = Colors.hsv(bins[i]);
            if (filter && (h[2] < .12f || h[1] < .12f)) continue;
            if (count[i] < Math.max(1,total/1000)) continue;
            if (count[i] > most) { main = bins[i]; most = count[i]; }
            double score = Math.sqrt(count[i]) * h[1] * h[2] * h[2];
            if (score > best) { vivid = bins[i]; best = score; }
        }
        if (best == 0) vivid = main;
        int second = main;
        double distinct = 0;
        for (int i=0;i<bins.length;i++) {
            if (count[i] < Math.max(1,total/1000)) continue;
            int d = distance(main,bins[i]);
            if (d < 48*48) continue;
            float[] h = Colors.hsv(bins[i]);
            if (filter && (h[2] < .12f || h[1] < .12f)) continue;
            double score = Math.sqrt(count[i] * (double)d) * (.25 + h[1]*h[2]);
            if (score > distinct) { second = bins[i]; distinct = score; }
        }
        float[] hsv = Colors.hsv(main);
        return new int[]{main,vivid,Colors.hsv(hsv[0]+180,hsv[1],hsv[2]),second};
    }

    static int tune(int rgb, int floor, int saturation, int red, int green, int blue) {
        float[] h = Colors.hsv(rgb);
        if (h[2]*100 < floor || saturation != 100) {
            rgb = Colors.hsv(h[0], Math.min(1,h[1]*saturation/100f), Math.max(h[2],floor/100f));
        }
        return (gain(rgb>>16,red)<<16) | (gain((rgb>>8)&255,green)<<8) | gain(rgb&255,blue);
    }

    private static int gain(int n, int percent) {
        return Math.max(0,Math.min(255,(n*percent+50)/100));
    }
}
