package io.github.sgorman71.rgblab;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import static io.github.sgorman71.rgblab.Lights.Zone;

/** One pending frame. A later request always replaces unfinished work. */
final class Output {
    private static final long SWEEP_PAUSE_NANOS = 50_000_000L;
    private static final long MANUAL_PAUSE_NANOS = 100_000_000L;

    interface Sink {
        String write(Zone zone, int command);
        default int playback(Zone zone) { return -1; }
        default boolean brightness(Zone zone, int level) { return false; }
    }

    // Worker confined. A replacement idle frame can change level without resending RGB.
    private final class Dimmer {
        final Zone zone;
        int base, applied, color = -1;
        volatile boolean restoreFailed;

        Dimmer(Zone zone) { this.zone = zone; }

        boolean set(int percent, long id) {
            if (percent == 100) return restore();
            int normal = base == 0 ? sink.playback(zone) : base;
            if (normal < 1 || normal > 100 || id != generation) return false;
            int target = Math.max(1,(normal * percent + 50) / 100);
            if (target == normal) return restore();
            if (target == applied) return true;
            if (!sink.brightness(zone,target)) return false;
            base = normal;
            applied = target;
            return true;
        }

        boolean restore() {
            if (base == 0) return true;
            int current = sink.playback(zone);
            restoreFailed = !sink.brightness(zone,current >= 1 && current <= 100 ? current : base);
            if (!restoreFailed) base = applied = 0;
            return !restoreFailed;
        }

        void leave() {
            color = -1;
            restore();
        }
    }
    private final Dimmer leftLevel = new Dimmer(Zone.KNOB), rightLevel = new Dimmer(Zone.STRIP);

    boolean restoreFailed() { return leftLevel.restoreFailed || rightLevel.restoreFailed; }
    interface Listener { void accept(String message, int color, boolean done); }
    private final ScheduledThreadPoolExecutor worker = new ScheduledThreadPoolExecutor(1);
    private final Sink sink;
    private ScheduledFuture<?> task;
    private volatile long generation;
    private long nextNanos;
    private int knob = -1, strip = -1;

    Output(Sink sink) {
        this.sink = sink;
        worker.setRemoveOnCancelPolicy(true);
    }

    synchronized void stop() {
        cancelFrame();
        // Never cancel a queued restoration, even if playback has no cover or changes again.
        if (!worker.isShutdown()) worker.execute(() -> {
            leftLevel.leave();
            rightLevel.leave();
        });
    }

    private void cancelFrame() {
        generation++;
        if (task != null) task.cancel(false);
    }

    synchronized void close() {
        stop();
        worker.shutdown();
    }

    synchronized void start(Zone zone, int left, int right, int duration, int test, Listener listener) {
        stop();
        long id = generation;
        long pause = test >= 0 ? SWEEP_PAUSE_NANOS : MANUAL_PAUSE_NANOS;
        class Frame implements Runnable {
            int fromKnob, fromStrip;
            int previousA = -1, previousB = -1;
            long start;
            @Override public void run() {
                if (id != generation) return;
                long now = System.nanoTime();
                if (now < nextNanos) {
                    schedule(this, id, nextNanos-now);
                    return;
                }
                if (start == 0) {
                    start = now;
                    fromKnob = knob;
                    fromStrip = strip;
                }
                float t = duration == 0 ? 1 : Math.min(1, (now-start)/(duration*1_000_000f));
                if (test < 0 && (zone == Zone.STRIP || fromKnob < 0)
                        && (zone == Zone.KNOB || fromStrip < 0)) t = 1;
                int a = command(fromKnob, left, t), b = command(fromStrip, right, t);
                String message = "";
                boolean ok = true;
                if (zone != Zone.STRIP && previousA != a) {
                    previousA = a;
                    message = sink.write(Zone.KNOB, a);
                    ok = message.equals("Knob sent");
                    knob = ok ? known(a) : -1;
                }
                if (zone != Zone.KNOB && previousB != b && id == generation) {
                    previousB = b;
                    String result = sink.write(Zone.STRIP, b);
                    boolean sent = result.equals("Strip sent");
                    strip = sent ? known(b) : -1;
                    ok &= sent;
                    message += (message.isEmpty() ? "" : "  ·  ") + result;
                }
                if (!message.isEmpty()) nextNanos = System.nanoTime() + pause;
                if (message.isEmpty()) message = "Sequence complete";
                if (id != generation) return;
                boolean done = !ok || t >= 1;
                listener.accept(message, known(zone == Zone.STRIP ? b : a), done);
                if (!done) schedule(this, id, pause);
            }

            int command(int from, int to, float t) {
                if (test >= 0) return Lights.rgb(Colors.sample(test, t));
                if (from < 0 || to < 0x1000000 || t >= 1) return to;
                return Lights.rgb(Colors.mix(from, to & 0xffffff, t));
            }
        }
        schedule(new Frame(), id, 0);
    }

    synchronized void idle(Idle left, Idle right, Listener listener) {
        cancelFrame();
        long id = generation;
        class Frame implements Runnable {
            @Override public void run() {
                if (id != generation) return;
                long now = System.nanoTime();
                if (now < nextNanos) {
                    schedule(this, id, nextNanos-now);
                    return;
                }
                boolean ok = true;
                String message = "";
                if (!left.enabled) leftLevel.color = -1;
                if (!right.enabled) rightLevel.color = -1;
                if (left.enabled && leftLevel.color != left.color) {
                    message = sink.write(Zone.KNOB, Lights.rgb(left.color));
                    ok = message.equals("Knob sent");
                    knob = leftLevel.color = ok ? left.color : -1;
                }
                if (right.enabled && rightLevel.color != right.color && ok && id == generation) {
                    String result = sink.write(Zone.STRIP, Lights.rgb(right.color));
                    ok = result.equals("Strip sent");
                    strip = rightLevel.color = ok ? right.color : -1;
                    message += (message.isEmpty() ? "" : "  ·  ") + result;
                }
                if (!message.isEmpty()) nextNanos = System.nanoTime() + MANUAL_PAUSE_NANOS;
                if (id != generation) return;
                boolean a = leftLevel.set(left.enabled && leftLevel.color == left.color ? left.percent : 100,id);
                if (id != generation) return;
                boolean b = rightLevel.set(right.enabled && rightLevel.color == right.color ? right.percent : 100,id);
                if (id != generation) return;
                if (ok && (!a || !b)) message = (!a && !b ? "Both lights" : !a ? "Knob" : "Strip")
                        + " · brightness unavailable";
                listener.accept(ok && a && b ? "Idle mode" : message, -1, true);
            }
        }
        schedule(new Frame(), id, 0);
    }

    private synchronized void schedule(Runnable frame, long id, long nanos) {
        if (id == generation && !worker.isShutdown())
            task = worker.schedule(frame, nanos, TimeUnit.NANOSECONDS);
    }

    private static int known(int command) {
        if (command >= 0x1000000) return command & 0xffffff;
        return command < Colors.FACTORY.length ? Colors.FACTORY[command] : -1;
    }
}
