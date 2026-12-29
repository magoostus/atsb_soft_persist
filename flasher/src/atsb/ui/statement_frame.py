# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""The frame with one sentence per line that looks like the table of the firmwares: what a write asks for, and what to check after one. It is for
the words that must be read and never stand only behind an (i)."""
from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from . import theme
from .widgets import Mark, clear, label, line


class StatementFrame(QFrame):
    """Lines one below the other. Empty at first."""

    def __init__(self):
        super().__init__()
        self.setObjectName("table")
        self._lines = QVBoxLayout(self)
        self._lines.setContentsMargins(1, 1, 1, 1)
        self._lines.setSpacing(0)

    def clear(self) -> None:
        """Take every line out. The frame itself stays where it is."""
        clear(self._lines)

    def add(self, text: str, mark: str | None = "") -> None:
        """A sentence. With a `mark` (ok, warning, blocked) it is strong; empty keeps the room of one, None for a frame without marks."""
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setSpacing(theme.S3)
        if mark is not None:
            lay.addWidget(Mark(mark), 0, Qt.AlignVCenter)
        lay.addWidget(label(text, "strong" if mark else ""), 1)
        self.add_widget(w)

    def add_widget(self, w: QWidget) -> None:
        """A line of another kind, such as a question with its buttons."""
        if self._lines.count():
            self._lines.addWidget(line())
        w.setMinimumHeight(theme.ROW)
        w.layout().setContentsMargins(13, 7, 13, 7)
        self._lines.addWidget(w)

    def show_only(self, texts: Iterable[str]) -> None:
        """These sentences and nothing else, without marks; the frame is hidden without any."""
        self.clear()
        for text in texts:
            self.add(text, None)
        self.setVisible(bool(self._lines.count()))
