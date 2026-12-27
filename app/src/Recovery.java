package io.github.sgorman71.rgblab;

import java.io.FileInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

final class Recovery {
    static final String CANDIDATE = "r9-a14-candidate.1";

    static boolean supported(String model, String build) {
        return supported(model,build,CANDIDATE.equals(build) && candidateMarker());
    }

    static boolean supported(String model, String build, boolean candidateMarker) {
        return "FiiO R9".equals(model) && ("eng.FiiO.20260625.025021".equals(build)
                || "eng.FiiO.20241105.121144".equals(build)
                || (CANDIDATE.equals(build) && candidateMarker));
    }

    private static boolean candidateMarker() {
        byte[] expected = (CANDIDATE + "\n").getBytes(StandardCharsets.US_ASCII);
        byte[] actual = new byte[expected.length];
        try (FileInputStream stream = new FileInputStream("/system/etc/r9-candidate-id")) {
            int offset = 0;
            while (offset < actual.length) {
                int count = stream.read(actual,offset,actual.length-offset);
                if (count < 0) return false;
                offset += count;
            }
            return stream.read() == -1 && Arrays.equals(expected,actual);
        } catch (IOException | SecurityException denied) {
            return false;
        }
    }

    static String identity(String model, String build, String slot, int boot) {
        if (!supported(model,build)) return "";
        if ("_a".equals(slot) || "_b".equals(slot)) return build + slot;
        return boot < 0 ? "" : build + "/boot/" + boot;
    }

    static boolean verified(String identity, String saved) {
        return !identity.isEmpty() && identity.equals(saved);
    }

    static boolean resume(boolean enabled, boolean verified, boolean granted) {
        return enabled && verified && granted;
    }
}
