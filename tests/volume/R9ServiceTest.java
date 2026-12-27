package com.android.server.audio;

import android.os.HwBinder;
import android.os.IHwBinder;
import android.os.RemoteException;
import java.util.ArrayList;
import java.util.List;

public class R9ServiceTest {
    private static final class Fixture implements R9VolumeSession.Interlock {
        boolean closed = true;
        boolean local = true;
        boolean music = true;
        boolean reject;
        boolean disconnect;
        boolean loseAck;
        boolean staleUnmute;
        boolean powered = true;
        int level = 33;
        int gain = 2;
        int opens;
        final List<String> writes = new ArrayList<>();
        final List<Runnable> queue = new ArrayList<>();
        final R9VolumeSession session = new R9VolumeSession(this, () -> local,
                new R9Primary(this::died));

        public boolean closedFor(int epoch) { return powered && closed; }
        public boolean ownsLocalMusic(int epoch) { return music; }
        public boolean trustedEncoder(int id) { return id == 7; }
        public boolean trustedPath(String path, boolean selector) {
            return path.equals(selector ? "/selector" : "/jack");
        }
        private void died() { session.died(); }

        Fixture() {
            IHwBinder device = (code, request, reply, flags) -> {
                assert closed && local && flags == 0;
                assert request.token.equals("android.hardware.audio@6.0::IDevice");
                int arg = request.readInt32();
                reply.writeInt32(0);
                switch (code) {
                    case 2:
                        assert arg == 0 || gain == 0;
                        if (disconnect && arg != 0) throw new RemoteException();
                        writes.add("v" + arg);
                        // Model a stale driver worker firing after the gate check.
                        if (arg != 0 && staleUnmute) closed = false;
                        level = arg;
                        if (arg != 0 && loseAck) throw new RemoteException();
                        break;
                    case 3:
                        assert arg == 2 && level == 0;
                        gain = request.readInt32();
                        assert gain == 0 && request.readInt32() == 0 && request.readInt32() == 0;
                        writes.add("low");
                        break;
                    case 4:
                        assert arg == 2 || arg == 4;
                        reply.writeInt32(arg == 4 ? level : gain);
                        reply.writeInt32(0);
                        reply.writeInt32(0);
                        if (reject) reply.fail = true;
                        break;
                    default: throw new AssertionError();
                }
                assert request.data.isEmpty();
            };
            HwBinder.factory = (code, request, reply, flags) -> {
                assert code == 2 && flags == 0 && request.data.isEmpty();
                assert request.token.equals("android.hardware.audio@6.0::IDevicesFactory");
                opens++;
                reply.writeInt32(0);
                reply.device = device;
            };
        }

        void boot() {
            assert session.observe("change", "/selector", "3", null, null) == 0;
            int epoch = session.observe("change", "/jack", null, "8", "8");
            assert epoch > 0;
            session.run(epoch, 0, 0);
        }

        boolean key(int key, int action, long time, boolean cancelled) {
            return session.key(7, key == 24 ? 115 : 114, key, action, 0,
                    cancelled, false, time, (epoch, delta, stamp) ->
                            queue.add(() -> session.run(epoch, delta, stamp)));
        }

        void click(int key, long time) {
            assert key(key, 0, time, false);
            assert queue.isEmpty();
            assert key(key, 1, time + 1, false);
            assert queue.size() == 1;
        }
    }

