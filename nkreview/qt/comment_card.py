"""The card of a comment circle (decided 2026-12-10): beside the circle with a line that fades
towards it, following zoom and pan. Entries are tiles, your own on the right, other people's on
the left; your own can be edited, any can be deleted (⌘Z brings it back). Line icons, no emoji."""

from __future__ import annotations

import math
from datetime import datetime

from PySide6.QtCore import QPoint, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QLinearGradient, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMenu, QPlainTextEdit, QPushButton, QScrollArea, QToolButton,
    QVBoxLayout, QWidget,
)

from .. import comments as cm
from ..i18n import tr
from .icons import icon
from .style import T

W, GAP = 320, 44        # card width, room between circle and card for the line


def when(at: str | None) -> str:
    """Today: 14:03; else 9.12.2026, 14:03."""
    if not at:
        return tr("time unknown")
    try:
        t = datetime.fromisoformat(at)
    except ValueError:
        return at
    return t.strftime("%H:%M") if t.date() == datetime.now().date() else f"{t.day}.{t.month}.{t.year}, {t:%H:%M}"


class _Link(QWidget):
    """The line from the card to the circle, solid at the card and gone at the circle."""
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents); self.a = self.b = None

    def paintEvent(self, _e) -> None:
        if self.a is None:
            return
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(self.a, self.b)
        c = QColor(T()["accent_primary"]); g.setColorAt(0, c)
        c.setAlpha(0); g.setColorAt(1, c)
        pen = QPen(g, 2); pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
        p.drawLine(self.a, self.b)


class _Grip(QLabel):
    """Six dots left of the title: drag the card somewhere else; it keeps that place while you zoom."""
    def __init__(self, card):
        super().__init__(objectName="cardGrip")
        self.card, self._from = card, None
        self.setPixmap(icon("grip", T()["fg_muted"], 16).pixmap(16, 16))
        self.setCursor(Qt.OpenHandCursor); self.setToolTip(tr("Drag to move")); self.setFixedSize(18, 22)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.LeftButton:
            self._from = e.globalPosition().toPoint(); self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e) -> None:
        if self._from is not None:
            p = e.globalPosition().toPoint()
            self.card.shift += p - self._from; self._from = p
            self.card.place()

    def mouseReleaseEvent(self, e) -> None:
        self._from = None; self.setCursor(Qt.OpenHandCursor)


