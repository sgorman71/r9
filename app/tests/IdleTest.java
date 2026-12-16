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
        for (int enabled=0;enabled<4;enabled++) zones(enabled);
        replacement();
        failure();
        System.out.println("PASS: idle eligibility, independent solid colors, one-shot writes, replacement and failure");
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
