package com.android.server.audio;

import android.media.AudioSystem;
import android.os.Handler;
import android.os.FileUtils;
import android.provider.Settings;
import java.util.Set;

public class R9StockTest {
    static Set<Integer> route = Set.of(8);
    static final Handler handler = new Handler();
    static int resetCount;
    static final R9StockAudio audio = new R9StockAudio(handler, null, () -> route,
            device -> { assert device == 8; resetCount++; });

    static void expect(String trace) {
        handler.drain();
        assert AudioSystem.trace.equals(trace) : AudioSystem.trace + " expected " + trace;
        AudioSystem.trace = "";
    }
    static void change(int level) {
        int token = audio.request(8, level * 10);
        audio.dispatch(token, () -> audio.applied(3, 8, level, 1200, false));
    }
    public static void main(String[] args) {
        String zero = "r9_local=0,0;";
        audio.start();
        audio.applied(3, 8, 120, 1200, false);
        expect(zero);
        assert Settings.Secure.mode == 3 && resetCount == 1;
        for (int gain = 0; gain < 5; gain++) {
            Settings.Secure.gain = gain;
            change(90);
            expect(zero);
            for (int i = 1; i <= 120; i++) {
                change(i);
                expect("r9_local=" + i + "," + gain + ";");
            }
            change(0);
            expect(zero);
        }
        Settings.Secure.gain = 0;
        change(3);
        audio.request(8, 40);
        expect("");
        int old = audio.request(8, 40);
        audio.applied(3, 8, 4, 1200, false);
        audio.request(8, 40);
        audio.dispatch(old, () -> audio.applied(3, 8, 4, 1200, false));
        expect("");
        change(121);
        expect(zero);
        change(3);
        audio.applied(3, 8, 0, 1200, true);
        expect(zero);
        audio.applied(3, 8, 0, 1200, true);
        change(1);
        expect(zero + "r9_local=1,0;");
        change(10);
        audio.invalidate();
        change(20);
        expect("");
        audio.reconnected();
        audio.applied(3, 8, 20, 1200, false);
        expect(zero);
        for (int mode : new int[]{2, 4, -1}) {
            FileUtils.mode = mode;
            audio.reset();
            change(2);
            expect("");
            assert Settings.Secure.mode == (mode == 2 ? 2 : -1);
        }
        FileUtils.mode = 3;
        for (Set<Integer> devices : java.util.List.of(Set.of(2), Set.of(8, 2), Set.of(128))) {
            route = devices;
            change(1);
            expect("");
        }
        route = Set.of(8);
        audio.reset();
        expect(zero);
        audio.applied(2, 8, 10, 1200, false);
        audio.applied(3, 8, 1, 1200, false);
        expect("");
        Settings.Secure.gain = 5;
        change(1);
        expect(zero);
        Settings.Secure.gain = 0;
        AudioSystem.status = -1;
        change(1);
        expect("r9_local=1,0;");
        AudioSystem.status = 0;
        change(2);
        expect(zero);
        change(3);
        audio.reset();
        expect(zero);
        assert R9StockAudio.key(1).equals("output_mod_pre");
        assert R9StockAudio.key(0).equals("output_mode_po_pre");
    }
}
