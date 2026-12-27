package io.github.sgorman71.rgblab;

import java.nio.file.Files;
import java.nio.file.Path;

public final class LightsTest {
    private static void rejects(Runnable action) {
        try { action.run(); } catch (IllegalArgumentException ok) { return; }
        throw new AssertionError("Accepted invalid input");
    }

    public static void main(String[] args) throws Exception {
        assert Lights.rgb(0) == 16777216;
        assert Lights.rgb(0xffffff) == 33554431;
        assert Lights.rgb(Lights.parse(" #123456 ")) == 17970262;
        assert Lights.hex(Lights.parse("00ffab")).equals("00FFAB");
        for (String bad : new String[]{"#abc", "1234567", "gg0000", "##abcd12", ""})
            rejects(() -> Lights.parse(bad));
        rejects(() -> Lights.rgb(-1));
        rejects(() -> Lights.rgb(0x1000000));
        Path dir = Files.createTempDirectory("lab-test");
        Path a = Files.createFile(dir.resolve("led_color"));
        Path b = Files.createFile(dir.resolve("led_2_color"));
        Path first = Files.createFile(dir.resolve("led_brightness"));
        Path second = Files.createFile(dir.resolve("led_2_brightness"));
        Lights lights = new Lights(dir.toFile());
        try {
            rejects(() -> lights.brightness(Lights.Zone.BOTH,5));
            rejects(() -> lights.brightness(Lights.Zone.STRIP,0));
            rejects(() -> lights.brightness(Lights.Zone.KNOB,101));
            assert lights.brightness(Lights.Zone.KNOB,4);
            assert Files.readString(first).equals("4\n") && Files.size(second) == 0;
            assert lights.brightness(Lights.Zone.STRIP,15);
            assert Files.readString(second).equals("15\n") && Files.readString(first).equals("4\n");
            assert Files.size(a) == 0 && Files.size(b) == 0;
            Files.delete(first);
            assert !lights.brightness(Lights.Zone.KNOB,3);
            for (int bad : new int[]{-1,9,0xffffff,0x2000000})
                rejects(() -> lights.write(Lights.Zone.BOTH, bad));
            assert lights.diagnostics().contains("writable");
            lights.write(Lights.Zone.KNOB, Lights.rgb(0));
            assert Files.readString(a).equals("16777216\n") && Files.size(b) == 0;
            lights.write(Lights.Zone.STRIP, 7);
            assert Files.readString(b).equals("7\n") && Files.readString(a).equals("16777216\n");
            for (int i = 0; i < Lights.PRESETS.length; i++) {
                lights.write(Lights.Zone.BOTH, i);
                assert Files.readString(a).equals(i + "\n") && Files.readString(b).equals(i + "\n");
            }
            Files.delete(b);
            assert lights.write(Lights.Zone.BOTH, 0).contains("Strip missing");
            assert !Files.exists(b) && Files.readString(a).equals("0\n");
            System.out.println("PASS: RGB, hex, invalid commands, zones, presets and partial failure");
        } finally {
            Files.deleteIfExists(a);
            Files.deleteIfExists(b);
            Files.deleteIfExists(first);
            Files.deleteIfExists(second);
            Files.delete(dir);
        }
    }
}
