"""Offline 0.2 companion tests. All network operations are simulated."""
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

    def test_opt_in_recalls_name_and_selected_inputs(self):
        self.s["p48"][:3] = [1, 1, 1]
        self.cli("phantom stage 1,3 --confirm")
        self.assertFalse(self.calls)
        self.boot()
        self.assertEqual(self.name, "DL32-Stage")
        self.assertEqual(self.calls, ["/48v/1/on?confirm=yes", "/48v/3/on?confirm=yes"])
        self.assertIn("recalled "+d.load(self.path)["recalled"], self.cli("list"))
        self.assertIn("Dante DL32-Stage", self.cli("list"))
        self.assertIn("Settings match", self.cli("status stage"))
        self.tick()
        self.assertEqual(len(self.calls), 2)

    def test_off_is_saved_even_when_otherwise_default(self):
        self.name = d.default(MAC)["name"]
        self.s["p48"][31] = 1
        self.cli("phantom stage 32 --confirm")
        self.cli("save stage")
        self.tick()
        self.s["p48"][31] = 0
        for _ in range(3):
            self.tick()
        self.assertEqual(d.load(self.path)["settings"]["p48"], {"32": 0})
        self.boot()
        self.assertFalse(self.calls)

    def test_old_preset_without_48v_leaves_live_power_untouched(self):
        self.cli("snapshot stage old")
        self.cli("phantom stage 1 --confirm")
        self.s["p48"][0] = 1
        self.cli("restore stage --preset old --apply")
        self.assertEqual(d.load(self.path)["settings"]["p48"], {"1": 1})
        self.assertFalse(self.calls)

    def test_preset_cannot_allow_extra_inputs_or_reenable(self):
        self.s["p48"][0] = 1
        self.cli("phantom stage 1 --confirm")
        self.cli("snapshot stage first")
        self.cli("phantom stage 2 --confirm")
        self.s["p48"][0] = 0
        self.cli("restore stage --preset first --apply")
        self.cli("phantom stage off")
        self.cli("restore stage --preset first --apply")
        self.assertFalse(self.calls)
        self.assertNotIn("p48", d.load(self.path)["settings"])

    def test_manual_preview_and_confirmed_off(self):
        self.cli("phantom stage 4 --confirm")
        self.s["p48"][3] = 1
        self.assertIn("p48", self.cli("restore stage"))
        self.assertFalse(self.calls)
        self.cli("restore stage --apply")
        self.assertEqual(self.calls, ["/48v/4/off"])

    def test_lock_or_restart_blocks_48v(self):
        self.box.allowed = (1,)
        mark = d.marker(321)
        for age, locked in ((321, 1), (4, 0)):
            self.s.update(uptime_s=age, locked=locked)
            with self.assertRaises(d.Error):
                self.box.power({"1": 0}, {"1": 1}, mark)
        self.assertFalse(self.calls)

    def test_partial_failure_holds(self):
        self.s["p48"][2] = 1
        self.cli("phantom stage 3 --confirm")
        self.broken = True
        with self.assertRaises(TimeoutError):
            self.boot()
        self.assertEqual(d.load(self.path)["mode"], "hold")
        self.tick()
        self.assertEqual(len(self.calls), 1)

    def test_phantom_selection(self):
        for args in ["2", "0 --confirm", "33 --confirm", "all --confirm", "1, --confirm"]:
            with self.assertRaises(d.Error):
                self.cli("phantom stage "+args)
        self.assertFalse(self.calls)
        self.assertNotIn("p48", d.load(self.path)["settings"])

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
