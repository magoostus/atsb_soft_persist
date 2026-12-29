import errno
import json
import os
import shutil
from pathlib import Path

import pytest

from atsb import cli
from atsb.core.state import State
from atsb.diagnostics import log, report
from atsb.platform import paths
from atsb.platform.paths import DataPaths


def test_report_contains_the_facts_and_no_home_folder(services, monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    path = log.start(services.paths.logs)
    data = report.collect(services, path)
    assert data["embedded_resources"] == "all hashes match"
    assert data["stageboxes"][0]["revision"] == "A"
    text = report.render(data)
    assert str(tmp_path) not in text and services.registry.firmware[0].sha256[:16] in text


def test_damaged_state_file_does_not_block(tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state/devices.json").write_text("{oops")
    s = State(tmp_path / "state")
    assert s.device("x") is None
    s.set_device("x", status="written")
    assert s.device("x")["status"] == "written"


def test_cli(monkeypatch, services, capsys, unit, tmp_path):
    monkeypatch.setattr(cli, "Services", lambda paths: services)
    base = ["--data-dir", str(tmp_path / "data")]
    assert cli.main([*base, "status", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["stageboxes"][0]["name"] == "Behringer SD8"
    assert cli.main([*base, "install-firmware", "--check-only"]) == 0 and not unit.reports
    monkeypatch.setattr("builtins.input", lambda _: "no")
    assert cli.main([*base, "install-firmware"]) == 3 and not unit.reports
    assert cli.main([*base, "install-firmware", "--yes"]) == 0 and unit.restarted
    assert cli.main([*base, "restore-factory", str(tmp_path / "none.zip"), "--yes"]) == 1


def test_portable_data_folder(tmp_path, monkeypatch):
    monkeypatch.setattr("atsb.platform.paths.executable_dir", lambda: tmp_path)
    monkeypatch.delenv("ATSB_DATA", raising=False)
    (tmp_path / "ATSB-Data").mkdir()
    p = DataPaths.locate()
    assert p.portable and (p.root / "firmware").is_dir()


def test_the_copy_beside_the_program_is_whole_or_not_there(tmp_path, monkeypatch):
    """The next start takes any folder of that name: a part of the data would hide the rest of it."""
    data = DataPaths(tmp_path / "data").create()
    (data.state / "devices.json").write_text("{}")
    program = tmp_path / "stick"
    program.mkdir()
    monkeypatch.setattr(paths, "executable_dir", lambda: program)
    monkeypatch.delenv("ATSB_DATA", raising=False)
    with monkeypatch.context() as m:
        def full(source, *_, **__):
            raise OSError(errno.ENOSPC, "No space left on device")
        m.setattr(shutil, "copyfile", full)
        with pytest.raises(OSError, match=r"^\[Errno \d+\] No space left on device$"):
            paths.copy_beside_program(data.root)
    assert not list(program.iterdir())
    (program / "ATSB-Data.part").mkdir()                    # of a copy that ended with the program
    assert paths.copy_beside_program(data.root) == program / "ATSB-Data" == DataPaths.locate().root
    assert [p.name for p in program.iterdir()] == ["ATSB-Data"] and (program / "ATSB-Data/state/devices.json").exists()
    with pytest.raises(FileExistsError):
        paths.copy_beside_program(data.root)


def test_old_logs_go_but_not_that_of_an_open_window(tmp_path, monkeypatch):
    def aged(name):
        file = tmp_path / f"flasher-{name}.log"
        file.write_text("x")
        os.utime(file, (0, 0))
        return file
    old, held, in_use = aged("20200101"), aged("20200102"), tmp_path / "flasher-20200103.log"
    in_use.write_text("x")
    real = Path.unlink

    def unlink(self, *a, **k):              # as Windows does with a file that another program has open
        if self == held:
            raise PermissionError(errno.EACCES, "in use")
        real(self, *a, **k)
    monkeypatch.setattr(Path, "unlink", unlink)
    for _ in range(log.KEEP):
        newest = log.start(tmp_path)
    assert not old.exists() and held.exists() and in_use.exists() and newest.exists()
