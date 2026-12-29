#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""Stop a build for the Mac if the Python that runs this was made for a newer macOS than the program promises. PyInstaller packs that Python: the program
would start on the build Mac, where it is tested, and not on the older ones. Only the standard library: it runs before the build has its packages."""
from __future__ import annotations

import re
import sys
import sysconfig
from pathlib import Path

SPEC = Path(__file__).resolve().parents[1] / "ATSB-Flasher.spec"


def promised() -> str:
    """The oldest macOS that the program names in its Info.plist."""
    return re.search(r'"LSMinimumSystemVersion": "([\d.]+)"', SPEC.read_text("utf-8"))[1]


def problem(made_for: str | None, oldest: str) -> str:
    """Why a Python made for macOS `made_for` cannot make a program for `oldest`, empty if it can."""
    if not made_for:
        return "this Python does not say for which macOS it was made"
    if tuple(map(int, str(made_for).split("."))) > tuple(map(int, oldest.split("."))):
        return f"this Python was made for macOS {made_for} and newer, the program promises {oldest}"
    return ""


if __name__ == "__main__":
    if found := problem(sysconfig.get_config_var("MACOSX_DEPLOYMENT_TARGET"), promised()):
        sys.exit(f"ERROR: {found}: {sys.executable}\nTake one from python.org or uv as PYTHON, and remove flasher/.venv-build if it was made with another one.")
