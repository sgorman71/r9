"""Check complete R9-09 console logs. No hardware access."""
from pathlib import Path
import re
import sys


def verify(mode, path):
    log = Path(path).read_text(errors="replace")
    stock = mode in ("full", "stockstream")
    fmq = mode in ("stream", "stockstream", "missing")
    pcm = fmq and mode != "missing"
    if mode not in ("full", "isolated", "stream", "stockstream", "missing"):
        raise ValueError(mode)

    def count(s, token, n):
        got = s.count(token)
        if got != n:
            raise ValueError(f"{token!r} expected {n}, got {got}")

    count(log, "finished client=0 host=15", 1)
    for token in ("MODEL rejected", "PCM invalid", "PCM unknown", "FAIL line",
                  "ACDB initialization failed", "server exited", "client error"):
        count(log, token, 0)
    count(log, "invalid pthread", 3 if stock else 0)
    count(log, "MODEL join valid_id=0 caller=/vendor/lib/libcirrusspkrprot.so+0x2493",
          3 if stock else 0)
    count(log, "BEGIN cycle ", 3)
    for epoch, rate in enumerate((44100, 96000, 44100), 1):
        section = log.split(f"BEGIN cycle {epoch}\n")[1].split(f"END cycle {epoch}\n")
        if len(section) != 2:
            raise ValueError(f"cycle {epoch} incomplete")
        s = section[0]
        for token in ("openPrimaryDevice Result=0 device=1", "initCheck Result=0",
                      "device close Result=0", " live=0\n",
                      "MODEL set type=39 index=0 bytes=412 nonzero=220 checksum=7be5d4a6"):
            count(s, token, 1)
        for action in ("allocate", "release"):
            count(s, "MODEL " + action, 27 if stock else 26)
        count(s, "PASS FMQ", int(fmq))
        count(s, "PCM verify", 3 if pcm else 0)
        if mode == "missing":
            count(s, "pcmC0D13p fd=-1", 3)
        if pcm:
            count(s, "PCM prefix frames=7680 nonzero=0", 3)
            count(s, f"PCM params channels=4 rate={rate} formatMask=4 period=240 count=2", 3)
            for i in range(3):
                packet = (epoch - 1) * 3 + i + 1
                count(s, f"PCM verify packet={packet} rate={rate} samples=1024 mismatches=0\n", 1)
            for t in (11, 12, 15, 16, 21):
                if len(re.findall(f"MODEL set type={t} index=0 ", s)) < 3:
                    raise ValueError(f"missing playback calibration {t}")
    print(mode, "matched", "9216 exact samples" if pcm else "no verified samples",
          "reopen warnings", log.count("need to reopen device"),
          "invalid joins", log.count("invalid pthread"))


if __name__ == "__main__":
    verify(*sys.argv[1:])
