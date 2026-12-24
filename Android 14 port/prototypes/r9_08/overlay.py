"""Stage a limited set of audio configuration inputs from the local beta."""

from pathlib import Path
from dissect.extfs import ExtFS
import sys, hashlib

v = ExtFS((Path(sys.argv[1]) / "vendor.img").open("rb"))
dest = Path("extras/vendor/etc")
dest.mkdir(parents=True, exist_ok=True)
lines = v.get("/build.prop").open().read().decode().splitlines()
props = [
    line
    for line in lines
    if "=" in line
    and not line.startswith("#")
    and (
        "audio." in line.split("=")[0]
        or line.startswith(("ro.board.platform=", "ro.product.board="))
    )
]
Path("extras/audio.props").write_text("\n".join(props) + "\n")
for name, node in sorted(v.get("/etc").listdir().items()):
    if name.endswith(".xml") and name.startswith(
        ("mixer_paths", "audio_", "sound_trigger", "snd_")
    ):
        data = node.open().read()
        (dest / name).write_bytes(data)
        print(hashlib.sha256(data).hexdigest(), name)
