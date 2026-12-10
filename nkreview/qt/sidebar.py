"""Image sidebar pieces (spec 003, US1; mockup docs/mockups/sidebar.html): the progress bar under a
subject, the collapsed strip's subject badge, and the note shown when the review moves to the next subject."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QStyledItemDelegate, QWidget

from ..i18n import tr
from .style import T

PROGRESS = Qt.UserRole + 2          # (finished, usable) on a subject row


class ProgressDelegate(QStyledItemDelegate):
    """A 3 px bar under each subject row: accent while open, green when finished."""

    def sizeHint(self, option, index):
        s = super().sizeHint(option, index)
        return QSize(s.width(), s.height() + 6) if index.data(PROGRESS) else s

    def paint(self, p: QPainter, option, index) -> None:
        super().paint(p, option, index)
        prog = index.data(PROGRESS)
        if not prog or index.column() != 0:
            return
        done, n = prog
        t = T()
        r = option.rect
        bar = QRectF(r.left() + 22, r.bottom() - 4, max(0, r.width() - 26), 3)
        p.save(); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen)
        p.setBrush(QColor(t["sidebar_alt_bg"])); p.drawRoundedRect(bar, 1.5, 1.5)
        if n and done:
            p.setBrush(QColor(t["state_finished" if done >= n else "accent_primary"]))
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * done / n, 3), 1.5, 1.5)
        p.restore()


class SubjectBadge(QWidget):
    """Collapsed strip: a progress ring and the subject's name, read bottom to top."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.text, self.done, self.n = "", 0, 0
        self.setFixedWidth(36); self.setMinimumHeight(60)

    def set(self, text: str, done: int, n: int) -> None:
        self.text, self.done, self.n = text, done, n
        self.setToolTip(f"{text}  {done}/{n}" if text else "")
        fm = self.fontMetrics()
        self.setMinimumHeight(40 + fm.horizontalAdvance(f"{text}  {done}/{n}"))
        self.update()

    def paintEvent(self, _e) -> None:
        t = T()
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        ring = QRectF(9, 4, 18, 18)
        p.setPen(QPen(QColor(t["sidebar_alt_bg"]), 3)); p.drawEllipse(ring)
        if self.n and self.done:
            p.setPen(QPen(QColor(t["state_finished" if self.done >= self.n else "accent_primary"]), 3))
            p.drawArc(ring, 90 * 16, -int(360 * 16 * self.done / self.n))
        if self.text:
            p.translate(self.width() / 2 + 5, self.height() - 2); p.rotate(-90)
            f = p.font(); f.setBold(True); p.setFont(f)
            p.setPen(QColor(t["fg"])); p.drawText(0, 0, self.text)
            w = p.fontMetrics().horizontalAdvance(self.text + "  ")
            f.setBold(False); p.setFont(f)
            p.setPen(QColor(t["fg_muted"])); p.drawText(w, 0, f"{self.done}/{self.n}")
        p.end()


class Toast(QFrame):
    """'P2ME02R2 finished. Continuing with P2ME03R1.' above the image, with Back, for a few seconds."""

    def __init__(self, on_back, parent=None):
        super().__init__(parent, objectName="toast")
        lay = QHBoxLayout(self); lay.setContentsMargins(10, 6, 6, 6)
        self.label = QLabel("", objectName="toastText")
        self.back = QPushButton(tr("Back"), objectName="toastBack"); self.back.setFlat(True)
        self.back.setCursor(Qt.PointingHandCursor)
        self.back.clicked.connect(lambda: (self.hide(), on_back()))
        lay.addWidget(self.label, 1); lay.addWidget(self.back)
        self._timer = QTimer(self, singleShot=True, interval=6000, timeout=self.hide)
        self.hide()

    def show_text(self, text: str) -> None:
        self.label.setText(text); self.show(); self._timer.start()
