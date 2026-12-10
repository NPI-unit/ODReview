"""Settings (decided 2026-12-10): a small popover under the Settings button with two tiles,
Program (the settings dialog) and Study (the workflow window)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from ..i18n import tr
from .icons import pixmap
from .style import T


class SettingsPopover(QFrame):
    def __init__(self, parent: QWidget, on_program, on_study):
        super().__init__(parent, Qt.Popup)
        self.setObjectName("settingsPop"); self.setAttribute(Qt.WA_StyledBackground, True)
        row = QHBoxLayout(self); row.setContentsMargins(10, 10, 10, 10); row.setSpacing(10)
        self.tiles = {}
        for key, icon, title, sub, fn in (
                ("program", "computer", tr("Program"), tr("Display, language, your name"), on_program),
                ("study", "workflow", tr("Study"), tr("Workflow: import to export"), on_study)):
            b = QToolButton(objectName="settingsTile"); b.setCursor(Qt.PointingHandCursor)
            b.setAccessibleName(title); b.setToolTip(sub)
            v = QVBoxLayout(b); v.setContentsMargins(12, 14, 12, 12); v.setSpacing(4)
            ic = QLabel(); ic.setPixmap(pixmap(icon, T()["accent_primary"], 30)); ic.setAlignment(Qt.AlignCenter)
            t = QLabel(title, objectName="tileTitle"); t.setAlignment(Qt.AlignCenter)
            s = QLabel(sub, objectName="tileSub"); s.setAlignment(Qt.AlignCenter); s.setWordWrap(True)
            for x in (ic, t, s):
                x.setAttribute(Qt.WA_TransparentForMouseEvents); v.addWidget(x)
            b.setFixedSize(QSize(150, 124))
            b.clicked.connect(lambda _=False, fn=fn: (self.close(), fn()))
            row.addWidget(b); self.tiles[key] = b

    def show_under(self, anchor: QWidget) -> None:
        self.adjustSize()
        p = anchor.mapToGlobal(QPoint(anchor.width() - self.width(), anchor.height() + 4))
        self.move(p); self.show(); self.tiles["program"].setFocus()