class CommentCard(QFrame):
    def __init__(self, view, on_send, on_edit, on_delete, on_delete_circle, on_close):
        super().__init__(view.viewport())
        self.view, self.k, self.mark, self.uid = view, -1, None, ""
        self._on = dict(send=on_send, edit=on_edit, delete=on_delete, circle=on_delete_circle, close=on_close)
        self._editing = -1
        self.shift = QPoint()                       # where you dragged it, from its own place beside the circle
        self.setObjectName("commentCard"); self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(W)
        self.link = _Link(view.viewport())
        v = QVBoxLayout(self); v.setContentsMargins(12, 10, 12, 12); v.setSpacing(8)
        head = QHBoxLayout(); head.setSpacing(4)
        self.grip = _Grip(self); head.addWidget(self.grip)
        self.title = QLabel("", objectName="h3"); head.addWidget(self.title, 1)
        self.b_more = self._tool("more", tr("More"))
        self.b_more.clicked.connect(self._menu)
        self.b_close = self._tool("x", tr("Close (Esc)")); self.b_close.clicked.connect(self.close_card)
        head.addWidget(self.b_more); head.addWidget(self.b_close)
        v.addLayout(head)
        self.list = QWidget(); self.list_l = QVBoxLayout(self.list)
        self.list_l.setContentsMargins(0, 0, 0, 0); self.list_l.setSpacing(8)
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True); self.scroll.setWidget(self.list)
        self.scroll.setFrameShape(QFrame.NoFrame); self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.scroll, 1)
        self.editor = QPlainTextEdit(objectName="commentEditor")
        self.editor.setPlaceholderText(tr("Write a comment …")); self.editor.setFixedHeight(64)
        self.editor.setAccessibleName(tr("Comment"))
        v.addWidget(self.editor)
        row = QHBoxLayout(); row.addStretch(1)
        self.b_cancel = QPushButton(tr("Cancel")); self.b_cancel.clicked.connect(self.close_card)
        self.b_send = QPushButton(tr("Send")); self.b_send.setProperty("class", "primary")
        self.b_send.setToolTip(tr("Send") + "  (⌘↩)"); self.b_send.clicked.connect(self._send)
        row.addWidget(self.b_cancel); row.addWidget(self.b_send)
        v.addLayout(row)
        QShortcut(QKeySequence("Ctrl+Return"), self.editor, self._send)
        self.editor.textChanged.connect(lambda: self.b_send.setEnabled(bool(self.editor.toPlainText().strip())))
        self.hide(); self.link.hide()

    def _tool(self, name: str, tip: str) -> QToolButton:
        b = QToolButton(objectName="cardTool"); b.setAutoRaise(True)
        b.setIcon(icon(name, T()["fg_secondary"], 16)); b.setToolTip(tip); b.setAccessibleName(tip)
        return b

    # ── content ───────────────────────────────────────────
    def show_for(self, k: int, mark: dict, uid: str) -> None:
        if k != self.k:
            self.editor.clear(); self._editing = -1; self.shift = QPoint()
        self.k, self.mark, self.uid = k, mark, uid
        self.title.setText(tr("Comment {n}", n=k + 1))
        while self.list_l.count():
            w = self.list_l.takeAt(0).widget()
            if w is not None:
                w.hide(); w.deleteLater()           # hidden now: deleteLater alone shows it for one more paint
        entries = cm.thread(mark)
        for i, e in enumerate(entries):
            self.list_l.addWidget(self._tile(i, e))
        if not entries:
            self.list_l.addWidget(QLabel(tr("No comment yet. Write the first one below."), objectName="tileSub",
                                         wordWrap=True))
        self.list_l.addStretch(1)
        self._mode()
        self.show(); self.link.show(); self.raise_(); self.place()
        QTimer.singleShot(0, self._settle)          # new tiles get their style first; then the height is right
        self.editor.setFocus()

    def _settle(self) -> None:
        self.place()
        self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())

    def _tile(self, i: int, e: dict) -> QWidget:
        own = cm.is_own(e, self.uid)
        tile = QFrame(objectName="commentTile"); tile.setProperty("own", own)
        tile.setAttribute(Qt.WA_StyledBackground, True)
        tv = QVBoxLayout(tile); tv.setContentsMargins(10, 7, 6, 8); tv.setSpacing(3)
        top = QHBoxLayout(); top.setSpacing(2)
        who = QLabel(f"<b>{e.get('by') or tr('Unknown')}</b>", objectName="tileMeta")
        top.addWidget(who, 1)
        if own:
            b = self._tool("edit", tr("Edit")); b.clicked.connect(lambda _=False, i=i: self._start_edit(i))
            top.addWidget(b)
        d = self._tool("trash", tr("Delete")); d.clicked.connect(lambda _=False, i=i: self._on["delete"](i))
        top.addWidget(d)
        tv.addLayout(top)
        text = QLabel(e.get("text", ""), wordWrap=True); text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        tv.addWidget(text)
        meta = QLabel(when(e.get("at")) + (f"   {tr('edited')}" if e.get("edited") else ""), objectName="tileMeta")
        meta.setToolTip(tr("Edited {t}", t=when(e["edited"])) if e.get("edited") else "")
        tv.addWidget(meta)
        wrap = QWidget(); h = QHBoxLayout(wrap); h.setContentsMargins(0, 0, 0, 0)
        tile.setMaximumWidth(int((min(W, self.parentWidget().width() - 16) - 36) * 0.88))
        if own:
            h.addStretch(1); h.addWidget(tile)
        else:
            h.addWidget(tile); h.addStretch(1)
        return wrap

    def _start_edit(self, i: int) -> None:
        self._editing = i
        self.editor.setPlainText(cm.thread(self.mark)[i]["text"]); self.editor.setFocus()
        self._mode()

    def _mode(self) -> None:
        self.b_send.setText(tr("Save") if self._editing >= 0 else tr("Send"))
        self.b_send.setEnabled(bool(self.editor.toPlainText().strip()))

    def _send(self) -> None:
        text = self.editor.toPlainText().strip()
        if not text:
            return
        i, self._editing = self._editing, -1
        self.editor.clear()
        if i >= 0:
            self._on["edit"](i, text)
        else:
            self._on["send"](text)

    def _menu(self) -> None:
        m = QMenu(self)
        m.addAction(icon("trash", T()["accent_error"], 16), tr("Delete Circle"), self._on["circle"])
        m.exec(self.b_more.mapToGlobal(self.b_more.rect().bottomLeft()))

    def close_card(self) -> None:
        if not self.isVisible():
            return
        self.editor.clear(); self._editing = -1
        self.hide(); self.link.hide()
        k, self.k = self.k, -1
        self._on["close"](k)

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key_Escape:
            self.close_card(); return
        super().keyPressEvent(e)

    # ── place ─────────────────────────────────────────────
    def place(self) -> None:
        if self.mark is None or not self.isVisible():
            return
        vp = self.parentWidget().rect()
        w = min(W, vp.width() - 16)                 # a narrow image: the card fits inside it
        self.setFixedWidth(w)
        c = self.view.mapFromScene(float(self.mark["x"]), float(self.mark["y"]))
        r = float(self.mark["r"]) / max(self.view._view[2], 1e-6)       # _view[2]: image px per screen px
        need = self.list_l.totalHeightForWidth(w - 24 - 12)           # wrapped tiles at the card's width
        h = min(460, max(220, need + 170), vp.height() - 16)          # 170: head, editor, buttons
        self.setFixedHeight(h)
        right = c.x() + r + GAP
        x = right if right + w <= vp.width() - 8 or c.x() - r - GAP - w < 8 else c.x() - r - GAP - w
        x = min(max(8, x), vp.width() - w - 8)
        y = c.y() - h // 2
        x, y = x + self.shift.x(), y + self.shift.y()
        x = min(max(8, x), vp.width() - w - 8); y = min(max(8, y), vp.height() - h - 8)
        self.setGeometry(QRect(int(x), int(y), w, h))
        a = QPointF(x if x > c.x() else x + w, min(max(y + 24, c.y()), y + h - 24))     # card edge
        if x <= c.x() <= x + w:                     # dragged above or below the circle: the line leaves top or bottom
            a = QPointF(min(max(x + 24, c.x()), x + w - 24), y if y > c.y() else y + h)
        ang = math.atan2(a.y() - c.y(), a.x() - c.x())
        b = QPointF(c.x() + r * math.cos(ang), c.y() + r * math.sin(ang))                # circle edge
        self.link.setGeometry(vp); self.link.a, self.link.b = a, b
        self.link.update(); self.link.raise_(); self.raise_()
