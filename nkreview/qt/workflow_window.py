"""The study's workflow in its own window (decided 2026-12-10): the chain of stations, and a
station's detail view over it. Saving a station opens the study again in the main window."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .chain import Chain


class WorkflowWindow(QWidget):
    def __init__(self, main):
        super().__init__(main, Qt.Tool)                 # a tool window stays above its main window (Finn, 2026-12-10)
        self.main = main
        self.setObjectName("surface"); self.setAttribute(Qt.WA_StyledBackground, True)
        self.resize(1200, 760)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0)
        self.chain = Chain(self); lay.addWidget(self.chain)
        self.chain.open_station.connect(main.open_station)
        self.station = None                             # the open StationView, a child over the chain

    def place(self) -> None:
        if self.station is not None:
            self.station.setGeometry(self.rect())

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self.place()

    def closeEvent(self, e) -> None:
        v = self.station
        if v is not None:
            if not v._leave_ok():                      # unsaved changes and the user keeps them
                e.ignore(); return
            v._finish(); v.closed.emit()
        super().closeEvent(e)
