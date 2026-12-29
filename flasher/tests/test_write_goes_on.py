# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""Once a write has begun, only the stagebox itself may end it: not a listener that fails, not the reader of the output, not a signal.
SIMULATED stageboxes."""
import json
import os
import signal
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from one_click_page import WRITE, box, gui, open_window  # noqa: F401 - first: chooses the Qt platform; also fixtures
from atsb import cli
from atsb.core.errors import ManagerError
from atsb.operations.base import Job, Outcome
from atsb.operations.firmware import InstallFirmware
from atsb.platform import system

SD8 = "SIM0000000000001"


@pytest.fixture
def command(monkeypatch, services, tmp_path):
    """The command that writes, on the simulated stagebox."""
    monkeypatch.setattr(cli, "Services", lambda paths: services)
    return lambda: cli.main(["--data-dir", str(tmp_path / "data"), "install-firmware", "--yes"])


def test_a_listener_that_fails_ends_no_write(services, unit, caplog):
    op = InstallFirmware(services)
    acks = {a.id for a in op.prepare().acknowledgements}

    def broken(event):
        if event.critical:
            raise RuntimeError("the window is gone")
    assert op.run(Job(broken), acks).outcome is Outcome.VERIFIED
    assert len(unit.reports) == WRITE and unit.restarted and services.state.device(SD8)["status"] == "written"
    assert "the window is gone" in caplog.text


def test_a_listener_that_fails_before_the_first_block_still_stops_it(services, unit):
    op = InstallFirmware(services)
    acks = {a.id for a in op.prepare().acknowledgements}

    def broken(event):
        raise RuntimeError("the window is gone")
    with pytest.raises(RuntimeError):
        op.run(Job(broken), acks)
    assert not unit.reports and not services.state.device(SD8)


def test_the_reader_of_the_output_ends_during_the_write(command, services, unit, monkeypatch, capsys):
    """As with `| head`, on a real pipe. The end is then told on the other output."""
    read, write = os.pipe()

    def head():
        with os.fdopen(read) as lines:
            while "Writing firmware 25/" not in lines.readline():
                pass
    reader = threading.Thread(target=head)
    reader.start()
    with monkeypatch.context() as m:
        m.setattr(sys, "stdout", os.fdopen(write, "w"))
        unit.write = after(unit, 60 * 36, reader.join)      # the pipe is certainly closed long before the last block
        code = command()
    assert len(unit.reports) == WRITE and unit.restarted and code == 0
    assert services.state.device(SD8)["status"] == "written"
    assert "[written]" in capsys.readouterr().err


@pytest.fixture
def process(resources, tmp_path):
    """The command in a process of its own: start it with its outputs, let it write on, and see how it ended."""
    started = []

    def start(**outputs):
        started.append(subprocess.Popen([sys.executable, str(Path(__file__).with_name("simulated_command.py")), str(resources), str(tmp_path)],
                                        start_new_session=True, **outputs))
        return started[0]

    def end():
        (tmp_path / "go on").touch()
        return started[0].wait(120), json.loads((tmp_path / "data/state/devices.json").read_text())[SD8]["status"]
    yield start, end
    for p in started:
        p.kill()
        p.wait()


def test_the_reader_of_both_outputs_ends_during_the_write(process):
    """As with `2>&1 | head`: nobody is left to be told, and a script still reads the right code."""
    start, end = process
    p = start(stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    while b"Writing firmware 25/" not in (line := p.stdout.readline()):
        assert line, "ended before the write"
    p.stdout.close()
    assert end() == (0, "written")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such terminal")
def test_the_terminal_is_closed_during_the_write(process):
    """Both outputs are gone, and the signal comes that the system sends then."""
    start, end = process
    ours, theirs = os.openpty()
    p, shown = start(stdin=theirs, stdout=theirs, stderr=theirs), b""
    os.close(theirs)
    while b"Writing firmware 25/" not in shown:
        shown += os.read(ours, 4096)
    os.close(ours)
    os.killpg(p.pid, signal.SIGHUP)
    assert end() == (0, "written")


def after(unit, reports, action):
    """`unit.write` that calls `action` once, when this many reports have come."""
    real = unit.write

    def write(data):
        if len(unit.reports) == reports:
            action()
        return real(data)
    return write


def test_a_signal_during_the_write(command, unit):
    """Ctrl+C is really sent; of the others only that they are ignored too, because they would end the test itself."""
    seen, before = [], {s: signal.getsignal(s) for s in system.STOPPERS}

    def stop():
        seen.extend(signal.getsignal(s) for s in system.STOPPERS)
        assert seen == [signal.SIG_IGN] * len(before)
        signal.raise_signal(signal.SIGINT)
    unit.write = after(unit, 100, stop)
    assert command() == 0 and seen and len(unit.reports) == WRITE and unit.restarted
    assert {s: signal.getsignal(s) for s in system.STOPPERS} == before


def test_a_signal_during_a_write_of_the_window(gui, box):  # noqa: F811
    seen, before = [], {s: signal.getsignal(s) for s in system.STOPPERS}
    box.write = after(box, 100, lambda: seen.extend(signal.getsignal(s) for s in system.STOPPERS))
    gui.connect(box)
    gui.write("Second")
    assert seen == [signal.SIG_IGN] * len(before) and len(box.reports) == WRITE and box.restarted
    assert {s: signal.getsignal(s) for s in system.STOPPERS} == before


def test_the_computer_may_sleep_again_after_it():
    """The helper that keeps the Mac awake takes over the ignored signals: a polite one would leave the program waiting for it for ever."""
    with system.unstoppable():
        done = threading.Event()

        def awake():
            with system.keep_awake():
                pass
            done.set()
        threading.Thread(target=awake, daemon=True).start()
        assert done.wait(20)


def test_a_write_that_the_stagebox_ends_is_still_told(command, unit, capsys):
    unit.unplug_after = 1000
    assert command() == 1
    assert ManagerError("DEVICE_LOST").title in capsys.readouterr().err
