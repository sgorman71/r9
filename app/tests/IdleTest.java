package io.github.sgorman71.rgblab;

import java.util.Arrays;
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
        delay();
        for (int enabled=0;enabled<4;enabled++) zones(enabled);
        replacement();
        failure();
        brightness();
        cancelDuringRead();
        System.out.println("PASS: idle delay, cancellation, duplicate events, eligibility, independent solid colors, one-shot writes, independent dimming, restoration, replacement and failure");
    }

    private static class Driver implements Output.Sink {
        final List<String> events = new CopyOnWriteArrayList<>();
        int knob = 15, strip = 40;
        boolean fail;
        public int playback(Zone zone) { return zone == Zone.KNOB ? knob : strip; }
        public boolean brightness(Zone zone,int level) {
            events.add(zone + "=" + level);
            return !fail;
        }
        public String write(Zone zone,int command) {
            events.add(zone + ":" + command);
            return zone == Zone.KNOB ? "Knob sent" : "Strip sent";
        }
    }

    private static String idle(Output out, int a, int b) throws Exception {
        CountDownLatch done = new CountDownLatch(1);
        String[] result = new String[1];
        out.idle(new Idle(a != 0,0x123456,a),new Idle(b != 0,0xabcdef,b),(m,c,d) -> {
            result[0] = m;
            done.countDown();
        });
        assert done.await(3,TimeUnit.SECONDS);
        return result[0];
    }

    private static void brightness() throws Exception {
        Driver driver = new Driver();
        Output out = new Output(driver);
        try {
            assert idle(out,25,50).equals("Idle mode");
            assert driver.events.equals(Arrays.asList("KNOB:" + Lights.rgb(0x123456),
                    "STRIP:" + Lights.rgb(0xabcdef),"KNOB=4","STRIP=20")) : driver.events;
            driver.events.clear();
            idle(out,1,50);
            idle(out,1,50);
            assert driver.events.equals(Arrays.asList("KNOB=1"));
            driver.strip = 30;
            idle(out,1,0);
            assert driver.events.equals(Arrays.asList("KNOB=1","STRIP=30"));
            driver.knob = -1; // No artwork and the property became unavailable.
            out.stop();
            out.stop();
            idle(out,0,0);
            assert driver.events.equals(Arrays.asList("KNOB=1","STRIP=30","KNOB=15"));
            driver.events.clear();
            assert idle(out,10,100).contains("unavailable");
            assert driver.events.size() == 2;
            driver.knob = 15;
            driver.fail = true;
            assert idle(out,25,100).contains("unavailable");
            driver.fail = false;
            assert idle(out,25,100).equals("Idle mode");
            driver.fail = true;
            out.stop();
            idle(out,0,0);
            assert out.restoreFailed();
            driver.fail = false;
            CountDownLatch done = new CountDownLatch(1);
            driver.events.clear();
            out.start(Zone.STRIP,0,Lights.rgb(5),0,-1,(m,c,d) -> done.countDown());
            assert done.await(3,TimeUnit.SECONDS);
            assert !out.restoreFailed();
            assert driver.events.equals(Arrays.asList("KNOB=15","STRIP:" + Lights.rgb(5)));
        } finally { out.close(); }
    }

    private static void cancelDuringRead() throws Exception {
        CountDownLatch reading = new CountDownLatch(1), release = new CountDownLatch(1);
        Driver driver = new Driver() {
            @Override public int playback(Zone zone) {
                reading.countDown();
                try { release.await(2,TimeUnit.SECONDS); }
                catch (InterruptedException e) { throw new AssertionError(e); }
                return 15;
            }
        };
        Output out = new Output(driver);
        try {
            out.idle(new Idle(true,1,20),new Idle(false,0),(m,c,d) -> {});
            assert reading.await(2,TimeUnit.SECONDS);
            out.stop();
            release.countDown();
            idle(out,0,0);
            assert driver.events.equals(Arrays.asList("KNOB:" + Lights.rgb(1)));
        } finally { release.countDown(); out.close(); }
    }

    private static void delay() {
        Idle.Delay delay = new Idle.Delay();
        assert delay.start(1000);
        assert delay.remaining(1000) == 4000;
        assert delay.remaining(4000) == 1000;
        assert delay.remaining(4999) == 1;
        // Duplicate callbacks keep the original deadline.
        assert !delay.start(2000);
        assert delay.remaining(5000) == 0;
        assert delay.remaining(6000) == 0;
        assert !delay.start(6000);
        // Resume or manual control cancels a pending idle transition.
        delay.cancel();
        assert delay.remaining(6000) == 4000;
        assert delay.start(7000);
        assert delay.remaining(10999) == 1;
        delay.cancel();
        assert delay.start(12000);
        assert delay.remaining(15999) == 1;
        assert delay.remaining(16000) == 0;
        // Startup without playback uses the same full grace period.
        Idle.Delay startup = new Idle.Delay();
        assert startup.start(0);
        assert startup.remaining(3999) == 1;
        assert startup.remaining(4000) == 0;
    }

    private static void zones(int enabled) throws Exception {
        List<String> sent = new CopyOnWriteArrayList<>();
        List<String> completed = new CopyOnWriteArrayList<>();
        Output output = new Output((zone,command) -> {
            sent.add(zone + ":" + command);
            return zone == Zone.KNOB ? "Knob sent" : "Strip sent";
        });
        try {
            CountDownLatch done = new CountDownLatch(1);
            output.idle(new Idle((enabled & 1) != 0,0x123456),
                    new Idle((enabled & 2) != 0,0xabcdef),(m,c,d) -> {
                assert d;
                completed.add(m);
                done.countDown();
            });
            assert done.await(2,TimeUnit.SECONDS);
            Thread.sleep(250);
            assert sent.size() == Integer.bitCount(enabled) : sent;
            assert sent.contains("KNOB:" + Lights.rgb(0x123456)) == ((enabled & 1) != 0);
            assert sent.contains("STRIP:" + Lights.rgb(0xabcdef)) == ((enabled & 2) != 0);
            assert completed.equals(Arrays.asList("Idle mode")) : completed;
        } finally { output.close(); }
    }

    private static void replacement() throws Exception {
        List<String> sent = new CopyOnWriteArrayList<>();
        Output output = new Output((zone,command) -> {
            sent.add(zone + ":" + command);
            return zone == Zone.KNOB ? "Knob sent" : "Strip sent";
        });
        try {
            CountDownLatch primed = new CountDownLatch(1), replaced = new CountDownLatch(1);
            output.start(Zone.KNOB,Lights.rgb(1),0,0,-1,(m,c,d) -> primed.countDown());
            assert primed.await(2,TimeUnit.SECONDS);
            // The previous write's cooldown keeps idle pending until it is replaced.
            output.idle(new Idle(true,2),new Idle(true,3),(m,c,d) -> {
                throw new AssertionError("Replaced idle request completed");
            });
            output.start(Zone.BOTH,Lights.rgb(7),Lights.rgb(8),0,-1,
                    (m,c,d) -> { if (d) replaced.countDown(); });
            assert replaced.await(2,TimeUnit.SECONDS);
            Thread.sleep(250);
            assert sent.equals(Arrays.asList("KNOB:" + Lights.rgb(1),
                    "KNOB:" + Lights.rgb(7),"STRIP:" + Lights.rgb(8))) : sent;
            CountDownLatch cooldown = new CountDownLatch(1);
            output.start(Zone.KNOB,Lights.rgb(11),0,0,-1,(m,c,d) -> cooldown.countDown());
            assert cooldown.await(2,TimeUnit.SECONDS);
            output.idle(new Idle(true,9),new Idle(true,10),(m,c,d) -> {
                throw new AssertionError("Stopped idle request completed");
            });
            output.stop();
            Thread.sleep(250);
            assert sent.size() == 4 : sent;
        } finally { output.close(); }
    }

    private static void failure() throws Exception {
        List<Zone> sent = new CopyOnWriteArrayList<>();
        Output output = new Output((zone,command) -> { sent.add(zone); return "Write failed"; });
        try {
            CountDownLatch stopped = new CountDownLatch(1);
            output.idle(new Idle(true,0x123456),new Idle(true,0xabcdef),(m,c,d) -> {
                assert d && m.equals("Write failed");
                stopped.countDown();
            });
            assert stopped.await(2,TimeUnit.SECONDS);
            Thread.sleep(250);
            assert sent.equals(Arrays.asList(Zone.KNOB)) : sent;
        } finally { output.close(); }
    }
}
