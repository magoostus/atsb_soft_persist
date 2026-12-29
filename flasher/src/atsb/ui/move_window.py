# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""Before the first window: the offer to move this program into Applications, where it can update itself. Asked once for each version."""
from __future__ import annotations

import logging
import os
from contextlib import ExitStack

from PySide6.QtWidgets import QMessageBox

from .. import APP_NAME, __version__
from ..core.errors import ManagerError
from ..platform import move_in, self_replace

log = logging.getLogger(__name__)
SAID_NO = "move_declined"           # setting: the version for which the user said no
_held: list[ExitStack] = []         # the lock of a move that goes on. In the module, because it has to outlive every caller


def ask() -> bool:
    """The question itself."""
    box = QMessageBox(QMessageBox.NoIcon, APP_NAME, f"Move {APP_NAME} to Applications?")
    box.setInformativeText("There it can update itself with one click. It opens again by itself. The downloaded file stays where it is.")
    move = box.addButton("Move", QMessageBox.AcceptRole)
    box.addButton("Not now", QMessageBox.RejectRole)
    box.setDefaultButton(move)
    box.exec()
    return box.clickedButton() is move


def move_offered(services) -> bool:
    """True if this program ends now, because its copy in Applications opens instead. Nothing of a stagebox is touched before."""
    app = self_replace.running_app()
    if not move_in.wanted(app) or services.state.setting(SAID_NO) == __version__:
        return False
    if services.written_elsewhere():            # perhaps by the very copy that would be replaced: asked at the next start
        return False
    if not ask():
        services.state.remember(SAID_NO, __version__)
        return False
    try:
        with ExitStack() as held:               # no other copy begins a write while the program takes its place
            held.enter_context(services.lock())
            self_replace.swap_after(os.getpid(), move_in.prepare(app, move_in.applications()))
            _held.append(held.pop_all())        # the files change only after the end of this process: the system releases the lock then
        return True
    except (ManagerError, OSError) as e:
        e = e if isinstance(e, ManagerError) else ManagerError("NOT_MOVED", repr(e))
        log.warning("%s", e)
        QMessageBox.warning(None, APP_NAME, f"{e.title}. {e.what}\n\n{e.next_steps}")
        return False