    public static void main(String[] args) {
        if (!R9ServiceTest.class.desiredAssertionStatus()) throw new AssertionError();
        Fixture f = new Fixture();
        R9Primary boundary = new R9Primary(f::died);
        assert boundary.transact(2, 0) == 0;
        assert boundary.transact(3, 2) == 0;
        assert boundary.transact(2, 120) == 0;
        for (int invalid : new int[]{-1, 121, 255, 1200}) {
            assert boundary.transact(2, invalid) < 0 && f.level == 120;
        }
        f = new Fixture();
        f.boot();
        assert f.writes.equals(List.of("v0", "low"));
        f.click(24, 1);
        f.queue.remove(0).run();
        f.click(25, 3);
        f.queue.remove(0).run();
        assert f.writes.equals(List.of("v0", "low", "v1", "v0")) && f.opens == 1;
        for (String mode : List.of("0", "1", "2", "4", "03", "bad")) {
            f = new Fixture();
            assert f.session.observe("change", "/selector", mode, null, null) == 0;
            assert f.session.observe("change", "/jack", null, "8", "8") == 0;
            assert !f.key(24, 0, 1, false) && f.opens == 0;
        }
        for (int i = 0; i < 13; i++) {
            f = new Fixture();
            f.boot();
            f.click(24, 1);
            switch (i) {
                case 0: f.session.died(); break;
                case 1: f.closed = false; break;
                case 2: f.local = false; break;
                case 3: f.session.observe("change", "/selector", "2", null, null); break;
                case 4: f.session.observe("change", "/jack", null, "0", "0"); break;
                case 5: f.session.observe("change", "/jack", null, "10", "8"); break;
                case 6: f.session.observe("change", "/wrong", "3", null, null); break;
                case 7: f.gain = 2; break;
                case 8: f.reject = true; break;
                case 9: f.disconnect = true; break;
                case 10: f.session.observe("remove", "/jack", null, "8", "8"); break;
                case 11: f.music = false; break;
                case 12: android.os.SystemClock.now = 300; break;
                default: throw new AssertionError();
            }
            f.queue.remove(0).run();
            assert f.level == 0 && f.opens == 1 && !f.key(24, 0, 4, false);
        }
        f = new Fixture();
        f.boot();
        assert !f.session.key(7,115,24,0,0,false,true,5,null);
        assert !f.session.key(9,115,24,0,0,false,false,6,null);
        assert f.key(24, 0, 7, false) && f.key(24, 1, 8, true);
        assert f.queue.isEmpty();
        f = new Fixture();
        f.boot();
        assert f.key(24,0,9,false) && f.key(24,1,8,false) && f.queue.isEmpty();
        f = new Fixture();
        f.closed = false;
        f.boot();
        assert f.opens == 0 && f.writes.isEmpty();
        android.os.SystemClock.now = 10;
        // A transport error after applying a raise leaves the hardware state
        // ambiguous. The current bridge retires the session without a retry.
        f = new Fixture();
        f.boot();
        f.loseAck = true;
        f.click(24, 1);
        f.queue.remove(0).run();
        assert f.level == 1 && f.closed && !f.key(24, 0, 5, false);
        assert f.writes.equals(List.of("v0", "low", "v1"));

        // Counterexample, not a safety pass. A sampled gate can reopen
        // inside a write. No later Java check can prevent that exposure.
        f = new Fixture();
        f.boot();
        f.staleUnmute = true;
        f.click(24, 1);
        f.queue.remove(0).run();
        assert !f.closed && f.level == 1 && !f.key(24, 0, 5, false);
        System.out.println("REPRODUCED: stale unmute during write and lost acknowledgement");

        // State changes before a queued detent must revoke the session.
        for (boolean powerLoss : List.of(true, false)) {
            f = new Fixture();
            f.boot();
            f.click(24, 1);
            if (powerLoss) f.powered = false;
            else f.closed = false;
            f.queue.remove(0).run();
            f.powered = f.closed = true;
            assert f.writes.equals(List.of("v0", "low")) && !f.key(24, 0, 5, false);
        }
        f = new Fixture();
        f.boot();
        assert f.key(24, 0, 1, false) && f.key(24, 1, 300, false) && f.queue.isEmpty();
        f = new Fixture();
        R9AudioBridge.start(new android.os.Handler(), () -> true);
        android.os.UEventObserver.UEvent event = new android.os.UEventObserver.UEvent();
        event.put("ACTION", "change");
        event.put("DEVPATH", "/selector");
        event.put("OUTPUT_TYPE", "3");
        android.os.UEventObserver.current.onUEvent(event);
        event.remove("OUTPUT_TYPE");
        event.put("DEVPATH", "/jack");
        event.put("HEADSET_STATE", "8");
        event.put("HEADSET_TYPE", "8");
        android.os.UEventObserver.current.onUEvent(event);
        assert !R9AudioBridge.consume(new android.view.KeyEvent(), false);
        R9AudioBridge.serverDied();
        assert f.opens == 0 && f.writes.isEmpty();
        System.out.println("PASS: worker, primary, zero/Low, paired keys, routes, faults and absent gate");
    }
}
