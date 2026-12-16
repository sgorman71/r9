package io.github.sgorman71.rgblab;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import static io.github.sgorman71.rgblab.Lights.Zone;

/** One pending frame. A later request always replaces unfinished work. */
final class Output {
    private static final long SWEEP_PAUSE_NANOS = 50_000_000L;
    private static final long MANUAL_PAUSE_NANOS = 100_000_000L;

    interface Sink { String write(Zone zone, int command); }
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
        stop();
        long id = generation;
        class Frame implements Runnable {
            long start;
            int previousA = -1, previousB = -1;
            @Override public void run() {
                if (id != generation) return;
                long now = System.nanoTime();
                if (now < nextNanos) {
                    schedule(this, id, nextNanos-now);
                    return;
                }
                if (start == 0) start = now;
                long elapsed = (now-start)/1_000_000L;
                int a = left.sample(elapsed), b = right.sample(elapsed);
                boolean ok = true, wrote = false;
                String message = "";
                if (left.enabled && previousA != a) {
                    previousA = a;
                    message = sink.write(Zone.KNOB, Lights.rgb(a));
                    ok = message.equals("Knob sent");
                    knob = ok ? a : -1;
                    wrote = true;
                }
                if (right.enabled && previousB != b && ok && id == generation) {
                    previousB = b;
                    String result = sink.write(Zone.STRIP, Lights.rgb(b));
                    ok = result.equals("Strip sent");
                    strip = ok ? b : -1;
                    message += (message.isEmpty() ? "" : "  ·  ") + result;
                    wrote = true;
                }
                if (wrote) nextNanos = System.nanoTime() + SWEEP_PAUSE_NANOS;
                if (id != generation) return;
                boolean done = !ok || !(left.enabled && left.sweep || right.enabled && right.sweep);
                if (wrote || done) listener.accept(ok ? "Idle mode" : message, -1, done);
                if (!done) schedule(this, id, SWEEP_PAUSE_NANOS);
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
