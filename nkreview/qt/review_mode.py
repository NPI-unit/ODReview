"""Review mode (mockup 2026-12-07, artifact "ODReview Review mit Werkzeugleiste"):
the tool rail on the left, the three rounds as steps, the decision pill next to the
current nucleus, and the nucleus card. Big targets, so a mouse or a pen will do."""

from __future__ import annotations

import traceback

import numpy as np
from PySide6.QtCore import QEvent, QObject, QRect, QSize, Qt, QThread, Signal
from PySide6.QtGui import QFontMetrics, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QStackedWidget,
    QToolButton, QVBoxLayout, QWidget,
)

from .style import T
from .view import to_qimage

# key, icon, label, shortcut shown, object name (colour), checkable
RAIL = (("Decide", (("approve", "check", "Approve", "C", "railApprove", False),
                    ("reject", "x", "Reject", "X", "railReject", False),
                    ("unsure", "unsure", "Unsure", "U", "", False),
                    ("trim", "trim", "Trim", "T", "", False))),
        ("Edit", (("select", "select", "Select", "1", "", True),
                  ("draw", "draw", "Draw", "2", "", True),
                  ("note", "note", "Note", "3", "", True),
                  ("delete", "trash", "Delete", "Del", "", False))),
        ("View", (("contrast", "contrast", "Contrast", "K", "railContrast", True),
                  ("outlines", "outline", "Outlines", "O", "railContrast", True),
                  ("fields", "fields", "I₀ fields", "I", "railContrast", True),
                  ("split", "panel", "Split", "V", "", True),
                  ("fit", "fit", "Fit", "F", "", False))))
TOOLS = ("select", "draw", "note")


class Job(QThread):
    """One function off the GUI thread; `done` comes back on it (result, error text)."""
    done = Signal(object, str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self) -> None:
        try:
            self.done.emit(self.fn(), "")
        except Exception as e:  # noqa: BLE001 — shown in the card, the review goes on
            traceback.print_exc()
            self.done.emit(None, f"{type(e).__name__}: {e}")


class ToolRail(QFrame):
    """Left of the image. `on`: key -> callable."""
    def __init__(self, on: dict, parent=None):
        super().__init__(parent)
        self.setObjectName("rail")
        lay = QVBoxLayout(self); lay.setContentsMargins(6, 8, 6, 8); lay.setSpacing(3)
        lay.setSizeConstraint(QVBoxLayout.SetNoConstraint)     # may get shorter than with labels
        self.buttons: dict[str, QToolButton] = {}
        self._icons: dict[str, str] = {}
        self.tools = QButtonGroup(self)
        self._need = 0                  # height with labels; below it every button shows its icon only
        for g, (_cap, items) in enumerate(RAIL):
            if g:
                sep = QFrame(objectName="sep"); sep.setFixedHeight(1); lay.addWidget(sep)
            for key, ic, label, sc, name, check in items:
                lay.addWidget(self._button(key, ic, label, sc, name, check, on), 0, Qt.AlignHCenter)
        lay.addStretch(1)
        lay.addWidget(self._button("undo", "undo", "Undo", "⌘Z", "", False, on), 0, Qt.AlignHCenter)
        self.paint_icons()

    def _button(self, key, ic, label, sc, name, check, on) -> QToolButton:
        b = QToolButton(); b.setProperty("class", "rail")
        if name:
            b.setObjectName(name)
        b.setText(label); b.setToolTip(f"{label} ({sc})"); b.setAccessibleName(label)
        b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon); b.setIconSize(QSize(22, 22))
        b.setCheckable(check); b.setFocusPolicy(Qt.NoFocus)
        b.clicked.connect(lambda _=False, k=key: on[k]())
        if key in TOOLS:
            self.tools.addButton(b)
        self.buttons[key] = b; self._icons[key] = ic
        return b

    def minimumSizeHint(self) -> QSize:
        return QSize(super().minimumSizeHint().width(), 0)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        labels = next(iter(self.buttons.values())).toolButtonStyle() == Qt.ToolButtonTextUnderIcon
        if labels:
            self._need = self.layout().sizeHint().height()
        short = self.height() < self._need
        if short == labels:             # all or none: never some buttons with text and some without
            style = Qt.ToolButtonIconOnly if short else Qt.ToolButtonTextUnderIcon
            for b in self.buttons.values():
                b.setToolButtonStyle(style)

    def paint_icons(self) -> None:
        from .icons import icon
        t = T()
        for key, b in self.buttons.items():
            col = {"railApprove": t["accent_positive"], "railReject": t["accent_error"]}.get(b.objectName(), t["fg_secondary"])
            on = t["accent_primary"] if b.objectName() == "railContrast" else t["fg_on_accent"]
            b.setIcon(icon(self._icons[key], col, 22, on))

    def set_tool(self, tool: str) -> None:
        for k in TOOLS:
            self.buttons[k].setChecked(k == tool)

    def set_contrast(self, on: bool) -> None:
        self.buttons["contrast"].setChecked(on)


def fit_head(name: QLabel, full: str, avail: int) -> None:
    """Image header: the file name, elided in the middle when short of room."""
    name.setText(QFontMetrics(name.font()).elidedText(full, Qt.ElideMiddle, max(40, avail)))


