package io.github.sgorman71.rgblab;

public final class ColorChoiceTest {
    public static void main(String[] args) {
        ColorChoice choice = new ColorChoice(0x123456);
        assert choice.color() == 0x123456;
        choice.hex("#ABCDEF");
        assert choice.color() == 0xabcdef;
        for (String bad : new String[]{"", "12345", "1234567", "GG1122"}) {
            try { choice.hex(bad); throw new AssertionError("Accepted " + bad); }
            catch (IllegalArgumentException expected) { /* incomplete input preserves preview */ }
            assert choice.color() == 0xabcdef;
        }
        choice.select(0xff0000);
        choice.level(0);
        choice.wheel(240,1);
        assert choice.color() == 0 && choice.hue() == 240 && choice.saturation() == 1;
        choice.level(255);
        assert choice.color() == 0x0000ff;
        choice.level(128);
        assert choice.color() == 0x000080;
        choice.level(255);
        choice.wheel(120,0);
        assert choice.color() == 0xffffff;
        choice.wheel(120,1);
        assert choice.color() == 0x00ff00;
        choice.hex("000000");
        assert choice.color() == 0;
        choice.hex("FFFFFF");
        assert choice.color() == 0xffffff;
        for (int rgb : Colors.FACTORY) {
            choice.select(rgb);
            assert choice.color() == rgb;
        }
        ColorChoice otherZone = new ColorChoice(0x112233);
        choice.wheel(180,1);
        assert otherZone.color() == 0x112233;
        System.out.println("PASS: picker preview, exact hex, invalid input, brightness, hue retention and independent state");
    }
}
