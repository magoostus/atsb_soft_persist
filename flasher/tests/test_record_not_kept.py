# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""The record of a write cannot be kept: a full disk, a data folder that became read only. The program says what is true of the stagebox.
SIMULATED stageboxes."""
import errno
import os

import pytest

from one_click_page import KEY, WRITE, box, gui, open_window  # noqa: F401 - first: chooses the Qt platform; also fixtures
from atsb.core import state
from atsb.core.errors import NOTHING_CHANGED
from atsb.operations.base import Job, Outcome
from atsb.operations.firmware import InstallFirmware


@pytest.fixture
def full(monkeypatch):
    """The disk is full from the given write of the records on."""
    def at(count):
        real, calls = state.write_json, []

        def write(path, data):
            calls.append(path.name)
            if calls.count("devices.json") >= count:
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            real(path, data)
        monkeypatch.setattr(state, "write_json", write)
    return at


def run(services):
    op = InstallFirmware(services)
    return op.run(Job(), {a.id for a in op.prepare().acknowledgements})


def test_before_the_first_block(services, unit, full):
    full(1)
    r = run(services)
    e = r.components[0].error
    assert r.outcome is Outcome.FAILED and not unit.reports
    assert e.code == "RECORD_NOT_KEPT" and e.modified == NOTHING_CHANGED and "No space left" in e.what and "data folder" in e.next_steps


def test_after_the_last_block(services, unit, full):
    full(2)
    assert run(services).outcome is Outcome.VERIFIED and unit.restarted


def test_the_real_reason_of_a_broken_write_is_kept(services, unit, full):
    full(2)
    unit.unplug_after = 1000
    assert run(services).components[0].error.code == "DEVICE_LOST"


def test_the_page_before_the_first_block(gui, box, full):  # noqa: F811
    gui.connect(box)
    full(1)
    gui.write("Second")
    assert not box.reports and "Nothing written: Data folder not writable" in gui.seen() and "ncomplete" not in gui.seen()


def test_the_page_after_the_last_block(gui, box, full):  # noqa: F811
    gui.connect(box)
    full(2)
    gui.write("Second")
    assert len(box.reports) == WRITE and "0.1.0 written" in gui.seen()
