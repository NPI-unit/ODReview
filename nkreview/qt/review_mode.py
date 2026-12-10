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

ROUNDS = {1: "Stained nuclei", 2: "Pale nuclei", 3: "Whole image"}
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
ZOOM = 148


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


class StepBar(QWidget):
    """The three rounds as steps; a click goes to that round."""
    def __init__(self, on_round, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(6)
        self.steps: dict[int, QPushButton] = {}
        self.compact = False            # number and count only, the name in the tooltip
        self._now: tuple[int, dict] = (1, {})
        group = QButtonGroup(self)
        for n, label in ROUNDS.items():
            b = QPushButton(); b.setCheckable(True); b.setProperty("class", "step"); b.setFocusPolicy(Qt.NoFocus)
            b.setToolTip(f"Round {n}: {label}" + ("  (G)" if n == 3 else ""))
            b.clicked.connect(lambda _=False, k=n: on_round(k))
            group.addButton(b); lay.addWidget(b); self.steps[n] = b

    def set(self, current: int, counts: dict) -> None:
        """counts: round -> (done, total) or None (not known yet)."""
        self._now = (current, counts)
        for n, b in self.steps.items():
            c = counts.get(n)
            finished = c is not None and c[1] > 0 and c[0] >= c[1] and n != current
            mark = "✓" if finished else str(n)
            count = f"{c[0]}/{c[1]}" if c and n != 3 else ""
            b.setText(f"{mark} {count}".strip() if self.compact else f"{mark}  {ROUNDS[n]}" + (f"  {count}" if count else ""))
            b.setChecked(n == current)


    def set_compact(self, on: bool) -> None:
        if on != self.compact:
            self.compact = on
            self.set(*self._now)


def fit_head(name: QLabel, full: str, steps: StepBar, avail: int, min_name: int = 140) -> None:
    """Image header (2026-12-10): file name, then the rounds. When short of room the name is elided
    in the middle first; only then do the rounds drop their names. `avail`: room for name and rounds."""
    fm, gap = QFontMetrics(name.font()), 12
    steps.set_compact(False)
    wide = steps.sizeHint().width()
    if fm.horizontalAdvance(full) + gap + wide > avail and avail - gap - wide < min_name:
        steps.set_compact(True)
    room = max(40, avail - gap - steps.sizeHint().width())
    name.setText(fm.elidedText(full, Qt.ElideMiddle, room))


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
        # page 0: the nucleus up close
        w = QWidget(); g = QGridLayout(w); g.setContentsMargins(0, 0, 0, 0); g.setHorizontalSpacing(10); g.setVerticalSpacing(2)
        self.z_orig, self.z_con = QLabel(objectName="zoom"), QLabel(objectName="zoom")
        for c, (z, cap) in enumerate(((self.z_orig, "Original"), (self.z_con, "Enhanced contrast"))):
            z.setFixedSize(ZOOM, ZOOM); z.setAlignment(Qt.AlignCenter)
            g.addWidget(z, 0, c); g.addWidget(QLabel(cap, objectName="caption"), 1, c)
        nav = QHBoxLayout(); nav.setSpacing(8)
        self.b_back = QPushButton("‹ Back"); self.b_back.setProperty("class", "big"); self.b_back.clicked.connect(on_back)
        self.b_next = QPushButton("Next nucleus  (S)"); self.b_next.setProperty("class", "big primary")
        self.b_next.clicked.connect(on_next)
        for b in (self.b_back, self.b_next):
            b.setFocusPolicy(Qt.NoFocus)
        nav.addWidget(self.b_back, 1); nav.addWidget(self.b_next, 2)
        g.addLayout(nav, 2, 0, 1, 2)
        self.pages.addWidget(w)
        # page 1: a message (searching, nothing left)
        self.msg = QLabel("", wordWrap=True); self.msg.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.pages.addWidget(self.msg)
        # page 2: the whole image
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(8)
        v.addWidget(QLabel("Look for nuclei without a contour and draw them, then finish the image (Enter).",
                           wordWrap=True))
        tiles = QGridLayout(); tiles.setSpacing(8); self.tiles = []
        for k in range(4):
            f = QFrame(objectName="metricCard"); fl = QVBoxLayout(f); fl.setContentsMargins(10, 8, 10, 8); fl.setSpacing(0)
            val, cap = QLabel("", objectName="tileValue"), QLabel("", objectName="caption")
            fl.addWidget(val); fl.addWidget(cap); tiles.addWidget(f, k // 2, k % 2); self.tiles.append((val, cap))
        v.addLayout(tiles)
        self.whole_note = QLabel("", objectName="caption", wordWrap=True); v.addWidget(self.whole_note)
        self.b_unsure = QPushButton(""); self.b_unsure.setProperty("class", "big"); self.b_unsure.setFocusPolicy(Qt.NoFocus)
        self.b_unsure.setToolTip("Look at the nuclei marked unsure again, one after the other. Optional.")
        self.b_unsure.clicked.connect(on_unsure); v.addWidget(self.b_unsure)
        self.pages.addWidget(w)
        lay.addWidget(self.pages)

    def _head(self, title: str, source: str, done: int, total: int) -> None:
        self.title.setText(title); self.source.setText(source)
        self.bar.setRange(0, max(total, 1)); self.bar.setValue(done); self.bar.setVisible(total > 0)

    def show_nucleus(self, title: str, source: str, done: int, total: int, orig: QPixmap, con: QPixmap) -> None:
        self._head(title, source, done, total)
        self.z_orig.setPixmap(orig); self.z_con.setPixmap(con)
        self.pages.setCurrentIndex(0)

    def show_message(self, title: str, text: str, done: int = 0, total: int = 0) -> None:
        self._head(title, "", done, total)
        self.msg.setText(text); self.pages.setCurrentIndex(1)

    def set_unsure(self, n: int) -> None:
        self.b_unsure.setText(f"Unsure: {n}, look again ›"); self.b_unsure.setVisible(n > 0)

    def show_whole(self, tiles: list[tuple], note: str) -> None:
        self._head("Whole image", "", 0, 0)
        for (val, cap), (v, c) in zip(self.tiles, tiles):
            val.setText(str(v)); cap.setText(c)
        self.whole_note.setText(note); self.pages.setCurrentIndex(2)


def zooms(img: np.ndarray, mask: np.ndarray, contrast: np.ndarray | None) -> tuple[QPixmap, QPixmap]:
    """The nucleus up close, original and enhanced, its outline drawn in the accent colour.
    Without the enhanced image of the whole picture, only the surroundings are enhanced."""
    from scipy import ndimage as ndi
    ys, xs = np.nonzero(mask)
    H, W = mask.shape
    side = int(max(64, 2.6 * max(np.ptp(ys) + 1, np.ptp(xs) + 1)))
    cy, cx = int(ys.mean()), int(xs.mean())
    y0, x0 = max(0, min(cy - side // 2, H - side)), max(0, min(cx - side // 2, W - side))
    y1, x1 = min(H, y0 + side), min(W, x0 + side)
    if contrast is None:
        from ..detection.contrast import contrast_rgb
        m = 120                                    # room for the local background estimate
        Y0, X0, Y1, X1 = max(0, y0 - m), max(0, x0 - m), min(H, y1 + m), min(W, x1 + m)
        con = contrast_rgb(img[Y0:Y1, X0:X1].astype(np.uint8), denoise=False)[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]
    else:
        con = contrast[y0:y1, x0:x1]
    m = mask[y0:y1, x0:x1]
    edge = ndi.binary_dilation(m & ~ndi.binary_erosion(m), iterations=max(1, side // 90))
    col = [int(T()["accent_primary"][i:i + 2], 16) for i in (1, 3, 5)]
    out = []
    for a in (img[y0:y1, x0:x1].astype(np.uint8), con):
        a = a.copy(); a[edge] = col
        out.append(QPixmap.fromImage(to_qimage(a)).scaled(ZOOM, ZOOM, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    return out[0], out[1]
