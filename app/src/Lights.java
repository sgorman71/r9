package io.github.sgorman71.rgblab;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.concurrent.TimeUnit;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

final class Lights implements Output.Sink {
    enum Zone { KNOB, STRIP, BOTH }
    static final String[] PRESETS = {"Red", "Blue", "Cyan", "Purple", "Yellow", "White",
                                     "Green", "Orange / gold", "Rainbow"};
    private final File knob, strip;

    Lights(File directory) {
        knob = new File(directory, "led_color");
        strip = new File(directory, "led_2_color");
    }

    static int rgb(int color) {
        if (color < 0 || color > 0xffffff) throw new IllegalArgumentException("Invalid RGB");
        return 0x01000000 | color;
    }

    static String hex(int color) {
        return String.format(Locale.ROOT, "%06X", color);
    }

    static int parse(String text) {
        String value = text.trim();
        if (!value.matches("#?[0-9a-fA-F]{6}")) throw new IllegalArgumentException("Use six hex digits");
        return Integer.parseInt(value.replace("#", ""), 16);
    }

    private static String access(File node) {
        if (!node.isFile()) return "missing";
        return node.canWrite() ? "writable" : "read-only";
    }

    String diagnostics() {
        return "Knob: " + access(knob) + "   ·   Strip: " + access(strip);
    }

    private static String send(File node, String name, int value) {
        if (!node.isFile()) return name + " missing";
        try (FileOutputStream out = new FileOutputStream(node)) {
            out.write((Integer.toString(value) + "\n").getBytes(StandardCharsets.US_ASCII));
            return name + " sent";
        } catch (IOException | SecurityException ex) {
            return name + " failed: " + ex.getMessage();
        }
    }

    // These controls are write-only. Never guess a playback level or change FiiO's properties.
    @Override public int playback(Zone zone) {
        String property = zone == Zone.KNOB ? "persist.fiio.led_max_brightness"
                : "persist.fiio.the_second_led_max_brightness";
        Process p = null;
        try {
            p = new ProcessBuilder("/system/bin/getprop",property).start();
            if (p.waitFor(1,TimeUnit.SECONDS) && p.exitValue() == 0) {
                try (BufferedReader in = new BufferedReader(new InputStreamReader(
                        p.getInputStream(),StandardCharsets.US_ASCII))) {
                    return Integer.parseInt(in.readLine());
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } catch (IOException | NumberFormatException | SecurityException unavailable) {
            // Leave brightness alone if the system does not expose a valid level.
        } finally {
            if (p != null) p.destroy();
        }
        return -1;
    }

    @Override public boolean brightness(Zone zone, int level) {
        if (zone == Zone.BOTH || level < 1 || level > 100)
            throw new IllegalArgumentException("Invalid brightness");
        File node = new File(knob.getParentFile(),
                zone == Zone.KNOB ? "led_brightness" : "led_2_brightness");
        return send(node,"Brightness",level).equals("Brightness sent");
    }

    @Override public String write(Zone zone, int value) {
        if (value < 0 || (value >= PRESETS.length && (value >>> 24) != 1))
            throw new IllegalArgumentException("Unknown command");
        switch (zone) {
            case KNOB: return send(knob, "Knob", value);
            case STRIP: return send(strip, "Strip", value);
            case BOTH: return send(knob, "Knob", value) + "   ·   " + send(strip, "Strip", value);
            default: throw new AssertionError(zone);
        }
    }
}
