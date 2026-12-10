"""The main window's panels (decided 2026-12-10): Images | Image | Inspector side by side in one
splitter, no tabs, nothing pulled out into its own window. Images and Inspector can be hidden
(toolbar buttons, View menu). The arrangement is one for the whole app, saved as text in app.json.
"""

from __future__ import annotations

import json

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMainWindow, QSplitter, QWidget

LAYOUT_VERSION = 2            # 1 was the ADS docking layout; it is ignored
CENTER, LEFT, RIGHT = "center", "left", "right"
_ORDER = (LEFT, CENTER, RIGHT)


class Panels:
    def __init__(self, win: QMainWindow):
        self.win = win
        self.split = QSplitter(Qt.Horizontal, objectName="panes")
        self.split.setChildrenCollapsible(False); self.split.setHandleWidth(1)
        win.setCentralWidget(self.split)
        self.panels: dict[str, QWidget] = {}
        self.where: dict[str, str] = {}
        self._actions: dict[str, QAction] = {}
        self._default = QByteArray()

    def add(self, key: str, title: str, widget: QWidget, where: str) -> None:
        self.panels[key], self.where[key] = widget, where
        if where != CENTER:
            a = QAction(title, self.win, checkable=True, checked=True)
            a.toggled.connect(widget.setVisible)
            self._actions[key] = a

    def finish(self, sizes: dict[str, int]) -> None:
        keys = sorted(self.panels, key=lambda k: _ORDER.index(self.where[k]))
        for i, k in enumerate(keys):
            self.split.insertWidget(i, self.panels[k])
            self.split.setStretchFactor(i, 1 if self.where[k] == CENTER else 0)
        self.split.setSizes([sizes.get(self.where[k], 300) for k in keys])
        self._default = self.split.saveState()

    def toggle_action(self, key: str) -> QAction | None:
        return self._actions.get(key)

    def raise_(self, key: str) -> None:
        a = self._actions.get(key)
        if a is not None and not a.isChecked():
            a.trigger()

    def save(self) -> str:
        return json.dumps({"v": LAYOUT_VERSION, "split": bytes(self.split.saveState().toBase64()).decode(),
                           "hidden": [k for k, a in self._actions.items() if not a.isChecked()]})

    def restore(self, text: str | None) -> bool:
        try:
            d = json.loads(text or "")
        except ValueError:
            return False
        if not isinstance(d, dict) or d.get("v") != LAYOUT_VERSION:
            return False
        self.split.restoreState(QByteArray.fromBase64(d.get("split", "").encode()))
        for k, a in self._actions.items():
            a.setChecked(k not in d.get("hidden", []))
        return True

    def reset(self) -> None:
        self.split.restoreState(self._default)
        for a in self._actions.values():
            a.setChecked(True)
