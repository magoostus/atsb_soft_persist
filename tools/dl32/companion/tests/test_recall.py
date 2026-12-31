"""Offline DL32 companion tests. All network operations are simulated."""
import contextlib
import io
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dl32 as d

MAC = "02:53:3d:01:02:03"
IP = "192.0.2.21"


class BoxTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "stage.json"
        self.box = d.Box(IP, MAC)
        self.s = dict(d.default(MAC), locked=0, label=d.LABEL, nets=[2, 2],
                      uptime_s=321, p48=[0]*32, state=[0]*16, ways=[0]*16,
                      rx_samples=[0]*16, rx_fpp=[0]*16)
        self.now = 501
        self.aut = d.Watch()
        self.calls = []
        self.broken = False
        self.name = "DL32-Stage"
        self.box.http = self.http
        self.box.identify = lambda: None
        self.box.arc = self.arc
        self.box.channels = lambda tx: ((self.s["inputs"], []) if tx else
                                         (self.s["outputs"], self.s["routes"]))
        self.box.flows = lambda: (self.s["groups"], set())
        for m in (patch.object(d, "Box", return_value=self.box),
                  patch.object(d, "boot_time", lambda: self.now),
                  patch.object(d.time, "sleep", lambda _: None)):
            m.start()
            self.addCleanup(m.stop)
        self.cli("add stage " + IP)
        self.cli("arm stage")

    def arc(self, code, body=b""):
        if code == 0x1002:
            return bytes(10)+self.name.encode()+b"\0"
        self.assertEqual(code, 0x1001)
        self.name = body.rstrip(b"\0").decode()

    def http(self, path, method="GET"):
        if method == "PUT":
            self.calls.append(path)
            if self.broken:
                raise TimeoutError("simulated failure")
            _, field, n, val = path.split("/")
            self.assertEqual(field, "48v")
            self.assertIn(val, ("off", "on?confirm=yes"))
            self.s["p48"][int(n)-1] = int(val != "off")
        elif path == "/d":
            return dict(ip=[192, 0, 2, 22])
        else:
            self.assertEqual(path, "/s")
        return self.s

    def cli(self, command):
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            d.command(d.parser().parse_args(["--dir", str(self.root)] + command.split()))
            return stream.getvalue()

    def tick(self):
        self.now += 5
        self.s["uptime_s"] += 5
        r = d.load(self.path)
        self.aut.tick(self.path, r, d.enrolled(r))

    def boot(self):
        self.s.update(p48=[0]*32, uptime_s=0)
        self.name = d.default(MAC)["name"]
        self.tick()
        self.tick()

    def legacy(self, saved=None):
        r = d.load(self.path)
        r["format"] = 1
        r["settings"].pop("p48")
        if saved:
            r["settings"]["p48"] = saved
            r["phantom_channels"] = sorted(map(int, saved))
        d.write_file(self.path, r)

    def saved(self):
        return d.load(self.path)["settings"]["p48"]

    def test_enrollment_captures_every_input_and_does_not_write(self):
        self.path.unlink()
        self.s["p48"] = [0, 1]*16
        self.cli("add stage "+IP)
        self.assertEqual(self.saved(), dict(zip(d.INPUTS, [0, 1]*16)))
        self.assertEqual(d.load(self.path)["mode"], "paused")
        self.assertIn("48 V saved 32/32", self.cli("list"))
        self.assertFalse(self.calls)

    def test_automatic_capture_and_cold_boot_recall(self):
        self.tick()
        self.s["p48"][:3] = [1, 0, 1]
        self.s["p48"][31] = 1
        self.tick()
        self.tick()
        self.assertEqual(sum(self.saved().values()), 0)
        self.tick()
        self.assertEqual(d.powered(self.saved()), "1,3,32")
        self.assertFalse(self.calls)
        self.boot()
        self.assertEqual(self.name, "DL32-Stage")
        self.assertEqual(self.calls, [f"/48v/{ch}/on?confirm=yes" for ch in (1, 3, 32)])
        self.assertIn("recalled "+d.load(self.path)["recalled"], self.cli("list"))
        self.assertIn("Dante DL32-Stage", self.cli("list"))
        self.assertIn("Settings match", self.cli("status stage"))
        self.tick()
        self.assertEqual(len(self.calls), 3)

    def test_save_and_restore_all_32(self):
        self.s["p48"] = [1]*32
        self.cli("save stage")
        self.assertEqual(self.saved(), dict.fromkeys(d.INPUTS, 1))
        self.boot()
        self.assertEqual(self.calls, [f"/48v/{i}/on?confirm=yes" for i in range(1, 33)])
        self.assertEqual(self.s["p48"], [1]*32)

    def test_off_is_saved_even_when_otherwise_default(self):
        self.name = d.default(MAC)["name"]
        self.s["p48"][31] = 1
        self.cli("save stage")
        self.tick()
        self.s["p48"][31] = 0
        for _ in range(3):
            self.tick()
        self.assertEqual(self.saved(), dict.fromkeys(d.INPUTS, 0))
        self.boot()
        self.assertFalse(self.calls)

    def test_legacy_capture_when_other_settings_match(self):
        self.legacy()
        self.s["p48"][5] = 1
        self.assertIn("Legacy profile", self.cli("status stage"))
        self.assertEqual(d.load(self.path)["format"], 1)
        self.tick()
        self.assertEqual(d.load(self.path)["format"], 2)
        self.assertEqual(self.saved()["6"], 1)
        self.assertEqual(len(self.saved()), 32)
        self.assertFalse(self.calls)
        self.boot()
        self.assertEqual(self.calls, ["/48v/6/on?confirm=yes"])

    def test_legacy_mismatch_never_adopts_or_forces_without_consent(self):
        self.legacy({"1": 1})
        self.s["p48"][7] = 1
        for _ in range(5):
            self.tick()
        self.assertEqual(self.saved(), {"1": 1})
        self.assertFalse(self.calls)
        self.cli("restore stage --apply")
        self.assertEqual(self.calls, ["/48v/1/on?confirm=yes"])
        self.assertEqual(d.powered(self.saved()), "1,8")
        self.assertNotIn("phantom_channels", d.load(self.path))

    def test_partial_legacy_profile_at_boot(self):
        self.legacy({"1": 0, "32": 1})
        self.boot()
        self.assertEqual(self.calls, ["/48v/32/on?confirm=yes"])
        self.assertEqual(d.powered(self.saved()), "32")
        self.assertEqual(len(self.saved()), 32)

    def test_legacy_profile_on_fresh_boot_only_reapplies_known_settings(self):
        self.legacy()
        self.boot()
        self.assertEqual(self.name, "DL32-Stage")
        self.assertFalse(self.calls)
        self.assertEqual(self.saved(), dict.fromkeys(d.INPUTS, 0))

    def test_old_preset_without_48v_leaves_live_power_untouched(self):
        self.legacy()
        d.write_file(self.root/"presets"/"stage"/"old.json",
                     dict(mac=MAC, settings=d.load(self.path)["settings"], saved=d.stamp()))
        self.s["p48"][0] = 1
        self.cli("restore stage --preset old --apply")
        self.assertEqual(self.saved()["1"], 1)
        self.assertFalse(self.calls)

    def test_snapshot_preview_history_off_then_on_only_differences(self):
        self.s["p48"][0] = self.s["p48"][16] = 1
        self.cli("snapshot stage first")
        self.s["p48"][0] = 0
        self.s["p48"][31] = 1
        self.cli("save stage")
        preview = self.cli("restore stage --preset first")
        self.assertIn("p48 input 01", preview)
        self.assertIn("p48 input 32", preview)
        self.assertNotIn("p48 input 17", preview)
        self.assertFalse(self.calls)
        self.cli("restore stage --preset first --apply")
        self.assertEqual(self.calls, ["/48v/32/off", "/48v/1/on?confirm=yes"])
        self.cli("restore stage --previous 1 --apply")
        self.assertEqual(self.calls[2:], ["/48v/1/off", "/48v/32/on?confirm=yes"])
        self.assertEqual(d.powered(self.saved()), "17,32")

    def test_lock_or_restart_blocks_48v(self):
        before = dict.fromkeys(d.INPUTS, 0)
        mark = d.marker(321)
        for age, locked in ((321, 1), (4, 0)):
            self.s.update(uptime_s=age, locked=locked)
            with self.assertRaises(d.Error):
                self.box.power(before, {**before, "1": 1}, mark)
        self.assertFalse(self.calls)

    def test_partial_failure_holds(self):
        self.s["p48"][2] = 1
        self.cli("save stage")
        self.broken = True
        with self.assertRaises(TimeoutError):
            self.boot()
        self.assertEqual(d.load(self.path)["mode"], "hold")
        self.tick()
        self.assertEqual(len(self.calls), 1)

    def test_manual_power_at_start_blocks_autorestore(self):
        self.s.update(p48=[1]*32, uptime_s=0)
        self.name = d.default(MAC)["name"]
        self.tick()
        self.s["p48"] = [0]*32
        for _ in range(3):
            self.tick()
        self.assertEqual(self.name, d.default(MAC)["name"])
        self.assertFalse(self.calls)

    def test_bad_or_incomplete_profile_is_rejected(self):
        full = dict.fromkeys(d.INPUTS, 0)
        for bad in ({}, {"1": 1}, {**full, "1": True}, {**full, "32": 2}, {**full, "33": 0}):
            with self.assertRaises(d.Error):
                d.validate(dict(d.default(MAC), p48=bad))
        r = d.load(self.path)
        del r["settings"]["p48"]
        d.write_file(self.path, r)
        with self.assertRaises(d.Error):
            self.cli("restore stage --apply")
        self.assertFalse(self.calls)

    def test_bad_live_power_is_rejected(self):
        for bad in ([], [0]*31, [1]*33, [True]*32, [2]*32, "0"*32, None):
            self.s["p48"] = bad
            with self.assertRaises(d.Error):
                self.cli("save stage")
        self.assertFalse(self.calls)

    def test_separate_live_playing_from_saved(self):
        self.s["routes"][:2] = [["01", "Mixer"], ["02", "Mixer"]]
        self.s["state"][:2] = [3, 1]
        self.s["ways"][0] = 3
        self.s["rx_samples"][0] = 48
        self.s["rx_fpp"][0] = 4
        self.cli("save stage")
        text = self.cli("status stage")
        for part in ("Settings match", "1/2", "02@Mixer  not found", "A+B  1.000 ms / 4 FPP"):
            self.assertIn(part, text)

    def test_discovery_confirm_and_reject_duplicates_or_secondary(self):
        r = d.load(self.path)
        ip = "192.0.2.22"
        with patch.object(d, "discover", return_value={ip}):
            self.assertEqual(d.rediscover(self.path, r), ip)
        for candidates in (set(), {ip, IP}, {IP}, {"192.0.2.29"}):
            with patch.object(d, "discover", return_value=candidates), self.assertRaises(d.Error):
                d.rediscover(self.path, r)
        self.assertFalse(self.calls)

    def test_auto_move_after_timeout_does_not_write_device(self):
        old = MagicMock()
        old.read.side_effect = TimeoutError
        d.Box.side_effect = [old, self.box]
        with patch.object(d, "discover", return_value={"192.0.2.22"}):
            self.aut.poll(self.path)
        self.assertEqual(d.load(self.path)["ip"], "192.0.2.22")
        self.assertFalse(self.calls)

    def test_cmc_identity_filter(self):
        udp, route = MagicMock(), MagicMock()
        route.getsockname.return_value = (IP, 5353)
        route.__enter__.return_value = route
        udp.__enter__.return_value = udp
        base = b"\0\0\x84"+bytes(9)+b"\x0d_netaudio-cmc\x04_udp\x05local\0"
        udp.recvfrom.side_effect = [(base+b"\x13id=02533dfffe010204", ("192.0.2.23", 5353)),
                                    (base+b"\x13id=02533dfffe010203", (IP, 5353)),
                                    socket.timeout(), socket.timeout()]
        with patch.object(socket, "socket", side_effect=[route, udp]):
            self.assertEqual(d.discover(IP, MAC), {IP})
        self.assertIn(base[12:], udp.sendto.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
