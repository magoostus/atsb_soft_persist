"""Offline regression tests. No unit, network access or root account required."""
from pathlib import Path
import copy
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dl32 as d

MAC = "02:53:3d:01:02:03"


class Device:
    def __init__(self):
        self.age = 300
        self.ip = "192.0.2.20"
        self.mac = MAC
        self.p = d.default(MAC)
        self.p["step"][0] = 3
        self.writes = 0
        self.phantom = self.fault = False
        self.uni = set()

    def read(self):
        return copy.deepcopy(self.p), self.age, self.phantom, self.uni.copy()

    def apply(self, live, want, uni):
        self.writes += 1
        if self.fault:
            self.p["step"][1] = 19
            raise TimeoutError("connection interrupted")
        self.p = copy.deepcopy(want)


class Cases(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"stage.json"
        self.box = Device()
        self.mon = d.Watch()
        self.t = 1000
        for p in (patch.object(d, "boot_time", lambda: self.t),
                  patch.object(d.time, "sleep", lambda _: None),
                  patch.object(d, "Box", return_value=self.box)):
            p.start()
            self.addCleanup(p.stop)
        self.cli("add stage 192.0.2.20")
        self.cli("arm stage")
        self.tick(0)

    def cli(self, cmd):
        args = d.parser().parse_args(["--dir", self.tmp.name]+cmd.split())
        buf = io.StringIO()
        with redirect_stdout(buf):
            d.command(args)
        return buf.getvalue()

    def record(self):
        return d.load(self.path)

    def tick(self, seconds=5):
        self.t += seconds
        self.box.age += seconds
        self.mon.tick(self.path, self.record(), self.box)

    def reboot(self, age=4):
        self.box.age = age
        self.box.p = d.default(MAC)
        self.tick(0)

    def test_no_disk_churn(self):
        before = self.path.stat().st_mtime_ns
        for _ in range(120):
            self.tick()
        self.assertEqual(before, self.path.stat().st_mtime_ns)
        self.assertEqual(0, self.box.writes)

    def test_boot_then_reconnect(self):
        self.reboot()
        self.assertEqual(0, self.box.writes)
        self.tick()
        self.assertEqual(1, self.box.writes)
        self.assertEqual(3, self.box.p["step"][0])
        self.tick(130)
        self.mon = d.Watch()
        self.tick()
        self.assertEqual(1, self.box.writes)

    def test_new_server_and_new_stagebox(self):
        self.mon = d.Watch()
        with patch.object(d, "HOST", "another_host_boot"):
            self.reboot(36)
            self.tick()
        self.assertEqual(1, self.box.writes)

    def test_same_boot_restart_no_forced_recall(self):
        self.reboot()
        self.tick()
        self.box.p = d.default(MAC)
        self.mon = d.Watch()
        for _ in range(5):
            self.tick()
        self.assertEqual(1, self.box.writes)
        self.assertEqual(3, self.record()["settings"]["step"][0])

    def test_no_late_restore(self):
        self.reboot(91)
        self.tick()
        self.tick()
        self.assertEqual(0, self.box.writes)
        self.assertEqual(3, self.record()["settings"]["step"][0])

    def test_no_recall_after_early_edit(self):
        self.reboot()
        self.box.p["name"] = "Edited"
        self.tick()
        self.box.p = d.default(MAC)
        self.tick()
        self.tick()
        self.assertEqual(0, self.box.writes)

    def test_phantom_inhibits_auto(self):
        self.box.phantom = True
        self.reboot()
        self.tick()
        self.box.phantom = False
        self.tick()
        self.tick()
        self.assertEqual(0, self.box.writes)
        self.assertEqual(self.record()["settings"]["p48"], dict.fromkeys(d.INPUTS, 0))

    def test_pause(self):
        self.cli("pause stage")
        self.reboot()
        self.tick()
        self.assertEqual(0, self.box.writes)

    def test_reconnect_new_mix_held(self):
        self.box.p["step"][1] = 8
        self.tick(66)
        for _ in range(4):
            self.tick()
        self.assertEqual(1, self.record()["settings"]["step"][1])
        self.assertEqual(0, self.box.writes)

    def test_stable_change_and_history(self):
        self.box.p["step"][1] = 11
        self.tick()
        self.box.p["step"][1] = 12
        self.tick()
        self.tick()
        self.assertEqual(1, self.record()["settings"]["step"][1])
        self.tick()
        self.assertEqual(12, self.record()["settings"]["step"][1])
        self.assertEqual(1, len(self.record()["history"]))
        for i in range(13):
            self.box.p["step"][1] = i
            self.cli("save stage")
        self.assertEqual(d.KEEP, len(self.record()["history"]))

    def test_preset_preview_and_undo(self):
        self.cli("snapshot stage set1")
        self.box.p["step"][1] = 10
        self.cli("save stage")
        self.assertIn("Preview", self.cli("restore stage --preset set1"))
        self.assertEqual(0, self.box.writes)
        self.cli("restore stage --preset set1 --apply")
        self.assertEqual(1, self.box.p["step"][1])
        self.cli("restore stage --previous 1 --apply")
        self.assertEqual(10, self.box.p["step"][1])

    def test_interrupted_recall_cannot_poison_profile(self):
        self.reboot()
        self.box.fault = True
        with self.assertRaises(TimeoutError):
            self.tick()
        self.assertEqual("hold", self.record()["mode"])
        self.mon = d.Watch()
        for _ in range(5):
            self.tick()
        with self.assertRaises(d.Error):
            self.cli("arm stage")
        self.assertEqual(1, self.record()["settings"]["step"][1])
        self.box.fault = False
        self.cli("restore stage --apply")
        self.assertEqual("paused", self.record()["mode"])

    def test_unicast_guard(self):
        self.box.uni.add("4")
        self.box.p["groups"].pop("5")
        with self.assertRaises(d.Error):
            self.cli("restore stage --apply")
        self.assertEqual(0, self.box.writes)

    def test_torn_write(self):
        old = self.path.read_bytes()
        self.box.p["step"][0] = 0
        with patch.object(d.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.cli("save stage")
        self.assertEqual(old, self.path.read_bytes())

    def test_invalid_record(self):
        item = self.record()
        item["settings"]["step"] = [1]*31
        self.path.write_text(json.dumps(item))
        with self.assertRaises(d.Error):
            self.cli("restore stage --apply")
        self.assertEqual(0, self.box.writes)

    def test_bad_inputs(self):
        for k, v in [("name", "-a"), ("rate", 96000), ("priority1", 255), ("latency_us", 7),
                     ("p48", [1]*32), ("inputs", ["x"]*32), ("step", [True]*32),
                     ("step", [20]*32), ("routes", [[None, "x"]]*16),
                     ("groups", {str(i): [1]*8 for i in range(1, 8)}),
                     ("groups", {"0": [1]})]:
            with self.subTest(k=k), self.assertRaises(d.Error):
                d.validate(dict(d.default(MAC), **{k:v}))
        for s in ("../a", ".abc", "", "x/y"):
            with self.assertRaises(d.Error):
                d.alias(s)


class Network(unittest.TestCase):
    def test_uptime_without_extra_requests(self):
        box = d.Box("192.0.2.1", MAC)
        box.identify = lambda: None
        box.channels = lambda tx: (d.default(MAC)["inputs" if tx else "outputs"], [None]*16)
        box.flows = lambda: (d.default(MAC)["groups"], set())
        box.arc = lambda *args: bytes(10)+b"DL32-010203\0"
        paths = []
        val = dict(d.default(MAC), label=d.LABEL, locked=0, nets=[2, 0], p48=[0]*32)
        box.http = lambda url: paths.append(url) or val
        for seconds in (9, 4294967, 4294968, 10000000, 2147483647):
            val["uptime_s"] = seconds
            self.assertEqual(box.read()[1], seconds)
        self.assertEqual(paths, ["/s"]*5)

    def test_bad_uptime_never_substitutes_a_boot(self):
        box = d.Box("192.0.2.1", MAC)
        box.http = lambda path: self.fail("Retired endpoint on new firmware")
        for v in (None, -1, 2147483648, False, 1.5, "5"):
            with self.assertRaises(d.Error):
                box.uptime(dict(label=d.LABEL, uptime_s=v))
        with self.assertRaises(d.Error):
            box.uptime(dict(label="unknown", uptime_s=5))

    def test_legacy_transition(self):
        box = d.Box("192.0.2.1", MAC)
        box.http = lambda url: {"spi": "0000001e" + "0"*184} if url == "/i" else {}
        self.assertEqual(30, box.uptime(dict(label=d.LEGACY_LABEL)))

    def test_mac_mismatch(self):
        box = d.Box("192.0.2.1", MAC)
        box.arc = lambda *args: bytes(12)+bytes.fromhex("02533dfffe000102")+bytes(12)
        with self.assertRaisesRegex(d.Error, "mismatch"):
            box.identify()

    def test_zero_and_full_gain(self):
        self.assertEqual([d.gain(i) for i in (0, 1, 2, 19)], ["-2.5", "0", "2.5", "45"])

    def test_gain_only_change_never_writes_phantom(self):
        box = d.Box("192.0.2.1", MAC)
        writes = []
        box.identify = lambda: None
        box.http = lambda path, method: writes.append(path) or {"label": d.LABEL}
        old = d.default(MAC)
        with patch.object(d.time, "sleep", lambda _: None):
            box.apply(old, dict(old, step=[19]*32), set())
        self.assertEqual(writes, [f"/gain/{i}/45" for i in range(1, 33)])

    def test_incomplete_flow_reply(self):
        box = d.Box("192.0.2.1", MAC)
        box.arc = lambda *args: bytes(10)+bytes([8, 1])+bytes(16)
        with self.assertRaises(d.Error):
            box.flows()

    def test_service_single_instance_and_shutdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = [sys.executable, "-I", "-B", str(Path(d.__file__).resolve()), "--dir", tmp, "run"]
            child = subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True)
            try:
                self.assertIn("running", child.stderr.readline())
                again = subprocess.run(cmd, timeout=4, capture_output=True, text=True)
                self.assertEqual(1, again.returncode)
                self.assertIn("Another instance", again.stderr)
                child.send_signal(signal.SIGTERM)
                self.assertEqual(0, child.wait(timeout=5))
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
                child.stderr.close()


if __name__ == "__main__":
    unittest.main()
