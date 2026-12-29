"""Operating system services: description, elevation, sleep, signals, locking."""
from __future__ import annotations

import ctypes
import os
import platform
import signal
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from ..core.errors import ManagerError

WINDOWS = sys.platform == "win32"


def description() -> str:
    if WINDOWS:
        v = sys.getwindowsversion()
        name = "Windows 11" if v.build >= 22000 else "Windows 10" if v.major == 10 else "Windows"
        return f"{name} ({v.major}.{v.minor}.{v.build}) {platform.machine()}"
    if sys.platform == "darwin":
        return f"macOS {platform.mac_ver()[0]} {platform.machine()}"
    return f"{platform.system()} {platform.release()} {platform.machine()}"


def is_elevated() -> bool:
    return bool(ctypes.windll.shell32.IsUserAnAdmin()) if WINDOWS else os.geteuid() == 0


def open_folder(path: Path) -> None:
    if WINDOWS:
        os.startfile(path)  # noqa: S606 - opens Explorer on our own data folder
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def reveal(path: Path) -> None:
    """Show a file selected in its folder: in Finder or Explorer."""
    if WINDOWS:
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        subprocess.Popen(["open", "-R", str(path)])


# Ctrl+C, a closed terminal, kill, and the keys that end or halt a program. Not every system has them all.
STOPPERS = [getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGHUP", "SIGQUIT", "SIGTSTP", "SIGBREAK") if hasattr(signal, name)]


@contextmanager
def unstoppable():
    """No signal ends this program: around a write, because a stagebox that is written in part does not start. Only for the main thread.
    Ignored and not handled: a handler would still break off a USB call that is waiting."""
    before = {s: signal.signal(s, signal.SIG_IGN) for s in STOPPERS}
    try:
        yield
    finally:
        for s, handler in before.items():
            signal.signal(s, handler or signal.SIG_DFL)


@contextmanager
def keep_awake():
    """Prevent the computer from sleeping while a stagebox is being programmed."""
    proc = None
    if WINDOWS:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x1)
    elif sys.platform == "darwin":
        try:
            proc = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())])
        except OSError:
            pass
    try:
        yield
    finally:
        if WINDOWS:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        elif proc:
            proc.kill()             # it was started inside unstoppable() and ignores a polite request, as this program does
            proc.wait()


@contextmanager
def exclusive_lock(path: Path):
    """System-wide lock: refuses a second operation, even from another window or from OpenStagebox Manager.
    The operating system releases it if the process dies."""
    path.parent.mkdir(parents=True, exist_ok=True)
    f = open(path, "a+b")
    try:
        try:
            if WINDOWS:
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise ManagerError("OPERATION_IN_PROGRESS", str(e)) from e
        yield
    finally:
        f.close()
