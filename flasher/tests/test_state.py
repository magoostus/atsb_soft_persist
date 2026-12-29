# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""The files that this program keeps about stageboxes and settings, when they are damaged or cannot be read."""
import json
import os
import sys

import pytest

from one_click_page import KEY, box, gui, open_window  # noqa: F401 - first: chooses the Qt platform; also fixtures
from atsb.core.state import State

RECORD = {"S": {"model": "m", "firmware": "F 1.0", "version": "1.0", "status": "interrupted"}}
WHOLE = {"model": "behringer-sd16", "firmware": "Second 0.1.0", "version": "0.1.0", "status": "written", "date": "2026-12-01T10:00:00", "detail": "x"}


@pytest.fixture
def kept(tmp_path):
    for name in ("state", "config"):
        (tmp_path / name).mkdir()
    return State(tmp_path / "state")


@pytest.mark.parametrize("content", ["[]", "null", "3", '{"S": "text"}', "{oops", b"\xff\xfe"])
def test_records_of_another_shape_are_kept_aside(kept, tmp_path, content):
    file = tmp_path / "state/devices.json"
    file.write_bytes(content if isinstance(content, bytes) else content.encode())
    assert kept.only_device("m") is None and kept.device("S") is None
    assert not file.exists() and file.with_name("devices.json.damaged").exists()
    kept.set_device("S", status="written")
    assert kept.device("S")["status"] == "written"


@pytest.mark.parametrize("content", ["[]", "null"])
def test_settings_of_another_shape_are_kept_aside(kept, tmp_path, content):
    (tmp_path / "config/settings.json").write_text(content)
    assert kept.setting("x", 1) == 1
    kept.set_setting("x", 2)
    assert kept.setting("x") == 2 and (tmp_path / "config/settings.json.damaged").exists()


@pytest.mark.parametrize("name", ["config/settings.json", "state/devices.json"])
def test_the_window_opens_with_them(services, open_window, name):  # noqa: F811
    (services.paths.root / name).write_text("[]")
    assert open_window(services).w.isVisible()


@pytest.mark.parametrize("value", [None, 2, 2.5, True, [], {}], ids=repr)
@pytest.mark.parametrize("field", WHOLE)
def test_a_record_with_a_field_that_is_no_text_blocks_nothing(gui, box, services, monkeypatch, field, value):  # noqa: F811
    """Written into the file, as a hand or another program would: the page, every (i) and the checks. The program itself stores a version of None."""
    faults, file = [], services.paths.state / "devices.json"
    monkeypatch.setattr(sys, "excepthook", lambda kind, fault, trace: faults.append(fault))
    file.write_text(json.dumps({KEY: WHOLE | {field: value}}))
    gui.connect(box)
    gui.said()
    assert gui.rows()["Second"].choice.operation(services).prepare().ready and not faults
    known = (field, value) == ("version", None)
    assert file.exists() == known and file.with_name("devices.json.damaged").exists() != known


def test_what_the_program_stores_is_a_whole_record(kept, tmp_path):
    for version in ("1.0", None):
        kept.set_device("S", **{**WHOLE, "version": version})
        assert kept.device("S")["version"] == version and not list(tmp_path.rglob("*.damaged"))


@pytest.mark.skipif(sys.platform == "win32" or os.geteuid() == 0, reason="needs a file that its owner cannot read")
def test_a_file_that_cannot_be_read_now_is_not_lost(kept, tmp_path):
    records, settings = tmp_path / "state/devices.json", tmp_path / "config/settings.json"
    records.write_text(json.dumps(RECORD))
    settings.write_text('{"serial": 7}')
    for file in (records, settings):
        file.chmod(0)
    assert kept.device("S") is None and kept.only_device("m") is None and kept.setting("serial") is None
    for change in (lambda: kept.set_device("T", status="writing"), lambda: kept.restore_device("T", None), lambda: kept.set_setting("x", 1)):
        with pytest.raises(OSError):
            change()
    kept.remember("x", 1)                       # says so in the log only
    for file in (records, settings):
        file.chmod(0o600)
    assert kept.device("S") == RECORD["S"] and kept.setting("serial") == 7 and not list(tmp_path.rglob("*.damaged"))
