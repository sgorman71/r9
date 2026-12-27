// Internal R9 primary-device request. No register numbers or caller-selected
// HAL operation IDs on the AudioSystem parameter interface.
#pragma once
namespace r9 {
struct Request {
    unsigned level;
    unsigned gain;
};

constexpr char prefix[] = "r9_local=";
inline bool parse(const char* data, unsigned long size, Request& request) {
    constexpr unsigned start = sizeof(prefix) - 1;
    if (size < start + 3 || size > start + 5) return false;
    for (unsigned i = 0; i < start; ++i) if (data[i] != prefix[i]) return false;
    if (data[start] == '0' && size > start + 3) return false;
    unsigned level = 0;
    for (unsigned i = start; i < size - 2; ++i) {
        if (data[i] < '0' || data[i] > '9') return false;
        level = level * 10 + (data[i] - '0');
    }
    const unsigned gain = data[size - 1] - '0';
    if (data[size - 2] != ',' || gain > 4 || level > 120) return false;
    request = {level, gain};
    return true;
}

// The same object owns every operation, including readback. Never retry a raise.
template<class Call>
bool apply(Request request, Call call) {
    if (request.level > 120 || request.gain > 4) return false;
    const auto volume = [&](unsigned value) {
        return call(2, value) == 0 && call(4, 4) == static_cast<int>(value);
    };
    // Mute remains possible even if the gain query fails.
    if (!request.level && !volume(0)) return false;
    int gain = call(4, 2);
    if (gain < 0 || gain > 4) {
        if (request.level) (void)volume(0);
        return false;
    }
    if (gain != static_cast<int>(request.gain)) {
        if (request.level && !volume(0)) return false;
        if (call(3, request.gain) != 0 || call(4, 2) != static_cast<int>(request.gain)
                || call(4, 4) != 0) return false;
    }
    if (!request.level) return true;
    if (volume(request.level)) return true;
    (void)volume(0);
    return false;
}
}
