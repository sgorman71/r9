"""Compare the pinned M4 service paths with the virt control and a framework capture."""
import hashlib
import json
import mmap
from pathlib import Path
import re
import runpy
import sys
import unittest

scripts = Path(__file__).resolve().parents[1] / "scripts"
parts = runpy.run_path(str(scripts / "r9-partitions.py"))
services = runpy.run_path(str(scripts / "r9-services.py"))
summarize = runpy.run_path(str(scripts / "framework-guest/report.py"))["summarize"]
stage, images, control, guest = map(Path, sys.argv[1:])
rc = "/vendor/etc/init/hw/init.fiio.common.rc"
contexts = "/system/etc/selinux/plat_service_contexts"
targets = {"activity": "activity_service", "package": "package_service",
           "media.audio_flinger": "audioserver_service", "media.audio_policy": "audioserver_service"}


def lifecycle(log, name):
    """Return each matching start with its exit, without crediting unmatched exits."""
    events = []
    pending = {}
    for line in log.splitlines():
        if f"'{name}'" not in line:
            continue
        start = re.search(r"init: \.\.\. started service '(\w+)' has pid (\d+)\b", line)
        end = re.search(r"init: Service '(\w+)' \(pid (\d+)\) (exited with status|received signal) (\d+)\b", line)
        if start and start[1] == name:
            pending[start[2]] = len(events)
            events.append((start[2], None))
        elif end and end[1] == name and end[2] in pending:
            events[pending.pop(end[2])] = (end[2], f"{end[3]} {end[4]}")
    return events


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        parts["check"](stage)
        cls.bindings = json.loads((stage / "bindings.json").read_text())
        wanted = {rc, contexts}
        for spec in cls.bindings.values():
            wanted.add(spec["executable"])
            wanted.update(spec["commands"])
            wanted.update(item["source"] for item in spec["commands"].values())
        cls.files = {}
        manifest = parts["verified"](images / "SHA256SUMS",
            "672f068399f94a3b0d34eddd2098656259908d56416d5da007c545368ecbd836")
        for row in manifest.read_text().splitlines():
            digest, filename = row.split()
            image = parts["verified"](images / filename, digest)
            if image.stem not in ("system", "vendor"):
                continue
            with image.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                fs = parts["M"]["Ext4"](mm)
                for key, meta, inode in parts["entries"](fs):
                    path = key if image.stem == "system" else "/vendor" + key
                    if path in wanted:
                        cls.files[path] = meta, fs.content(inode)

    def executable(self, path, label):
        meta, data = self.files[path]
        self.assertEqual(meta[0] >> 12, 8, path)
        self.assertTrue(meta[0] & 0o111, path)
        self.assertEqual(meta[3]["selinux"].rstrip(b"\0"), f"u:object_r:{label}:s0".encode(), path)
        return data

    def test_bindings(self):
        init = self.files[rc][1].decode()
        templates = services["scripts"]()
        self.assertEqual(set(self.bindings), set(templates))
        for name, spec in self.bindings.items():
            with self.subTest(service=name):
                path = spec["executable"]
                self.assertEqual(self.executable(path, name + "_exec"), templates[name].encode())
                self.assertIn(f"\nservice {name} {path}\n", init)
                for trigger in spec["triggers"]:
                    if trigger.startswith("property:"):
                        self.assertIn(f"\non {trigger}\n    start {name}\n", init)
                for command, info in spec["commands"].items():
                    meta, data = self.files[command]
                    if meta[0] >> 12 == 10:
                        command = str(Path(command).parent / data.decode())
                        self.assertEqual(command, info["source"])
                    binary = self.executable(command, info["label"])
                    self.assertEqual(hashlib.sha256(binary).hexdigest(), info["sha256"], command)

    def test_control_and_guest(self):
        baseline = summarize(control.read_bytes())
        raw = guest.read_bytes()
        result = summarize(raw)
        self.assertEqual(baseline["profile"], "virt")
        self.assertEqual(result["profile"], "virtual")
        for report in (baseline, result):
            self.assertTrue(report["observed"]["vndk31_mounted"])
        for name in services["SERVICES"]:
            trigger = next(t for t in self.bindings[name]["triggers"] if t.startswith("property:fiio."))
            self.assertIn(trigger.split("=")[0].split(":")[1], baseline["rejected_fiio_triggers"])
        self.assertFalse(result["rejected_fiio_triggers"])
        self.assertTrue(result["observed"]["fiio_stop_dispatched"])
        for endpoint, label in targets.items():
            self.assertRegex(self.files[contexts][1].decode(),
                             rf"(?m)^{re.escape(endpoint)}[ \t]+u:object_r:{label}:s0[ \t]*$")
            self.assertIn(endpoint, result["binder_services_seen"])
        text = raw.decode(errors="replace")
        for name in ("r9_factory_probe", "numservice", *services["SERVICES"]):
            events = lifecycle(text, name)
            print(name, events or "no start observed")
            if name in ("r9_factory_probe", "numservice", services["FACTORY"]):
                self.assertTrue(events, name)
            for pid, status in events:
                self.assertEqual(status, "exited with status 0", (name, pid))
        # Service discovery and clean exits are not a receipt for a Binder call.

    def test_unrelated_exit_does_not_complete_start(self):
        trace = """init: ... started service 'output_logs' has pid 21
init: Service 'output_logs' (pid 22) exited with status 0
init: Service 'numservice' (pid 21) exited with status 0
"""
        self.assertEqual(lifecycle(trace, "output_logs"), [("21", None)])
        trace += "init: Service 'output_logs' (pid 21) received signal 6\n"
        self.assertEqual(lifecycle(trace, "output_logs"), [("21", "received signal 6")])


if __name__ == "__main__":
    unittest.main(argv=sys.argv[:1])
