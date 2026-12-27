"""Replay guide §10.1 on the actual image and distinguish dump evidence from assumptions."""
from pathlib import Path
import runpy
import sys
import unittest

api = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-m6-audio-profiles.py"))
stock, fallback = api["STOCK"], api["FALLBACK"]


class PolicyTest(unittest.TestCase):
    def test_hashes(self):
        for path in [stock, fallback]:
            for change in [{path: files[path] + b" "}, {}]:
                other = fallback if path == stock else stock
                with self.assertRaises(ValueError):
                    api["profiles"]({other: files[other], **change})

    def test_source(self):
        for path in (stock, fallback):
            line = " Config source: " + path
            self.assertEqual(api["selected"](line + "\n 48000"), path)
            with self.assertRaises(ValueError):
                api["selected"](line + "\n" + line)
        for bad in ("", "69937 48000", "Config source: /unknown"):
            with self.assertRaises(ValueError):
                api["selected"](bad)

    def test_profiles(self):
        policies = api["profiles"](files)
        main, basic = policies[stock], policies[fallback]
        rates = tuple(base << power for power in range(5) for base in (44100, 48000))
        for name in ("primary output", "raw"):
            self.assertEqual(main[name], [("AUDIO_FORMAT_PCM_16_BIT", rates[:6])])
            self.assertEqual(basic[name], [("AUDIO_FORMAT_PCM_16_BIT", (48000,))])
        self.assertCountEqual(main["deep_buffer"], [
            ("AUDIO_FORMAT_PCM_" + fmt, rates)
            for fmt in ("16_BIT", "8_24_BIT", "32_BIT", "FLOAT")])
        self.assertEqual(basic["deep_buffer"], [("AUDIO_FORMAT_PCM_24_BIT_PACKED", rates[:2])])
        self.assertEqual([fmt for fmt, _ in main["direct_pcm"]],
                         ["AUDIO_FORMAT_DSD_16_BIT", "AUDIO_FORMAT_DSD_32_BIT"])
        self.assertNotIn("direct_pcm", basic)
        self.assertEqual(main["compressed_offload"], [])
        self.assertEqual(len(basic["compressed_offload"]), 4)


if __name__ == "__main__":
    files = api["load"](Path(sys.argv.pop(1)))
    unittest.main()
