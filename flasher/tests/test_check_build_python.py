# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""The Python of a Mac build: which one is refused, and that the build asks before it makes or removes anything."""
import ast
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FLASHER = Path(__file__).resolve().parents[1]


@pytest.fixture
def script():
    spec = importlib.util.spec_from_file_location("check_build_python", FLASHER / "scripts/check_build_python.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("made_for, right", [("11.0", True), ("10.15", True), ("14.4", True), ("14", True), (14, True), ("14.5", False), ("26", False), (26, False), (None, False), ("", False)])
def test_which_python_can_make_the_program(script, made_for, right):
    assert (script.problem(made_for, "14.4") == "") is right


def test_the_promise_is_that_of_the_recipe(script):
    recipe = ast.walk(ast.parse(script.SPEC.read_text("utf-8")))
    named = [v.value for d in recipe if isinstance(d, ast.Dict) for k, v in zip(d.keys, d.values) if isinstance(k, ast.Constant) and k.value == "LSMinimumSystemVersion"]
    assert named == [script.promised()]


@pytest.mark.skipif(sys.platform == "win32", reason="the build for the Mac is a shell script")
def test_the_build_stops_before_it_touches_anything(tmp_path):
    (tmp_path / "scripts").mkdir()
    shutil.copyfile(FLASHER / "scripts/build_macos.sh", tmp_path / "scripts/build_macos.sh")
    (earlier := tmp_path / "dist/ATSB-Flasher-macos.zip").parent.mkdir()
    earlier.write_bytes(b"the last build")
    python = tmp_path / "python"
    python.write_text(f'#!/bin/sh\necho "$@" >> "{tmp_path}/asked"\nexit 1\n')         # refuses whatever it is asked
    python.chmod(0o755)
    r = subprocess.run(["bash", str(tmp_path / "scripts/build_macos.sh")], env={"PATH": os.environ["PATH"], "PYTHON": str(python)}, capture_output=True)
    assert r.returncode == 1 and (tmp_path / "asked").read_text() == "scripts/check_build_python.py\n"
    assert earlier.exists() and not (tmp_path / ".venv-build").exists()
