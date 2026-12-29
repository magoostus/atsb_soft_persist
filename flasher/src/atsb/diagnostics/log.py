"""Timestamped log of every session, in the data folder."""
from __future__ import annotations

import logging
import sys
import time
from datetime import datetime
from pathlib import Path

from .. import APP_NAME, __version__
from ..platform import system

KEEP = 50
IN_USE = 24 * 3600.0         # seconds: a log that was written to since may belong to a window that is still open


def start(folder: Path) -> Path:
    root = logging.getLogger()
    for h in list(root.handlers):
        if getattr(h, "_atsb", False):
            root.removeHandler(h)
            h.close()
    path = folder / f"flasher-{datetime.now():%Y%m%d-%H%M%S-%f}.log"
    h = logging.FileHandler(path, encoding="utf-8")
    h._atsb = True
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
    root.addHandler(h)
    root.setLevel(logging.DEBUG)
    logging.getLogger("PIL").setLevel(logging.INFO)
    for old in sorted(folder.glob("flasher-*.log"))[:-KEEP]:
        try:
            if time.time() - old.stat().st_mtime > IN_USE:
                old.unlink(missing_ok=True)
        except OSError as e:            # Windows does not remove a file that another copy has open: no reason not to start
            logging.info("%s stays: %s", old.name, e)
    logging.info("%s %s, %s, Python %s", APP_NAME, __version__, system.description(), sys.version.split()[0])
    return path
