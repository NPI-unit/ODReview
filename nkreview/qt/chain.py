"""The workflow chain (spec 003 §8, mockup ablauf-kette.html v2): seven station nodes on an
n8n-style canvas. 100 % by default, zoom kept between 80 and 150 %; a narrow panel scrolls
sideways instead of shrinking. A click on a node opens that station's window."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QGraphicsObject, QGraphicsScene, QGraphicsView, QHBoxLayout,
                               QLabel, QToolButton, QVBoxLayout, QWidget)

from ..i18n import tr
from ..pipeline import stations as stn
from .icons import pixmap
from .style import T

W, H, GAP, Y = 128, 96, 36, 40
ZMIN, ZMAX = 0.8, 1.5
ICONS = {"images": "st_import", "detect": "st_detect", "probability": "st_prob", "review": "st_review",
         "labels": "st_labels", "measure": "st_measure", "export": "st_export"}


class StationNode(QGraphicsObject):
    def __init__(self, chain: "Chain", st: dict, progress: tuple[int, int] | None):
        super().__init__()
        self.chain, self.st, self.progress = chain, st, progress
        self.setCursor(Qt.PointingHandCursor)
        self.setAcceptHoverEvents(True)
        self._hover = False
        tip = tr(st["label"])
        if st["needed_by"]:
            tip += "\n" + tr("Needed by {who}", who=", ".join(st["needed_by"]))
        self.setToolTip(tip)

    def boundingRect(self) -> QRectF:
        return QRectF(-10, -10, W + 20, H + 34)

    def paint(self, p: QPainter, opt, widget=None) -> None:
        t, st = T(), self.st
        on = st["enabled"]
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(t["accent_primary"] if self._hover else t["border"]), 1.5 if self._hover else 1)
        if not on:
            pen.setStyle(Qt.DashLine)
        p.setPen(pen); p.setBrush(QColor(t["panel_bg"]))
        p.drawRoundedRect(QRectF(0, 0, W, H), 14, 14)
        p.setOpacity(1 if on else 0.45)
        p.drawPixmap(int(W / 2 - 13), 14, pixmap(ICONS[st["key"]], t["accent_primary"] if on else t["fg_muted"], 26))
        f = QFont(p.font()); f.setPixelSize(13); f.setBold(True); p.setFont(f)
        p.setPen(QColor(t["fg"])); p.drawText(QRectF(4, 44, W - 8, 18), Qt.AlignCenter,
                                           p.fontMetrics().elidedText(tr(st["label"]), Qt.ElideRight, W - 12))
        f.setBold(False); f.setPixelSize(11); p.setFont(f); p.setPen(QColor(t["fg_secondary"]))
        p.drawText(QRectF(8, 62, W - 16, 16), Qt.AlignCenter,
                   p.fontMetrics().elidedText(tr(st["summary"]), Qt.ElideRight, W - 16))
        if self.progress and self.progress[1]:
            done, total = self.progress
            bar = QRectF(12, H - 11, W - 24, 3)
            p.setPen(Qt.NoPen); p.setBrush(QColor(t["sidebar_alt_bg"])); p.drawRoundedRect(bar, 1.5, 1.5)
            col = t["state_finished"] if st["key"] == "review" else t["accent_primary"]
            p.setBrush(QColor(col)); p.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * done / total, 3), 1.5, 1.5)
            p.setPen(QColor(t["fg_muted"])); p.drawText(QRectF(0, H + 6, W, 14), Qt.AlignCenter, f"{done} / {total}")
        p.setOpacity(1)
        p.setPen(QPen(QColor(t["fg_muted"]), 1.5))
        if st["key"] != stn.KEYS[0]:
            p.setBrush(QColor(t["panel_bg"])); p.drawEllipse(QPointF(0, H / 2), 4.5, 4.5)
        if st["key"] != stn.KEYS[-1]:
            p.setBrush(QColor(t["fg_muted"])); p.drawEllipse(QPointF(W, H / 2), 4.5, 4.5)
        if st["needed_by"]:                     # needed by another station: a small dot, words in the tooltip
            p.setPen(Qt.NoPen); p.setBrush(QColor(t["accent_warn"])); p.drawEllipse(QPointF(W - 2, 2), 8, 8)
            f.setBold(True); f.setPixelSize(11); p.setFont(f); p.setPen(QColor(t["panel_bg"]))
            p.drawText(QRectF(W - 10, -6, 16, 16), Qt.AlignCenter, "!")

    def hoverEnterEvent(self, e) -> None:
        self._hover = True; self.update()

    def hoverLeaveEvent(self, e) -> None:
        self._hover = False; self.update()

    def mousePressEvent(self, e) -> None:
        # take the press, else the release never reaches the node (and the canvas starts a drag)
        if e.button() == Qt.LeftButton:
            self._down = e.scenePos(); e.accept()
        else:
            super().mousePressEvent(e)

    def mouseReleaseEvent(self, e) -> None:
        if e.button() == Qt.LeftButton and (e.scenePos() - getattr(self, "_down", e.scenePos())).manhattanLength() < 6:
            self.chain.open_station.emit(self.st["key"])


class _Canvas(QGraphicsView):
    zoomed = Signal(float)

    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setFrameShape(QFrame.NoFrame)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setAlignment(Qt.AlignCenter)              # the chain sits in the middle (Finn, 2026-12-11)

    def set_zoom(self, z: float) -> None:
        z = min(max(z, ZMIN), ZMAX)
        self.resetTransform(); self.scale(z, z)
        self.zoomed.emit(z)

    def zoom(self) -> float:
        return self.transform().m11()

    def wheelEvent(self, e) -> None:
        # a mouse wheel (no pixel delta) or ⌘/Ctrl zooms; a trackpad scrolls sideways
        if e.modifiers() & (Qt.ControlModifier | Qt.MetaModifier) or e.pixelDelta().isNull():
            self.set_zoom(self.zoom() * (1.1 if e.angleDelta().y() > 0 else 1 / 1.1))
        else:                                   # trackpad: scroll sideways
            super().wheelEvent(e)

    def drawBackground(self, p: QPainter, rect: QRectF) -> None:
        t = T()
        p.fillRect(rect, QColor(t["canvas_bg"]))
        p.setPen(QPen(QColor(t["border"]), 1.6))
        step = 20
        x0, y0 = int(rect.left()) // step * step, int(rect.top()) // step * step
        for x in range(x0, int(rect.right()) + step, step):
            for y in range(y0, int(rect.bottom()) + step, step):
                p.drawPoint(x, y)


class Chain(QWidget):
    """refresh(study, progress) after every change; progress: station key -> (done, total)."""
    open_station = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = QGraphicsScene(self)
        self.view = _Canvas(self.scene)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.addWidget(self.view)
        bar = QWidget(self.view); bl = QHBoxLayout(bar); bl.setContentsMargins(0, 0, 0, 0); bl.setSpacing(4)
        self.pct = QLabel("100 %", objectName="caption")
        for text, tip, fn in (("−", tr("Zoom Out"), lambda: self.view.set_zoom(self.view.zoom() / 1.1)),
                              (None, "", None),
                              ("+", tr("Zoom In"), lambda: self.view.set_zoom(self.view.zoom() * 1.1)),
                              ("1:1", tr("Actual Size"), lambda: self.view.set_zoom(1.0))):
            if text is None:
                bl.addWidget(self.pct); continue
            b = QToolButton(text=text); b.setToolTip(tip); b.setAccessibleName(tip); b.clicked.connect(fn)
            b.setProperty("class", "zoomBtn"); bl.addWidget(b)
        self.bar = bar
        self.view.zoomed.connect(lambda z: self.pct.setText(f"{z * 100:.0f} %"))

    def refresh(self, study, progress: dict | None = None) -> None:
        self.scene.clear()
        sts = stn.stations(study)
        t = T()
        for i, st in enumerate(sts):
            node = StationNode(self, st, (progress or {}).get(st["key"]))
            node.setPos(i * (W + GAP), Y)
            self.scene.addItem(node)
            if i:
                a, b = QPointF(i * (W + GAP) - GAP + 5, Y + H / 2), QPointF(i * (W + GAP) - 5, Y + H / 2)
                path = QPainterPath(a); path.lineTo(b)
                self.scene.addPath(path, QPen(QColor(t["fg_muted"]), 1.5))
                tip = QPainterPath(b); tip.lineTo(b + QPointF(-7, -4)); tip.lineTo(b + QPointF(-7, 4)); tip.closeSubpath()
                self.scene.addPath(tip, QPen(Qt.NoPen), QColor(t["fg_muted"]))
        self.scene.setSceneRect(QRectF(-24, 0, len(sts) * (W + GAP) - GAP + 48, H + 2 * Y))
        if self.view.transform().isIdentity():
            self.view.set_zoom(1.0)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self.bar.adjustSize()
        self.bar.move(self.view.width() - self.bar.width() - 12, self.view.height() - self.bar.height() - 12)