class OnResize(QObject):
    """Calls `fn` after `widget` changes size."""
    def __init__(self, widget: QWidget, fn):
        super().__init__(widget)
        self.fn = fn; widget.installEventFilter(self)

    def eventFilter(self, obj, e) -> bool:
        if e.type() == QEvent.Resize:
            self.fn()
        return False


class DecisionPill(QFrame):
    """✓ ✕ ? right next to the current nucleus, on the image itself."""
    def __init__(self, viewport: QWidget, on_yes, on_no, on_unsure):
        super().__init__(viewport)
        self.setObjectName("decisionPill")
        lay = QHBoxLayout(self); lay.setContentsMargins(5, 5, 5, 5); lay.setSpacing(5)
        for name, text, tip, fn in (("pillYes", "✓", "Approve (C)", on_yes), ("pillNo", "✕", "Reject (X)", on_no),
                                    ("pillUnsure", "?", "Unsure (U)", on_unsure)):
            b = QPushButton(text, objectName=name); b.setToolTip(tip); b.setAccessibleName(tip.split(" (")[0])
            b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(fn); lay.addWidget(b)
        self.adjustSize(); self.hide()

    def place(self, box: QRect) -> None:
        """Beside the nucleus (`box`, viewport px), never on it: right, else left, above, below."""
        vp, w, h, gap = self.parentWidget().rect(), self.width(), self.height(), 14
        cy = box.center().y() - h // 2
        for x, y in ((box.right() + gap, cy), (box.left() - gap - w, cy),
                     (box.center().x() - w // 2, box.top() - gap - h), (box.center().x() - w // 2, box.bottom() + gap)):
            x = min(max(4, x), vp.width() - w - 4); y = min(max(4, y), vp.height() - h - 4)
            if not QRect(x, y, w, h).intersects(box.adjusted(-4, -4, 4, 4)):
                self.move(x, y); self.show(); self.raise_()
                return
        self.hide()                                 # zoomed so far in that the nucleus fills the view


class NucleusCard(QFrame):
    """Top of the right panel: where the review stands, the nucleus up close, back and next.
    In round 3 the image's counts instead."""
    def __init__(self, on_back, on_next, on_unsure, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 4); lay.setSpacing(8)
        top = QHBoxLayout()
        self.title = QLabel("", objectName="reviewTitle")
        self.source = QLabel("", objectName="caption")
        top.addWidget(self.title, 1); top.addWidget(self.source, 0, Qt.AlignBottom)
        lay.addLayout(top)
        self.bar = QProgressBar(); self.bar.setTextVisible(False); self.bar.setFixedHeight(6)
        lay.addWidget(self.bar)
        self.pages = QStackedWidget()
        self.pages.currentChanged.connect(self._fit_page)          # as tall as the page shown, not the tallest
        # page 0: one nucleus, title only (no zooms, no back / next: keys and the picture do that)
        self.pages.addWidget(QWidget())
        # page 1: a message (searching, nothing left)
        self.msg = QLabel("", wordWrap=True); self.msg.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.pages.addWidget(self.msg)
        # page 2: the whole image
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8)
        self.b_unsure = QPushButton(""); self.b_unsure.setProperty("class", "big"); self.b_unsure.setFocusPolicy(Qt.NoFocus)
        self.b_unsure.setToolTip("Look at the nuclei marked unsure again, one after the other. Optional.")
        self.b_unsure.clicked.connect(on_unsure); v.addWidget(self.b_unsure)
        self.pages.addWidget(w)
        lay.addWidget(self.pages)

    def _fit_page(self, cur: int) -> None:
        from PySide6.QtWidgets import QSizePolicy
        for i in range(self.pages.count()):
            on = i == cur
            self.pages.widget(i).setSizePolicy(QSizePolicy.Preferred if on else QSizePolicy.Ignored,
                                               QSizePolicy.Preferred if on else QSizePolicy.Ignored)
        self.pages.updateGeometry(); self.layout().invalidate(); self.updateGeometry()

    def _head(self, title: str, source: str, done: int, total: int) -> None:
        self.title.setText(title); self.source.setText(source)
        self.bar.setRange(0, max(total, 1)); self.bar.setValue(done); self.bar.setVisible(total > 0)

    def show_nucleus(self, title: str, source: str, done: int, total: int) -> None:
        self.show()
        self._head(title, source, done, total)
        self.pages.setCurrentIndex(0)

    def show_message(self, title: str, text: str, done: int = 0, total: int = 0) -> None:
        self.show()
        self._head(title, "", done, total)
        self.msg.setText(text); self.pages.setCurrentIndex(1)

    def set_unsure(self, n: int) -> None:
        self.b_unsure.setText(f"Unsure: {n}, look again ›"); self.b_unsure.setVisible(n > 0)

    def show_whole(self) -> None:
        """Whole image: only "Unsure: n" when there are unsure ones; otherwise the card hides."""
        self._head("", "", 0, 0)
        self.pages.setCurrentIndex(2)
        self.setVisible(not self.b_unsure.isHidden())

