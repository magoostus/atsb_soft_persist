# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""The files beside a finished build: their names for Apple silicon and Intel, and what the release manifest says is inside. With a made-up .app;
the self-test of a real one runs in the build only."""
import importlib.util
import json
import struct
import sys
from pathlib import Path

import pytest

from atsb.core.fsutil import sha256_bytes, write_json

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/verify_release.py"
APPLE, INTEL = 0x0100000C, 0x01000007
WANTED = ("LICENSE", "DISCLAIMER.md", "THIRD_PARTY_NOTICES.md", "resource-index.json", "WavesProtocol-MIT.txt", "Apache-2.0.txt", "Inferno-FPGA-NOTICE.txt", "user-guide.md",
          "original-firmware.md", "OpenStagebox-THIRD_PARTY_NOTICES.md", "GPL-3.0.txt", "s32-aoip/LICENSE.txt", "soundflex/LICENSE", "MIT-RadioFoundry.txt")


@pytest.fixture
def script(monkeypatch):
    spec = importlib.util.spec_from_file_location("verify_release", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "self_test", lambda program: {"checks": {"usb": "simulated"}})
    monkeypatch.setenv("ATSB_COMMIT", "c0ffee")
    return m


def app(folder: Path, processor: int, vsc: str = "") -> Path:
    """A folder with the shape of the .app, and both .zip names beside it."""
    program = folder / "ATSB-Flasher.app"
    exe = program / "Contents/MacOS/ATSB-Flasher"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(struct.pack("<II", 0xFEEDFACF, processor) + b"code")
    for name in WANTED:
        (file := program / "Contents/Resources" / name).parent.mkdir(parents=True, exist_ok=True)
        file.write_text("words")
    if vsc:
        (mac := program / "Contents/Resources/resources/mac").mkdir(parents=True)
        (mac / "ATSB-VSC.pkg").write_bytes(b"installer")
        write_json(mac / "ATSB-VSC.json", {"version": vsc, "size": 9, "sha256": sha256_bytes(b"installer")})
    for name in ("ATSB-Flasher-macos.zip", "ATSB-Flasher-macos-intel.zip"):
        (folder / name).write_bytes(name.encode())
    return program


def verify(script, monkeypatch, *words) -> None:
    monkeypatch.setattr(sys, "argv", ["verify_release.py", *map(str, words)])
    script.main()


@pytest.mark.parametrize("processor, name, manifest", [(APPLE, "ATSB-Flasher-macos.zip", "release-manifest.json"),
                                                       (INTEL, "ATSB-Flasher-macos-intel.zip", "release-manifest-intel.json")])
@pytest.mark.parametrize("vsc", ["0.3.0", ""])
def test_the_published_name_and_what_is_inside(script, tmp_path, monkeypatch, capsys, processor, name, manifest, vsc):
    verify(script, monkeypatch, app(tmp_path, processor, vsc), name)
    d = json.loads((tmp_path / manifest).read_text("utf-8"))
    assert d["file"]["name"] == name and d["file"]["sha256"] == sha256_bytes(name.encode()) and d["atsb_vsc_inside"] == (vsc or None)
    assert [x.split()[1] for x in (tmp_path / "SHA256SUMS").read_text().splitlines()] == [name, manifest]
    assert len(list(tmp_path.glob("release-manifest*"))) == 1
    assert capsys.readouterr().out.rstrip().endswith(f"ATSB VSC {vsc}" if vsc else "no ATSB VSC")


@pytest.mark.parametrize("processor, words", [(APPLE, ["ATSB-Flasher-macos-intel.zip"]), (INTEL, ["ATSB-Flasher-macos.zip"]), (APPLE, []), (APPLE, ["mine.zip"])])
def test_a_name_that_does_not_fit_stops(script, tmp_path, monkeypatch, processor, words):
    with pytest.raises(SystemExit, match="ERROR: "):
        verify(script, monkeypatch, app(tmp_path, processor), *words)
    assert not list(tmp_path.glob("release-manifest*"))


def test_a_damaged_installer_stops(script, tmp_path, monkeypatch):
    program = app(tmp_path, APPLE, "0.3.0")
    next(program.rglob("ATSB-VSC.pkg")).write_bytes(b"changed")
    with pytest.raises(SystemExit, match="ATSB VSC inside is damaged"):
        verify(script, monkeypatch, program, "ATSB-Flasher-macos.zip")
