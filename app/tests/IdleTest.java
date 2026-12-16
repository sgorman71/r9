package io.github.sgorman71.rgblab;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import static io.github.sgorman71.rgblab.Lights.Zone;

public final class IdleTest {
    public static void main(String[] args) throws Exception {
        for (int flags=0;flags<32;flags++) {
            boolean auto = (flags & 1) != 0, verified = (flags & 2) != 0;
            boolean access = (flags & 4) != 0, playing = (flags & 8) != 0;
            boolean manual = (flags & 16) != 0;
            assert Idle.eligible(auto,verified,access,playing,manual) == (flags == 7);
        }
        Idle solid = new Idle(true,false,0x123456,0,20);
        assert solid.sample(0) == 0x123456 && solid.sample(99999) == 0x123456;
        Idle disabled = new Idle(false,true,0,0,5);
        Idle rainbow = new Idle(true,true,0,0,20);
        assert rainbow.sample(0) == 0xff0000;
        assert rainbow.sample(10000) == 0x00ffff;
        assert rainbow.sample(20000) == rainbow.sample(0);
        Idle fast = new Idle(true,true,0,0,5);
        assert fast.sample(2500) == rainbow.sample(10000);
        for (int palette=1;palette<Idle.PALETTES.length;palette++) {
            Idle hues = new Idle(true,true,0,palette,20);
            assert hues.sample(0) == hues.sample(20000);
            assert hues.sample(10000) != hues.sample(0);
            assert hues.sample(19999) == hues.sample(-1);
            for (int t=0;t<20000;t+=101) assert (hues.sample(t) & 0xff000000) == 0;
        }
        Idle patriotic = new Idle(true,true,0,1,60);
        assert patriotic.sample(0) == 0xff0000;
        assert patriotic.sample(20000) == 0xffffff;
        assert patriotic.sample(40000) == 0x0000ff;
        Idle clamped = new Idle(true,true,0,-1,0);
        assert clamped.palette == 0 && clamped.seconds == 5;
        assert new Idle(true,true,0,999,999).seconds == 60;

        cadence();
        List<String> sent = new CopyOnWriteArrayList<>();
        Output output = new Output((zone,command) -> {
            sent.add(zone + ":" + command);
            return zone == Zone.KNOB ? "Knob sent" : "Strip sent";
        });
        try {
            CountDownLatch solidDone = new CountDownLatch(1);
            output.idle(disabled,solid,(m,c,d) -> { if (d) solidDone.countDown(); });
            assert solidDone.await(2,TimeUnit.SECONDS);
            Thread.sleep(220);
            assert sent.size() == 1 && sent.get(0).equals("STRIP:" + Lights.rgb(0x123456));
            sent.clear();
            CountDownLatch frames = new CountDownLatch(3);
            output.idle(solid,fast,(m,c,d) -> frames.countDown());
            assert frames.await(2,TimeUnit.SECONDS);
            assert sent.stream().filter(x -> x.startsWith("KNOB:")).count() == 1;
            assert sent.stream().filter(x -> x.startsWith("STRIP:")).count() >= 3;
            // A playback/manual request replaces idle, including all future sweep frames.
            CountDownLatch replaced = new CountDownLatch(1);
            output.start(Zone.BOTH,Lights.rgb(7),Lights.rgb(8),0,-1,
                    (m,c,d) -> { if (d) replaced.countDown(); });
            assert replaced.await(2,TimeUnit.SECONDS);
            int count = sent.size();
            Thread.sleep(250);
            assert sent.size() == count;
            assert sent.get(count-2).equals("KNOB:" + Lights.rgb(7));
            assert sent.get(count-1).equals("STRIP:" + Lights.rgb(8));
            CountDownLatch first = new CountDownLatch(1);
            output.idle(fast,disabled,(m,c,d) -> first.countDown());
            assert first.await(2,TimeUnit.SECONDS);
            output.stop();
            // Drain a possible in-flight write before checking that cancellation holds.
            Thread.sleep(150);
            count = sent.size();
            Thread.sleep(250);
            assert sent.size() == count;
        } finally { output.close(); }
        List<Zone> failedWrites = new CopyOnWriteArrayList<>();
        Output failed = new Output((zone,command) -> { failedWrites.add(zone); return "Write failed"; });
        try {
            CountDownLatch stopped = new CountDownLatch(1);
            failed.idle(fast,fast,(m,c,d) -> {
                assert d && m.equals("Write failed");
                stopped.countDown();
            });
            assert stopped.await(2,TimeUnit.SECONDS);
            Thread.sleep(250);
            assert failedWrites.size() == 1 && failedWrites.get(0) == Zone.KNOB;
        } finally { failed.close(); }
        System.out.println("PASS: idle eligibility, solid colors, palettes, speed, zones, replacement, stop and failure");
    }
    private static void cadence() throws Exception {
        List<Long> times = new CopyOnWriteArrayList<>();
        CountDownLatch frames = new CountDownLatch(12);
        // Include a slow sink: the pause must start after the writes, without catch-up bursts.
        Output writer = new Output((zone,command) -> {
            times.add(System.nanoTime());
            try { Thread.sleep(15); }
            catch (InterruptedException interrupted) { Thread.currentThread().interrupt(); }
            return "Knob sent";
        });
        try {
            Idle sweep = new Idle(true,true,0,0,5);
            Idle off = new Idle(false,false,0,0,5);
            writer.idle(sweep,off,(m,c,d) -> frames.countDown());
            assert frames.await(4,TimeUnit.SECONDS);
            writer.stop();
            for (int i=1;i<12;i++) {
                long gap = times.get(i)-times.get(i-1);
                assert gap >= 65_000_000L : "Sweep exceeded its write-rate limit: " + gap;
            }
            long average = (times.get(11)-times.get(0))/11;
            assert average < 110_000_000L : "Sweep still limited to old cadence: " + average;
            times.clear();
            CountDownLatch labFrames = new CountDownLatch(12);
            writer.start(Zone.KNOB,0,0,2000,0,(m,c,d) -> labFrames.countDown());
            assert labFrames.await(4,TimeUnit.SECONDS);
            writer.stop();
            average = (times.get(11)-times.get(0))/11;
            assert average >= 65_000_000L && average < 110_000_000L : average;
        } finally { writer.close(); }
    }

}
