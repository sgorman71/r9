"""Host-only checks for the policy rebase and private overlay."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
tool = runpy.run_path(str(ROOT / "scripts/r9-candidate.py"))
policy = tool["POLICY"]
fixture = Path(sys.argv.pop(1)).resolve() if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else None
compiler = Path(sys.argv.pop(1)).resolve() if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else None


class Unit(unittest.TestCase):
    def test_inheritance(self):
        original = "(typeattributeset domain (old new))\n(typeattributeset deny (not (old)))\n"
        parent = "(typeattributeset domain (old))\n(typeattributeset deny (not (old)))\n"
        self.assertEqual(tool["inherited"](original, parent),
                         "(typeattributeset domain (new))\n(typeattributeset deny (not (old)))\n")

    def test_link_loop(self):
        with self.assertRaisesRegex(ValueError, "link loop"):
            tool["resolve"]("/bin/a", {"/bin/a": "b", "/bin/b": "a"})

    def test_public_boundary(self):
        public = "(typeattribute audio_31_0)\n(allow legacy foo (file (read)))\n"
        bridge = tool["public_api"](public, "")
        self.assertIn("(typeattribute audio_31_0)", bridge)
        self.assertNotIn("(allow ", bridge)


@unittest.skipUnless(fixture, "supply candidate output directory")
class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((fixture / "report.json").read_text())

    def test_integrity(self):
        for path, digest in self.report["sha256"].items():
            self.assertEqual(tool["file_hash"](fixture / path), digest)
        args = self.report["arguments"]
        self.assertNotIn("-N", args)
        self.assertFalse(self.report["integrated_guest_ready"])
        self.assertTrue((fixture / "candidate.policy").stat().st_size)

    def test_assertions(self):
        def assertions(name):
            text = (fixture / name).read_text()
            self.assertNotIn("(typepermissive ", text)
            return Counter(re.sub(r"r9_attr_(\d+)", r"base_typeattr_\1", line)
                           for line in text.splitlines() if line.startswith("(neverallow"))

        for name in policy["inputs"]("gsi-ext-product"):
            if name.endswith("plat_pub_versioned.cil"):
                continue
            if name.startswith("gsi/") or "/mapping/" in name:
                self.assertIn(name, self.report["arguments"])
            else:
                replacement = name.replace("stock/", "candidate/")
                self.assertIn(replacement, self.report["arguments"])
                self.assertTrue(assertions(name))
                self.assertEqual(assertions(name), assertions(replacement))
        self.assertEqual(len(self.report["removed_atfwd"]), 4)

    def test_services(self):
        services = self.report["services"]
        self.assertEqual(len(services), 13)
        contexts = (fixture / "file_contexts.fragment").read_text().splitlines()
        for service in services:
            path = service["executable"]
            self.assertIn(path, self.report["staged_sha256"])
            self.assertFalse((fixture / "overlay" / path[1:]).stat().st_mode & 0o111)
            matches = [label for pattern, label in map(str.split, contexts) if re.fullmatch(pattern, path)]
            self.assertEqual(matches, ["u:object_r:" + service["staged_type"] + ":s0"])
        changed = {path for path, digest in self.report["stock_sha256"].items()
                   if self.report["staged_sha256"][path] != digest}
        self.assertEqual(changed, {"/system/bin/fiio_uninit", "/system/bin/fiio_uac2.sh",
                                   "/system/bin/fiio_set_uac2_params.sh"})
        self.assertEqual(set(self.report["native"]), {"logsystem", "tinymix"})
        self.assertEqual(tool["verify_access"](fixture, services), self.report["access"])

    def test_usb_mixer(self):
        # Run only these reviewed USB scripts, with tinymix replaced by a shell function.
        pins = {
            "set_uac2_params": "39ae5b701255dc3e0edf56d006999bfa4a3d906454bfd3ebec5c13d541602b24",
            "start_uac2": "c635c9d83474deb9bba75c2fa85961bbf6de543e8b571722e029b51d90177b44",
            "stop_uac2": "072a44b870ad414dcac41d22702803460e43ae773a9f9109215d7eb0873158c4",
            "uac2": "59676664a1f08486dfbd0ca4a001181db1e04bbdf209c9ffd6ff2a4a9075f3cd",
        }

        def replay(name, *args, status=0):
            data = (fixture / "overlay/system/bin" / f"fiio_{name}.sh").read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), pins[name])
            stub = r"""tinymix() { printf 'CALL'; printf '\t%s' "$@"; printf '\n'; }
"""
            result = subprocess.run(["/bin/sh", "-c", stub + data.decode(), name, *map(str, args)],
                                    env={"PATH": "/dev/null"}, text=True, capture_output=True, timeout=3)
            self.assertEqual(result.returncode, status, result.stderr)
            return [line.split("\t")[1:] for line in result.stdout.splitlines() if line.startswith("CALL\t")]

        enable = "PRI_MI2S_RX Audio Mixer MultiMedia1"
        self.assertEqual(replay("start_uac2"), [[enable, "1"]])
        self.assertEqual(replay("stop_uac2"), [[enable, "0"]])
        rates = (32000, 44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000, 705600, 768000)
        for index, rate in enumerate(rates, 2):
            params = [["PRIM_MI2S_RX SampleRate", str(index)], ["PRIM_MI2S_RX Format", "0"],
                      ["PRIM_MI2S_RX Channels", "3"]]
            self.assertEqual(replay("set_uac2_params", rate), params)
            for selector in range(6):
                params[0][1] = str(index - 2 if selector == 4 and rate in (176400, 352800, 705600) else index)
                params[1][1] = str(min(selector, 4))
                expected = [["-D", "2", *pair] for pair in params + [[enable, "1"]]]
                self.assertEqual(replay("uac2", rate, selector, 2), expected)

        for args in ((), (12345, 0, 2), (44100, 99, 2), (44100, 1, -1), (48000, 0, 32),
                     (48000, 0, ""), (48000, 0, "2 3"), (48000, 0, 2, 3)):
            self.assertEqual(replay("uac2", *args, status=2), [])
        for args in ((), (12345,), (44100, 1)):
            self.assertEqual(replay("set_uac2_params", *args, status=2), [])

    @unittest.skipUnless(compiler, "supply pinned compiler to run negative control")
    def test_conflicting_grant_rejected(self):
        self.assertEqual(tool["file_hash"](compiler), policy["COMPILER"])
        with tempfile.TemporaryDirectory(dir=fixture.parent) as tmp:
            bad = Path(tmp) / "bad.cil"
            bad.write_text("(allow atfwd default_prop_31_0 (property_service (set)))\n")
            args = self.report["arguments"].copy()
            args[args.index("-o") + 1] = str(Path(tmp) / "bad.policy")
            proc = subprocess.run([compiler, *args, bad], cwd=fixture, text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={"LC_ALL": "C"})
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("neverallow check failed", proc.stdout)
            self.assertIn(f"allow at {bad}:1", proc.stdout)


if __name__ == "__main__":
    unittest.main()
