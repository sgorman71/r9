package io.github.sgorman71.rgblab;

import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import static io.github.sgorman71.rgblab.Lights.Zone;

public final class StudioTest {
    public static void main(String[] args) throws Exception {
        assert Colors.hsv(0,1,1) == 0xff0000;
        assert Colors.hsv(120,1,1) == 0xff00;
        assert Colors.hsv(240,1,1) == 255;
        assert Colors.hsv(-60,1,1) == 0xff00ff;
        for (int i=0; i<=255; i++) {
            int rgb = (i << 16) | ((255-i) << 8) | 79;
            float[] h = Colors.hsv(rgb);
            int back = Colors.hsv(h[0],h[1],h[2]);
            for (int shift : new int[]{0,8,16})
                assert Math.abs(((back>>shift)&255) - ((rgb>>shift)&255)) <= 1;
        }
        assert Colors.mix(0,0xffffff,.5f) == 0x808080;
        assert Colors.mix(0xff0000,255,1) == 255;
        assert Colors.sample(5,1) == 0x202020;
        assert Colors.sample(0,0) == Colors.sample(0,1);
        int[] image = {0xff777777,0xff777777,0xffff0000,0};
        assert Arrays.equals(Colors.palette(image),new int[]{0x777777,0xff0000,0x777777});
        assert Colors.palette(new int[]{0xffff0000})[2] == 65535;
        try { Colors.palette(new int[]{0}); throw new AssertionError(); }
        catch (IllegalArgumentException expected) { /* transparent */ }
        String pair = Colors.pair(0, 0xff0099);
        assert pair.equals("000000/FF0099");
        String saved = Colors.save("ABCDEF,bad," + pair, pair);
        assert saved.equals(pair + ",ABCDEF");
        for (int i=0;i<15;i++) saved = Colors.save(saved,Lights.hex(i));
        assert saved.split(",").length == 12;

        labCadence();
        List<String> sent = new CopyOnWriteArrayList<>();
        CountDownLatch first = new CountDownLatch(1), last = new CountDownLatch(1);
        Output writer = new Output((zone, command) -> {
            sent.add(zone + ":" + command);
            return zone == Zone.KNOB ? "Knob sent" : "Strip sent";
        });
        try {
            writer.start(Zone.STRIP,0,0,1000,0,(m,c,d) -> first.countDown());
            assert first.await(2,TimeUnit.SECONDS);
            writer.stop();
            int count = sent.size();
            Thread.sleep(240);
            assert sent.size() == count && sent.get(0).startsWith("STRIP:");
            writer.start(Zone.BOTH,Lights.rgb(123),Lights.rgb(456),350,-1,(m,c,d) -> {
                if (d) last.countDown();
            });
            assert last.await(3,TimeUnit.SECONDS);
            assert sent.stream().filter(x -> x.startsWith("KNOB:")).count() == 1;
            assert sent.contains("KNOB:" + Lights.rgb(123));
            assert sent.get(sent.size()-1).equals("STRIP:" + Lights.rgb(456));
            CountDownLatch done = new CountDownLatch(1);
            writer.start(Zone.KNOB,0,0,0,-1,(m,c,d) -> {});
            writer.start(Zone.KNOB,7,7,0,-1,(m,c,d) -> done.countDown());
            assert done.await(2,TimeUnit.SECONDS);
            assert sent.get(sent.size()-1).equals("KNOB:7") && !sent.contains("KNOB:0");
            sent.clear();
            CountDownLatch held = new CountDownLatch(1);
            writer.start(Zone.KNOB,0,0,600,7,(m,c,d) -> { if (d) held.countDown(); });
            assert held.await(3,TimeUnit.SECONDS);
            assert sent.size() == 2 : sent;
        } finally { writer.close(); }
        System.out.println("PASS: HSV, palette, ramps, favorites, fades, cancellation and latest write");
    }
    private static void labCadence() throws Exception {
        List<Long> times = new CopyOnWriteArrayList<>();
        CountDownLatch frames = new CountDownLatch(12);
        Output writer = new Output((zone,command) -> {
            times.add(System.nanoTime());
            try { Thread.sleep(15); }
            catch (InterruptedException interrupted) { Thread.currentThread().interrupt(); }
            return "Knob sent";
        });
        try {
            writer.start(Zone.KNOB,0,0,2000,0,(m,c,d) -> frames.countDown());
            assert frames.await(4,TimeUnit.SECONDS);
            writer.stop();
            for (int i=1;i<12;i++) assert times.get(i)-times.get(i-1) >= 65_000_000L;
            long average = (times.get(11)-times.get(0))/11;
            assert average < 110_000_000L : "Lab cadence regressed: " + average;
        } finally { writer.close(); }
    }

}
