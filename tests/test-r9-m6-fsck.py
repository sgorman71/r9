"""Build synthetic ext4 controls on Linux or verify checker output from ARM64."""
import gzip
import hashlib
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

# (version, contents mode, filename mode, flags, dummy descriptor byte)
BASE = (1, 127, 4, 0, 23)
ICE = (1, 127, 4, 16, 23)
MATCH = {
    "same": (BASE, BASE),
    "marked": (ICE, ICE),
    "inherited": (BASE, ICE),
    "reverse": (ICE, BASE),
}
MISMATCH = {
    "descriptor": (BASE, (1, 127, 4, 16, 24)),
    "flags": (BASE, (1, 127, 4, 17, 23)),
    "otherbits": ((1, 127, 4, 1, 23), (1, 127, 4, 17, 23)),
    "mode": (BASE, (1, 1, 4, 16, 23)),
    "aes": ((1, 1, 4, 0, 23), (1, 1, 4, 16, 23)),
    "filenames": ((1, 127, 6, 0, 23), (1, 127, 6, 16, 23)),
    "version": ((2, 127, 4, 0, 23), (2, 127, 4, 16, 23)),
}


def directories(tree):
    if not tree:
        for name, pair in {**MATCH, **MISMATCH}.items():
            yield "/" + name, pair[0]
            yield "/" + name + "/abcdefghijklmnop", pair[1]
        return
    aes = (1, 1, 4, 0, 23)
    for name, pair in [("same", (BASE, BASE)), ("marked", (ICE, ICE)),
                       ("r9", (BASE, ICE)), ("aes", (aes, aes)), ("plain", (aes, aes))]:
        parent = "/" + name
        yield parent, pair[0]
        children = [parent + "/" + str(i) * 16 for i in range(1, 4)]
        for path in children:
            yield path, pair[1]
        for i in range(4, 8):
            yield children[-1] + "/" + str(i) * 16, pair[1]


def fixture(output, tree):
    with tempfile.TemporaryDirectory() as tmp:
        image = Path(tmp) / "controls"
        subprocess.run(["mke2fs", "-q", "-t", "ext4", "-b", "4096", "-I", "256", "-N", "4096", "-O",
                        "encrypt,^metadata_csum,^64bit,^orphan_file", str(image), "4096"],
                       check=True, stdout=subprocess.DEVNULL)
        commands, contexts = [], []
        for path, policy in directories(tree):
            version, mode, names, flags, descriptor = policy
            header = bytes([version, mode, names, flags])
            ref = bytes([descriptor]) * (8 if version == 1 else 16)
            nonce = bytes([len(contexts) + 1]) * 16
            context = header + (b"" if version == 1 else bytes(4)) + ref + nonce
            contexts.append(context)
            file = "ctx" + str(len(contexts))
            (Path(tmp) / file).write_bytes(context)
            commands.extend(["mkdir " + path, f"ea_set -f {file} {path} security.c",
                             f"sif {path} flags 0x80800"])
        subprocess.run(["debugfs", "-w", str(image)], cwd=tmp, text=True, check=True,
                       input="\n".join(commands) + "\n", stdout=subprocess.DEVNULL)
        data = bytearray(image.read_bytes())
        # debugfs can create security.c (index 6). Change just its namespace
        # to encryption (index 9) in these disposable, checksum-free inodes.
        if int.from_bytes(data[4104:4108], "little") != 34:
            raise ValueError("unexpected inode table location")
        for context in contexts:
            if data.count(context) != 1:
                raise ValueError("unexpected synthetic context")
            pos = data.index(context)
            inode = pos - pos % 256
            entry = inode + 164
            if (data[entry:entry+2] != b"\x01\x06" or data[entry+16:entry+20] != b"c\0\0\0"
                    or entry + int.from_bytes(data[entry+2:entry+4], "little") != pos):
                raise ValueError("unexpected debugfs inode layout")
            data[entry+1] = 9
        with output.open("xb") as stream:
            stream.write(gzip.compress(data, mtime=0))


