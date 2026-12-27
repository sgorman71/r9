package io.github.sgorman71.rgblab;

import java.util.Arrays;

public final class RecoveryTest {
    public static void main(String[] args) {
        String v = "eng.FiiO.20260625.025021";
        String key = Recovery.identity("FiiO R9",v,"_b",44);
        assert Recovery.verified(key,Recovery.identity("FiiO R9",v,"_b",45));
        assert !Recovery.verified(key,Recovery.identity("FiiO R9",v,"_a",44));
        assert !Recovery.verified(key,Recovery.identity("FiiO R9","eng.FiiO.20241105.121144","_b",44));
        assert !Recovery.verified("", "");
        assert Recovery.identity("other",v,"_b",44).isEmpty();
        assert Recovery.supported("FiiO R9","r9-a14-candidate.2",true);
        assert !Recovery.supported("FiiO R9","r9-a14-candidate.1",true);
        assert !Recovery.supported("FiiO R9",Recovery.CANDIDATE,false);
        assert !Recovery.supported("other",Recovery.CANDIDATE,true);
        assert !Recovery.supported("FiiO R9","generic-android-14",true);
        assert !Recovery.supported("FiiO R9",Recovery.CANDIDATE + ".unknown",true);
        assert Recovery.supported("FiiO R9",v,false);
        assert !Recovery.verified(Recovery.identity("FiiO R9",v,"",44),Recovery.identity("FiiO R9",v,"",45));
        for (int i=0;i<8;i++) assert Recovery.resume((i&1)!=0,(i&2)!=0,(i&4)!=0) == (i==7);
        int[] art = new int[10000];
        Arrays.fill(art,0xff010101);
        Arrays.fill(art,8000,9400,0xff0077ff);
        Arrays.fill(art,9400,9999,0xffff5500);
        art[9999] = 0xff00ff00;
        Tuning.Palette p = Tuning.extract(art);
        assert p.raw[0] == 0x010101;
        assert p.filtered[0] == 0x0077ff && p.filtered[3] == 0xff5500;
        assert p.filtered[1] == 0x0077ff;
        assert Tuning.tune(0,20,100,100,100,100)==0x333333;
        assert Tuning.tune(0xff0000,0,0,100,100,100)==0xffffff;
        assert Tuning.tune(0xffffff,0,100,50,120,0)==0x80ff00;
        assert Tuning.tune(0x2356ac,0,100,100,100,100)==0x2356ac;
        assert Tuning.extract(new int[]{0xffcccccc}).filtered[3]==0xcccccc;
        System.out.println("PASS: boot, slot, build, access, neutral filtering, secondary, floor and gains");
    }
}
