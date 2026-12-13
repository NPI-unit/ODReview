"""Covers the window while a study opens: what is happening, how far, and Cancel."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from ..i18n import tr


class OpeningOverlay(QFrame):
    def __init__(self, parent: QWidget):
        super().__init__(parent, objectName="openingOverlay")
        self.cancelled = False
        v = QVBoxLayout(self); v.setAlignment(Qt.AlignCenter); v.setSpacing(10)
        box = QWidget(); box.setFixedWidth(360); b = QVBoxLayout(box); b.setContentsMargins(0, 0, 0, 0); b.setSpacing(8)
        self.title = QLabel("", objectName="reviewTitle"); self.title.setAlignment(Qt.AlignCenter)
        self.bar = QProgressBar(objectName="runBar"); self.bar.setTextVisible(False); self.bar.setFixedHeight(8)
        self.status = QLabel("", objectName="caption"); self.status.setAlignment(Qt.AlignCenter)
        self.where = QLabel("", objectName="caption"); self.where.setAlignment(Qt.AlignCenter)
        self.b_cancel = QPushButton(tr("Cancel")); self.b_cancel.clicked.connect(self._cancel)
        for w in (self.title, self.bar, self.status, self.where):
            b.addWidget(w)
        b.addWidget(self.b_cancel, 0, Qt.AlignCenter)
        v.addWidget(box)
        self.hide()

    def start(self, name: str) -> None:
        self.cancelled = False
        self.title.setText(tr("Opening {name}", name=name))
        self.bar.setRange(0, 0); self.status.setText(""); self.where.setText("")
        self.b_cancel.show(); self.b_cancel.setEnabled(True)

    def show_over(self) -> None:
        self.setGeometry(self.parentWidget().rect()); self.raise_(); self.show()

    def scanning(self, n: int, where: str) -> None:
        self.status.setText(tr("Looking for images … {n} found", n=f"{n:,}".replace(",", " ")))
        self.where.setText(where)

    def checking(self, i: int, n: int) -> None:
        self.b_cancel.hide(); self.where.setText("")
        self.bar.setRange(0, max(n, 1)); self.bar.setValue(i)
        self.status.setText(tr("Checking {i} of {n}", i=f"{i:,}".replace(",", " "), n=f"{n:,}".replace(",", " ")))

    def _cancel(self) -> None:
        self.cancelled = True; self.b_cancel.setEnabled(False)
