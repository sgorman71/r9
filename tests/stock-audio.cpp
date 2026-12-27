#include "../scripts/audio-guest/stock-control.h"
#include <cassert>
#include <string>

int main() {
    r9::Request req{};
    for (std::string bad : {"", "r9_local=121,0", "r9_local=01,1", "r9_local=1,5",
                            "r9_local=-1,0", "r9_local=12,0;", "r9_local=1,0;other=1"})
        assert(!r9::parse(bad.data(), bad.size(), req));
    for (unsigned level = 0; level <= 120; ++level) {
        for (unsigned gain = 0; gain < 5; ++gain) {
            auto text = "r9_local=" + std::to_string(level) + "," + std::to_string(gain);
            assert(r9::parse(text.data(), text.size(), req));
            assert(req.level == level && req.gain == gain);
            int steps = 0;
            for (int fault = -1; fault < steps; ++fault) {
                unsigned volume = 55, grade = (gain + 1) % 5;
                int count = 0;
                bool ok = r9::apply(req, [&](unsigned op, unsigned arg) -> int {
                    if (count++ == fault) return -1;
                    if (op == 2) {
                        assert(!arg || grade == gain);
                        volume = arg;
                    } else if (op == 3) {
                        assert(!volume);
                        grade = arg;
                    } else {
                        assert(op == 4 && (arg == 2 || arg == 4));
                        return arg == 2 ? grade : volume;
                    }
                    return 0;
                });
                if (fault < 0) {
                    assert(ok && volume == level && grade == gain);
                    steps = count;
                } else assert(!ok);
            }
        }
    }
    // When the gain already matches, never toggle it. Simulate the DAC
    // accepting the write but losing the response and check the zero request.
    for (bool lost : {false, true}) {
        unsigned level = 0;
        bool result = r9::apply({1, 0}, [&](unsigned op, unsigned arg) -> int {
            if (op == 4) return arg == 2 ? 0 : level;
            assert(op == 2);
            level = arg;
            return lost && arg ? -1 : 0;
        });
        assert(result != lost && level == (lost ? 0u : 1u));
    }
}
