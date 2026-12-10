"""The image view: pixmap + cell contours on a QGraphicsScene, with zoom/pan
and the three tools (select, draw a cell freehand, drag a background ROI)."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (
    QFrame, QGraphicsEllipseItem, QGraphicsPathItem, QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene,
    QGraphicsSimpleTextItem, QGraphicsView,
)

TOOL_SELECT, TOOL_DRAW, TOOL_ROI, TOOL_NOTE = "select", "draw", "roi", "note"
# One meaning per colour; the legend under the image uses the same table.
CONTOUR_COLORS = {"keep": "#1B7A4D", "open": "#FFFFFF", "halo": "#2B2F36", "gone": "#8A8F99",
                  "sel": "#2161D9", "warn": "#C77A12", "roi": "#2161D9", "field": "#6A4FC4",
                  "note": "#6A4FC4"}
# Pen per state: (colour key, width, line style). Orange is solid and thick: the
# dashed thin line was hard to see.
CONTOUR_PENS = {"keep": ("keep", 2.5, Qt.SolidLine), "open": ("open", 2.5, Qt.SolidLine),
                "warn": ("warn", 3.0, Qt.SolidLine), "gone": ("gone", 1.5, Qt.DashLine),
                "sel": ("sel", 3.0, Qt.SolidLine), "unsure": ("warn", 2.5, Qt.DashLine)}


def contour_state(r: dict) -> str:
    if r["status"] == "discarded" or r.get("edge"):
        return "gone"
    if r.get("unsure"):
        return "unsure"
    if r["status"] == "excluded" or (r.get("i0_warning") and not r.get("confirmed")):
        return "warn"
    return "keep" if r.get("confirmed") else "open"


def to_qimage(rgb: np.ndarray) -> QImage:
    a = np.ascontiguousarray(rgb[..., :3].astype(np.uint8))
    h, w, _ = a.shape
    return QImage(a.data, w, h, 3 * w, QImage.Format_RGB888).copy()


def cell_path(mask: np.ndarray, x0: int, y0: int) -> QPainterPath:
    """Outline of a boolean mask (bbox crop at x0/y0) as a painter path."""
    from skimage.measure import find_contours
    path = QPainterPath()
    padded = np.pad(mask, 1).astype(np.uint8)
    for c in find_contours(padded, 0.5):
        pts = [QPointF(x + x0 - 1 + 0.5, y + y0 - 1 + 0.5) for y, x in c]
        if len(pts) > 2:
            path.moveTo(pts[0])
            for p in pts[1:]:
                path.lineTo(p)
            path.closeSubpath()
    return path


LEGEND = [("open", "counted, not confirmed yet"), ("keep", "confirmed by you"),
          ("warn", "I₀ warning – check, then confirm"), ("gone", "discarded by you"), ("sel", "selected"),
          ("note", "has a note"), ("field", "I₀ fields 1–3 of the selected"), ("mark", "comment (tool 3)")]


def legend_icon(kind: str, fill_alpha: float = 0.0) -> QPixmap:
    """Swatch drawn exactly like the contour it explains."""
    pm = QPixmap(24, 14); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    c = CONTOUR_COLORS
    if kind == "field":
        p.setPen(QPen(QColor(c["field"]), 2)); p.drawRect(QRectF(8, 3, 8, 8))
    elif kind == "mark":
        for col, w in ((c["halo"], 3.5), (c["open"], 1.5)):
            p.setPen(QPen(QColor(col), w, Qt.DashLine)); p.drawEllipse(QRectF(6, 1, 12, 12))
    elif kind == "note":
        p.setPen(Qt.NoPen); p.setBrush(QColor(c["note"])); p.drawEllipse(QRectF(6, 1, 12, 12))
    else:
        key, width, style = CONTOUR_PENS[kind]
        if kind == "open":                                       # white needs its dark rim
            p.setPen(QPen(QColor(c["halo"]), width + 2)); p.drawRoundedRect(QRectF(2, 2, 20, 10), 4, 4)
        p.setPen(QPen(QColor(c[key]), width, style))
        if fill_alpha:
            f = QColor(c[kind]); f.setAlphaF(fill_alpha); p.setBrush(f)
        p.drawRoundedRect(QRectF(2, 2, 20, 10), 4, 4)
    p.end()
    return pm


class ImageView(QGraphicsView):
    """Navigation as in ErysReview's canvas: the view is a centre and a scale (image px per
    widget px) set in one place, no scroll bars, never zoomed out past the whole image.
    The centre may go up to an image edge, so any nucleus can sit in the middle."""
    MIN_SCALE = 1 / 64
    ZOOM_STEP = 0.85            # one wheel notch
    cellClicked = Signal(int)                 # 0 = background
    polygonDrawn = Signal(list)               # [[x, y], ...] image px
    roiDrawn = Signal(list)                   # [x0, y0, x1, y1]
    i0Moved = Signal(int, float, float)       # Select on a shown I₀ field: field k (0-based) dragged to x, y
    menuRequested = Signal()                  # right click on the image
    noteClicked = Signal(int)                 # tool "Note": the cell clicked
    markDrawn = Signal(float, float, float)   # tool "Note" next to cells: a new comment circle x, y, r
    markClicked = Signal(int)                 # tool "Note" on an existing comment circle (index)
    proposalClicked = Signal(int)             # review round 2: a pale candidate (index)
    moved = Signal()                          # zoomed or scrolled: the decision pill follows

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTransformationAnchor(QGraphicsView.NoAnchor)
        self.setResizeAnchor(QGraphicsView.NoAnchor)
        self.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setFocusPolicy(Qt.NoFocus)        # hotkeys stay with the window
        self._view = (0.0, 0.0, 1.0)           # centre x, y, scale
        self._view_fit = True
        self._pan: tuple | None = None          # (press pos, cx, cy) while dragging the image
        self._pix = QGraphicsPixmapItem()
        self._pix.setTransformationMode(Qt.SmoothTransformation)
        self.scene().addItem(self._pix)
        self._labels: np.ndarray | None = None
        self._cell_items: dict[int, list] = {}            # cid -> [halo, contour, note dot?]
        self._rows: list[dict] = []
        self._selected = 0
        self._roi_item: QGraphicsRectItem | None = None
        self._field_items: list = []
        self._field_pts: list = []
        self._field_half = 0.0
        self._field_drag, self._field_from = -1, None   # Select on a shown field: field being dragged, press point
        self.setMouseTracking(True)                       # tool I₀: open hand over a field
        self._mark_items: list = []
        self._marks: list = []
        self._badges: list = []                         # scene points of the circles' numbers
        self._mark_start: QPointF | None = None
        self._mark_temp = None
        self.fields_visible = True
        self._tool = TOOL_SELECT
        self._drag_start: QPointF | None = None
        self._draw_pts: list[QPointF] = []
        self._draw_item: QGraphicsPathItem | None = None
        self._temp_rect: QGraphicsRectItem | None = None
        self._press_pos = None
        self.contours_visible = True
        self.colors = CONTOUR_COLORS
        self.fill_kept, self.fill_alpha = True, 0.35   # display preference (app.json)
        self._prop_items: list = []                       # (index, path item) of the pale candidates

    # ── content ─────────────────────────────────────────────
    def set_pixmap(self, rgb: np.ndarray, fit: bool = False) -> None:
        self._pix.setPixmap(QPixmap.fromImage(to_qimage(rgb)))
        if fit or self._view_fit:
            self.fit()
        else:
            self._apply_view(*self._view)

    # ── view: centre and scale ──────────────────────────────
    def _size(self) -> tuple[int, int]:
        r = self._pix.pixmap().rect()
        return max(r.width(), 1), max(r.height(), 1)

    def _fit_scale(self) -> float:
        w, h = self._size()
        return max(w / max(self.viewport().width(), 2), h / max(self.viewport().height(), 2))

    def _apply_view(self, cx: float, cy: float, scale: float) -> None:
        """The one place that moves the view."""
        w, h = self._size()
        W, H = max(self.viewport().width(), 2), max(self.viewport().height(), 2)
        fit = self._fit_scale()
        scale = min(max(scale, self.MIN_SCALE), fit)
        self._view_fit = scale >= fit * (1 - 1e-9)
        hw, hh = scale * W / 2, scale * H / 2

        def clamp(c: float, n: int, half: float) -> float:   # a side that fits stays centred
            return n / 2 if half * 2 >= n else min(max(c, 0.0), float(n))
        cx, cy = clamp(cx, w, hw), clamp(cy, h, hh)
        self._view = (cx, cy, scale)
        k, x0, y0 = 1 / scale, cx - hw, cy - hh
        self.setSceneRect(QRectF(x0, y0, 2 * hw, 2 * hh))
        self.setTransform(QTransform(k, 0, 0, k, -x0 * k, -y0 * k))
        self.viewport().update()
        self.moved.emit()

    def fit(self) -> None:
        w, h = self._size()
        self._apply_view(w / 2, h / 2, self._fit_scale())

    def zoom_to(self, x: float, y: float, size: float = 220) -> None:
        """`size` image px across the shorter side of the view, centred on x, y."""
        self._apply_view(x, y, size / max(min(self.viewport().width(), self.viewport().height()), 2))

    def centerOn(self, x: float, y: float) -> None:          # noqa: N802 — keeps Qt's name
        self._apply_view(x, y, self._view[2])

    def is_fit(self) -> bool:
        return self._view_fit

    def resizeEvent(self, e) -> None:
        """Sidebar in or out, another monitor: the same spot stays in the middle."""
        super().resizeEvent(e)
        if self._view_fit:
            self.fit()
        else:
            self._apply_view(*self._view)

    def set_proposals(self, props: list, selected: int = -1) -> None:
        """Round 2: pale candidates as their own contours; approved ones are drawn cells by now."""
        for _, it in self._prop_items:
            self.scene().removeItem(it)
        self._prop_items = []
        for i, d in enumerate(props):
            if d["state"] == "approved" or d.get("edge") or len(d["poly"]) < 3:
                continue
            path = QPainterPath(QPointF(*d["poly"][0]))
            for x, y in d["poly"][1:]:
                path.lineTo(x, y)
            path.closeSubpath()
            key, width, style = CONTOUR_PENS["sel" if i == selected else "gone" if d["state"] == "rejected" else "warn"]
            pen = QPen(QColor(self.colors[key]), width, Qt.DashLine if d["state"] == "unsure" and i != selected else style)
            pen.setCosmetic(True)
            it = self.scene().addPath(path, pen); it.setZValue(2.5); it.setVisible(self.contours_visible)
            self._prop_items.append((i, it))

    def proposal_at(self, x: float, y: float) -> int:
        for i, it in self._prop_items:
            if it.path().contains(QPointF(x, y)):
                return i
        return -1

    def set_cells(self, labels: np.ndarray, rows: list[dict], selected: int = 0) -> None:
        from scipy import ndimage as ndi
        for items in self._cell_items.values():
            for it in items:
                self.scene().removeItem(it)
        self._cell_items.clear()
        self._labels = labels
        objs = ndi.find_objects(labels)
        for r in rows:
            cid = r["cell"]
            sl = objs[cid - 1] if cid - 1 < len(objs) else None
            if sl is None:
                continue
            path = cell_path(labels[sl] == cid, sl[1].start, sl[0].start)
            halo = QGraphicsPathItem(path); halo.setZValue(1.9)       # dark rim under a white contour
            p = QGraphicsPathItem(path); p.setZValue(2)
            items = [halo, p]
            if r.get("rim_marked"):            # knee: the trimmed contour inside, in the same colour
                from ..measures.rim import trim_mask
                inner = QGraphicsPathItem(cell_path(trim_mask(labels[sl] == cid, r["rim_width_px"], None),
                                                    sl[1].start, sl[0].start))
                inner.setZValue(2.1); inner.setData(0, "inner")
                items.append(inner)
            if r.get("has_note"):
                dot = QGraphicsEllipseItem(-7, -7, 14, 14)
                dot.setBrush(QBrush(QColor(self.colors["note"]))); dot.setPen(QPen(Qt.white, 1))
                dot.setFlag(QGraphicsEllipseItem.ItemIgnoresTransformations)
                dot.setPos(sl[1].stop, sl[0].start); dot.setZValue(5)
                items.append(dot)
            for it in items:
                self.scene().addItem(it)
            self._cell_items[cid] = items
        self.restyle(rows, selected)

    def set_fill(self, on: bool, alpha: float) -> None:
        self.fill_kept, self.fill_alpha = on, alpha
        self.restyle(self._rows, self._selected)

    def restyle(self, rows: list[dict], selected: int) -> None:
        """Contours carry no text: number and values are in the side panel."""
        self._rows, self._selected = rows, selected
        for r in rows:
            items = self._cell_items.get(r["cell"])
            if not items:
                continue
            halo, p = items[0], items[1]
            state = contour_state(r)
            key, width, style = CONTOUR_PENS["sel" if r["cell"] == selected else state]
            pen = QPen(QColor(self.colors[key]), width, style); pen.setCosmetic(True)
            p.setPen(pen)
            for it in items[2:]:               # whichever version counts is solid, the other dashed
                if it.data(0) == "inner":
                    trim = bool(r.get("rim_trim"))
                    ip = QPen(pen); ip.setStyle(Qt.SolidLine if trim else Qt.DashLine); it.setPen(ip)
                    if trim:
                        pen = QPen(pen); pen.setStyle(Qt.DashLine); p.setPen(pen)
            rim = QPen(QColor(self.colors["halo"]), width + 2); rim.setCosmetic(True)
            halo.setPen(rim)
            halo.setVisible(self.contours_visible and key == "open")
            if self.fill_kept and state == "keep":
                fill = QColor(self.colors["keep"]); fill.setAlphaF(self.fill_alpha)
                p.setBrush(QBrush(fill))
            else:
                p.setBrush(Qt.NoBrush)
            for it in items[1:]:
                it.setVisible(self.contours_visible)

    def set_roi(self, roi: list | None) -> None:
        if self._roi_item is not None:
            self.scene().removeItem(self._roi_item)
            self._roi_item = None
        if roi:
            x0, y0, x1, y1 = roi
            pen = QPen(QColor(self.colors["roi"]), 2, Qt.DashDotLine); pen.setCosmetic(True)
            self._roi_item = self.scene().addRect(QRectF(QPointF(x0, y0), QPointF(x1, y1)).normalized(), pen)
            self._roi_item.setZValue(4)

    def set_fields(self, pts: list, size: int) -> None:
        """The selected cell's I₀ background fields, numbered 1, 2, 3 as in the side panel."""
        for it in self._field_items:
            self.scene().removeItem(it)
        self._field_items = []
        half = size / 2
        col = QColor(self.colors["field"])
        pen = QPen(col, 2.0); pen.setCosmetic(True)
        f = QFont(); f.setPointSize(11); f.setBold(True)
        self._field_pts, self._field_half = [tuple(p) for p in pts], half
        for k, (x, y) in enumerate(pts, start=1):
            box = self.scene().addRect(QRectF(x - half, y - half, size, size), pen)
            num = QGraphicsSimpleTextItem(str(k)); num.setFont(f); num.setBrush(QBrush(col))
            num.setFlag(QGraphicsSimpleTextItem.ItemIgnoresTransformations)
            num.setPos(x + half + 1, y - half - 2)
            self.scene().addItem(num)
            for it in (box, num):
                it.setZValue(4); it.setVisible(self.fields_visible)
                self._field_items.append(it)

    def set_fields_visible(self, on: bool) -> None:
        self.fields_visible = on
        for it in self._field_items:
            it.setVisible(on)

    def set_contours_visible(self, on: bool) -> None:
        self.contours_visible = on
        for it in self._mark_items + [it for _, it in self._prop_items]:
            it.setVisible(on)
        self.restyle(self._rows, self._selected)

    # ── tools ───────────────────────────────────────────────
    def contextMenuEvent(self, e):
        self.menuRequested.emit()
        e.accept()

    def _mark_pens(self):
        rim = QPen(QColor(self.colors["halo"]), 4.5, Qt.DashLine); rim.setCosmetic(True)
        line = QPen(QColor(self.colors["open"]), 2.5, Qt.DashLine); line.setCosmetic(True)
        return rim, line

    def set_marks(self, marks: list) -> None:
        """Comment circles anywhere in the image: dashed white with a dark rim, numbered 1, 2, …"""
        for it in self._mark_items:
            self.scene().removeItem(it)
        self._mark_items, self._marks, self._badges = [], list(marks), []
        rim, line = self._mark_pens()
        f = QFont(); f.setPointSize(11); f.setBold(True)
        for k, m in enumerate(marks, start=1):
            x, y, r = float(m["x"]), float(m["y"]), float(m["r"])
            box = QRectF(x - r, y - r, 2 * r, 2 * r)
            under = self.scene().addEllipse(box, rim); over = self.scene().addEllipse(box, line)
            badge = QGraphicsEllipseItem(-9, -9, 18, 18)
            badge.setBrush(QBrush(QColor("#FFFFFF"))); badge.setPen(QPen(QColor(self.colors["halo"]), 2))
            badge.setFlag(QGraphicsEllipseItem.ItemIgnoresTransformations)
            badge.setPos(x + r * 0.71, y - r * 0.71); self._badges.append(badge.pos())
            num = QGraphicsSimpleTextItem(str(k), badge); num.setFont(f)
            num.setBrush(QBrush(QColor(self.colors["halo"])))
            num.setPos(-num.boundingRect().width() / 2, -num.boundingRect().height() / 2)
            self.scene().addItem(badge)
            for it in (under, over, badge):
                it.setZValue(6); it.setVisible(self.contours_visible)
                self._mark_items.append(it)

    def badge_point(self, k: int):
        """Viewport px of comment circle k's number."""
        return self.mapFromScene(self._badges[k])

    def badge_at(self, p) -> int:
        """The comment circle whose number is under viewport point p (the badge is 18 px), else -1."""
        if not self.contours_visible:
            return -1
        for k in range(len(self._badges)):
            d = self.badge_point(k) - p.toPoint()
            if d.x() * d.x() + d.y() * d.y() <= 11 * 11:
                return k
        return -1

    def mark_at(self, x: float, y: float) -> int:
        """Index of the comment circle at x, y (the smallest one if they overlap), else -1."""
        hits = [(float(m["r"]), k) for k, m in enumerate(self._marks)
                if (x - float(m["x"])) ** 2 + (y - float(m["y"])) ** 2 <= float(m["r"]) ** 2]
        return min(hits)[1] if hits else -1

    def cell_at(self, x: float, y: float) -> int:
        if self._labels is None:
            return 0
        h, w = self._labels.shape
        x, y = int(x), int(y)
        return int(self._labels[y, x]) if 0 <= x < w and 0 <= y < h else 0

    def set_tool(self, tool: str) -> None:
        self.cancel_field_drag()
        self._tool = tool
        self.viewport().setCursor(Qt.OpenHandCursor if tool == TOOL_SELECT else Qt.CrossCursor)

    def _zoom_at(self, pos, factor: float) -> None:
        """Scale × factor (< 1 = closer) around a viewport point: the image point under it stays put."""
        p = self.mapToScene(pos.toPoint())
        cx, cy, s = self._view
        new = min(max(s * factor, self.MIN_SCALE), self._fit_scale())
        r = new / s
        self._apply_view(p.x() + (cx - p.x()) * r, p.y() + (cy - p.y()) * r, new)

    def wheelEvent(self, e):
        """Mouse wheel: zoom around the mouse. Trackpad, two fingers: move the picture (⌘ held: zoom)."""
        from PySide6.QtGui import QInputDevice
        pad = (e.phase() != Qt.NoScrollPhase or e.device().type() == QInputDevice.DeviceType.TouchPad)
        if pad and not e.modifiers() & Qt.ControlModifier:      # ControlModifier is ⌘ on macOS
            d = e.pixelDelta() if not e.pixelDelta().isNull() else e.angleDelta() / 8
            cx, cy, s = self._view
            self._apply_view(cx - d.x() * s, cy - d.y() * s, s)
            return
        d = e.angleDelta().y()
        if d:
            self._zoom_at(e.position(), self.ZOOM_STEP ** (d / 120.0))

    def viewportEvent(self, e):
        """Trackpad pinch: fingers apart zooms in, together zooms out, around the fingers."""
        if e.type() == QEvent.NativeGesture and e.gestureType() == Qt.ZoomNativeGesture:
            self._zoom_at(e.position(), 1.0 / max(1.0 + e.value(), 0.2))
            return True
        return super().viewportEvent(e)

    def mousePressEvent(self, e):
        pos = self.mapToScene(e.position().toPoint())
        if e.button() == Qt.LeftButton and (k := self.badge_at(e.position())) >= 0:
            self.markClicked.emit(k)                # the number opens the comments, with any tool
            return
        if e.button() == Qt.LeftButton and self._tool == TOOL_SELECT and self.fields_visible:
            k = self.field_at(pos.x(), pos.y())
            if k >= 0:                              # a shown field wins over panning; it moves on release
                self._field_drag, self._field_from = k, pos
                self._press_pos = e.position()
                self.viewport().setCursor(Qt.ClosedHandCursor)
                return
        if e.button() == Qt.MiddleButton or (e.button() == Qt.LeftButton and self._tool == TOOL_SELECT):
            self._pan = (e.position(), self._view[0], self._view[1])
            self._press_pos = e.position()
            if self._tool == TOOL_SELECT:
                self.viewport().setCursor(Qt.ClosedHandCursor)
            return
        if e.button() == Qt.LeftButton and self._tool == TOOL_DRAW:
            self._draw_pts = [pos]
            pen = QPen(QColor(self.colors["warn"]), 2); pen.setCosmetic(True)
            self._draw_item = self.scene().addPath(QPainterPath(pos), pen)
            self._draw_item.setZValue(5)
            return
        if e.button() == Qt.LeftButton and self._tool == TOOL_NOTE:
            cid, k = self.cell_at(pos.x(), pos.y()), self.mark_at(pos.x(), pos.y())
            if cid:                                 # a cell wins, even inside a comment circle
                self.noteClicked.emit(cid)
            elif k >= 0:
                self.markClicked.emit(k)
            else:                                   # next to the cells: drag a comment circle
                self._mark_start = pos
                self._mark_temp = self.scene().addEllipse(QRectF(pos, pos), self._mark_pens()[1])
                self._mark_temp.setZValue(6)
            return
        if e.button() == Qt.LeftButton and self._tool == TOOL_ROI:
            self._drag_start = pos
            pen = QPen(QColor(self.colors["roi"]), 2, Qt.DashLine); pen.setCosmetic(True)
            self._temp_rect = self.scene().addRect(QRectF(pos, pos), pen)
            self._temp_rect.setZValue(5)
            return
        self._press_pos = e.position()
        super().mousePressEvent(e)

    def field_at(self, x: float, y: float) -> int:
        """Index of the I₀ field under the point (a few px slack), -1 if none."""
        slack = self._field_half + 3
        for k, (fx, fy) in enumerate(self._field_pts):
            if abs(x - fx) <= slack and abs(y - fy) <= slack:
                return k
        return -1

    def _offset_field(self, k: int, dx: float, dy: float) -> None:
        box, num = self._field_items[2 * k:2 * k + 2]      # set_fields adds them in pairs
        box.setPos(dx, dy)
        x, y = self._field_pts[k]
        num.setPos(x + dx + self._field_half + 1, y + dy - self._field_half - 2)

    def cancel_field_drag(self) -> bool:
        """Esc while dragging an I₀ field: put it back. True if there was a drag."""
        if self._field_drag < 0:
            return False
        self._offset_field(self._field_drag, 0, 0)
        self._field_drag, self._press_pos = -1, None
        self.viewport().setCursor(Qt.OpenHandCursor)
        return True

    def mouseMoveEvent(self, e):
        if self._pan is not None:
            p0, cx, cy = self._pan
            s = self._view[2]
            self._apply_view(cx - (e.position().x() - p0.x()) * s, cy - (e.position().y() - p0.y()) * s, s)
            return
        pos = self.mapToScene(e.position().toPoint())
        if self._field_drag >= 0:
            d = pos - self._field_from
            self._offset_field(self._field_drag, d.x(), d.y())
            return
        if self._draw_item is not None:
            self._draw_pts.append(pos)
            path = QPainterPath(self._draw_pts[0])
            for p in self._draw_pts[1:]:
                path.lineTo(p)
            self._draw_item.setPath(path)
            return
        if self._temp_rect is not None:
            self._temp_rect.setRect(QRectF(self._drag_start, pos).normalized())
            return
        if self._mark_temp is not None:
            r = (pos - self._mark_start).manhattanLength()
            c = self._mark_start
            self._mark_temp.setRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r))
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._pan is not None and e.button() in (Qt.LeftButton, Qt.MiddleButton):
            self._pan = None
        if self._field_drag >= 0:
            k, self._field_drag = self._field_drag, -1
            pos = self.mapToScene(e.position().toPoint())
            self.viewport().setCursor(Qt.OpenHandCursor)
            moved = (e.position() - self._press_pos).manhattanLength() if self._press_pos is not None else 99
            self._press_pos = None
            if moved >= 4:
                self.i0Moved.emit(k, pos.x() - self._field_from.x() + self._field_pts[k][0],
                                  pos.y() - self._field_from.y() + self._field_pts[k][1])
            else:                                   # a click without moving: an ordinary select
                self._offset_field(k, 0, 0)
                self.cellClicked.emit(self.cell_at(pos.x(), pos.y()))
            return
        if self._mark_temp is not None:
            c = self._mark_start
            r = self._mark_temp.rect().width() / 2
            self.scene().removeItem(self._mark_temp)
            self._mark_temp, self._mark_start = None, None
            self.markDrawn.emit(c.x(), c.y(), r if r >= 8 else 40.0)   # a plain click: default circle
            return
        if self._draw_item is not None:
            self.scene().removeItem(self._draw_item)
            self._draw_item = None
            pts = [[p.x(), p.y()] for p in self._draw_pts]
            self._draw_pts = []
            if len(pts) >= 5:
                self.polygonDrawn.emit(pts)
            return
        if self._temp_rect is not None:
            r = self._temp_rect.rect()
            self.scene().removeItem(self._temp_rect)
            self._temp_rect = None
            if r.width() >= 5 and r.height() >= 5:
                self.roiDrawn.emit([r.left(), r.top(), r.right(), r.bottom()])
            return
        if self._tool == TOOL_SELECT and e.button() == Qt.LeftButton and self._press_pos is not None:
            moved = (e.position() - self._press_pos).manhattanLength()
            self._press_pos = None
            if moved < 4 and self._labels is not None:
                p = self.mapToScene(e.position().toPoint())
                x, y = int(p.x()), int(p.y())
                h, w = self._labels.shape
                k = self.proposal_at(p.x(), p.y())
                if k >= 0 and not (0 <= x < w and 0 <= y < h and self._labels[y, x]):
                    self.proposalClicked.emit(k)
                else:
                    self.cellClicked.emit(int(self._labels[y, x]) if 0 <= x < w and 0 <= y < h else 0)
        self.viewport().setCursor(Qt.OpenHandCursor if self._tool == TOOL_SELECT else Qt.CrossCursor)


def _mirrored(fn):
    """Split view: what the left side shows of cells and fields, the right side (twin) shows too."""
    def f(self, *a, **k):
        fn(self, *a, **k)
        if self.twin is not None:
            getattr(self.twin, fn.__name__)(*a, **k)
    f.__name__ = fn.__name__
    return f


ImageView.twin = None
for _n in ("set_cells", "restyle", "set_proposals", "set_marks", "set_fields", "set_contours_visible",
           "set_fields_visible", "set_fill"):
    setattr(ImageView, _n, _mirrored(getattr(ImageView, _n)))
