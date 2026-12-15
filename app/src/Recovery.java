package io.github.sgorman71.rgblab;

final class Recovery {
    static boolean supported(String model, String build) {
        return "FiiO R9".equals(model) && ("eng.FiiO.20260625.025021".equals(build)
                || "eng.FiiO.20241105.121144".equals(build));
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
