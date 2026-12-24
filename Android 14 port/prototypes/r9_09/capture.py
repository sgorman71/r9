"""Collect read-only R9 information. All files are created on the computer."""

from pathlib import Path
import argparse, re, subprocess


def capture(root, serial=None):
    root.mkdir(exist_ok=False)
    adb = ["adb"] + (["-s", serial] if serial else [])

    def read(label, command):
        # All remote commands are fixed except validated integer card indices.
        r = subprocess.run(adb + ["shell", command], capture_output=True, timeout=90)
        (root / (label + ".txt")).write_bytes(r.stdout)
        if r.stderr or r.returncode:
            (root / (label + ".err")).write_bytes(
                f"status={r.returncode}\n".encode() + r.stderr
            )
        print(label, r.returncode, len(r.stdout))
        return r.stdout.decode(errors="replace")

    cards = read("r9-cards", "cat /proc/asound/cards")
    nodes = read("r9-snd", "ls -l /dev/snd")
    read("r9-pcm", "cat /proc/asound/pcm")
    read(
        "r9-build",
        "getprop ro.build.display.id; getprop ro.board.platform; getprop ro.boot.product.vendor.sku",
    )
    indices = set(re.findall(r"^\s*(\d{1,2})\s+\[", cards, re.M))
    indices.update(re.findall(r"controlC(\d{1,2})\b", nodes))
    for card in sorted(map(int, indices or {"0"})):
        read(f"r9-mixer-{card}", f"tinymix -D {card} -t -a")
        read(f"r9-codecs-{card}", f"ls -l /proc/asound/card{card}/codecs")
        # A single quoted selector is a read. Never append a value.
        for slug, name in [
            ("cvd", "CVD Version"),
            ("mi2s-rate", "PRIM_MI2S_RX SampleRate"),
            ("mi2s-format", "PRIM_MI2S_RX Format"),
            ("mi2s-channels", "PRIM_MI2S_RX Channels"),
            ("dai", "Backend DAI Name Table"),
            ("app", "App Type Config"),
            ("weight", "AudStr 0 ChMixer Weight Ch 1"),
        ]:
            read(f"r9-{slug}-{card}", f"tinymix -D {card} -t -a '{name}'")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--serial")
    p.add_argument("--out", type=Path, default=Path("r9-capture"))
    args = p.parse_args()
    capture(args.out, args.serial)
