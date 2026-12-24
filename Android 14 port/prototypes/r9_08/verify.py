"""Check observations, including the expected unsuccessful initializations."""

from collections import Counter
from pathlib import Path
import re

if not __debug__:
    raise RuntimeError("Run with Python assertions enabled")
for case in ("baseline", "expanded", "usb", "named", "no-loader"):
    raw = Path(case + ".txt").read_text()
    assert (
        "RTLD_NOW HMI id=audio" in raw
        and "adev_open: enter" in raw
        and "platform_init: enter" in raw
    ), case
    assert (
        "ARM64 pid=" in raw and "R9 ARM32 host" in raw and "finished client=" in raw
    ), case
    if case in ("baseline", "expanded", "usb"):
        assert (
            "openPrimaryDevice Result=1 device=0" in raw
            and "factory transport=0" in raw
        ), case
        assert (
            "Unable to find correct sound card" in raw
            and "finished client=0 host=15" in raw
        ), case
    if case == "baseline":
        assert "TRACE loaded" not in raw
        assert "audio.primary.default.so" in raw
    else:
        assert "PROP beta ro.product.board=sdm660" in raw
        assert "DLOPEN /vendor/lib/libqti_vndfwk_detect.so loaded" in raw
    if case == "expanded":
        for card in range(8):
            for n in [1, 40]:
                assert f"ALSA /dev/snd/controlC{card} n={n} fd=-1 errno=2" in raw
    if case == "usb":
        assert "Unsupported target QEMU USB Audio" in raw
    if case in ("named", "no-loader"):
        assert "MODEL card name QEMU USB Audio -> sdm660-tavil-snd-card" in raw
        assert "Loading mixer file: /vendor/etc/mixer_paths_tavil.xml" in raw
        controls = Counter(
            re.findall("audio_route Control '([^']+)' doesn't exist", raw)
        )
        assert controls
        if case == "named":
            assert "DLOPEN libacdbloader.so loaded" in raw
            assert "CVD Version" in raw and "ACDB initialization failed" in raw
            assert "Fatal signal 11" in raw and "factory transport=-32" in raw
            print(
                "missing mixer control names",
                len(controls),
                "mentions",
                sum(controls.values()),
            )
            Path("controls.tsv").write_text(
                "mentions\tcontrol\n"
                + "".join(f"{n}\t{k}\n" for k, n in sorted(controls.items()))
            )
        else:
            assert "DLOPEN libacdbloader.so failed" in raw
            assert (
                "openPrimaryDevice Result=0 device=1" in raw
                and "initCheck Result=0" in raw
            )
            assert "invalid pthread_t" in raw
    compact = []
    for line in raw.splitlines():
        if any(
            k in line
            for k in (
                "ARM64 pid=",
                "R9 ARM32 host",
                "HMI id=",
                "TRACE loaded",
                "ro.product.board=",
                "DLOPEN ",
                "ALSA /dev/snd/",
                "adev_open:",
                "platform_init:",
                "unsupported target",
                "Unsupported target",
                "MODEL card",
                "CVD Version",
                "ACDB initialization",
                "Fatal signal",
                "factory transport=",
                "openPrimaryDevice Result=",
                "initCheck Result=",
                "pthread_join",
                "finished client=",
                "Backend DAI Name Table",
                "App Type Config",
                "spkr_prot_feature_init: dlsym",
                "hdmi_passthrough_feature_init: dlsym",
                "retry_num 40",
                "snd_card_name:",
                "acph_deinit",
                "server exited",
                "ACDB RTAC",
            )
        ):
            if "libsndcardparser.so" in line and any(
                "libsndcardparser.so" in l for l in compact
            ):
                continue
            compact.append(line)
    Path(case + ".excerpt").write_text("\n".join(compact) + "\n")
    print(case, "observations verified")