if __name__ == "__main__" and sys.argv[1:2] == ["--fixture"]:
    fixture(Path(sys.argv[2]), tree=False)
    fixture(Path(sys.argv[3]), tree=True)
    sys.exit(0)

M = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/r9-m6-fsck.py"))
LAB = None
if __name__ == "__main__" and len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
    LAB = Path(sys.argv.pop())


class Checker(unittest.TestCase):
    def test_reject_wrong_build(self):
        with self.assertRaises(ValueError):
            M["corrected"](bytes(353352))

    def test_reject_wrong_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample"
            path.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                M["build"](path, path.with_suffix(".raw"))
            self.assertEqual(list(path.parent.iterdir()), [path])


@unittest.skipIf(LAB is None, "supply guest lab path for integration tests")
class Guest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = (LAB / "guest.log").read_text()
        if "END-TESTS" not in text:
            raise ValueError("incomplete ARM64 run")
        cls.tree, cls.controls = text.split("SUITE=controls")
        cls.tree = cls.tree.split("SUITE=trial")[1]

    def test_guest_binary(self):
        original = (LAB / "root/a14/system/bin/e2fsck").read_bytes()
        fixed = (LAB / "root/fixed/system/bin/e2fsck").read_bytes()
        self.assertEqual(M["corrected"](original), fixed)
        stock = "f28e713a2dadc506fd36a63a34a75117a20bfd2ec36afd66c9545d0eccefee88"
        for image in ("a12", "a14", "fixed"):
            binary = (LAB / "root" / image / "system/bin/e2fsck").read_bytes()
            digest = hashlib.sha256(binary).hexdigest()
            if image == "a12":
                self.assertEqual(digest, stock)
            self.assertIn("===" + image + "\n" + digest, self.tree)
            if image != "a12":
                self.assertIn("===" + image + "\n" + digest, self.controls)
        self.assertEqual(hashlib.sha256(fixed).hexdigest(), M["PATCHED"])
        with self.assertRaises(ValueError):
            M["corrected"](fixed)

    def test_guest_policies(self):
        log = self.controls
        hashes = re.findall(r"([0-9a-f]{64}) +/tmp/test", log)
        self.assertEqual(len(hashes), 2)
        self.assertEqual(len(set(hashes)), 1)
        for label in ("a14", "fixed"):
            section = log.split("===" + label + "\n")[1].split("===")[0]
            failures = set(re.findall(r"Encrypted entry .*? in /([a-z]+) .*different encryption policy", section))
            expected = set(MISMATCH)
            if label == "a14":
                expected.update(["inherited", "reverse"])
            self.assertEqual(failures, expected)
            self.assertRegex(section, rf"inode=11 links= +{len(expected) + 2}\n")
            self.assertEqual(section.count("Connect to /lost+found? yes"), len(expected))
            self.assertIn("result=1\n", section)
            self.assertIn("second=0\n", section)

    def test_guest_tree(self):
        log = self.tree
        hashes = re.findall(r"([0-9a-f]{64}) +/tmp/test", log)
        self.assertEqual(len(hashes), 9)
        self.assertEqual(len(set(hashes)), 1)
        for label in ("a12", "a14", "fixed"):
            section = log.split("===" + label + "\n")[1].split("===")[0]
            for phase in ("clean", "dirty", "forced"):
                result = section.split("PHASE=" + phase + "\n")[1].split("PHASE=")[0]
                moved = label == "a14" and phase != "clean"
                links = {int(i): int(n) for i, n in re.findall(r"inode=(\d+) links=\s*(\d+)", result)}
                self.assertEqual(links, {11: 5 if moved else 2, 12: 5, 20: 5,
                                         28: 2 if moved else 5, 31: 6, 36: 5, 44: 5})
                self.assertEqual(result.count("Connect to /lost+found? yes"), 3 if moved else 0)
                self.assertIn(f"result={int(moved or phase == 'dirty')}\n", result)
                self.assertIn(f"second={4 if label == 'a14' and phase == 'clean' else 0}\n", result)


if __name__ == "__main__":
    unittest.main()
