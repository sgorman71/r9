package io.github.sgorman71.rgblab;

public final class PlaybackTest {
    public static void main(String[] args) {
        assert Playback.playing(new int[]{2, 3}, 3) == 1;
        assert Playback.playing(new int[]{3, 3}, 3) == 0;
        assert Playback.playing(new int[]{2, 0}, 3) == -1;
        assert Playback.playing(new int[0], 3) == -1;
        Playback p = new Playback();
        long a = p.select("player1/track1");
        long b = p.select("player2/track2");
        assert !p.accept(a, 1);
        assert p.accept(b, 2);
        assert !p.accept(p.select("player2/track2"), 2);
        assert p.accept(p.select("player2/track2"), 3);
        p.override();
        assert !p.accept(p.select("player2/track2"), 4);
        assert p.accept(p.select("player2/track3"), 3);
        long late = p.select("player1/delayed");
        p.select("");
        assert !p.current(late) && !p.accept(late, 7);
        assert p.accept(p.select("player1/delayed"), 7);
        p.override();
        p.enable();
        assert p.accept(p.select("player1/delayed"), 7);
        int[] pair = Playback.choose(new int[]{0x112233,0x334455,0x556677},2,0);
        assert pair[0] == 0x1556677 && pair[1] == 0x1112233;
        System.out.println("PASS: player priority, delayed covers, deduplication, override, pause and mapping");
    }
}
