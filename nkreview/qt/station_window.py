"""Station detail view of the workflow chain (spec 003 §8, mockup station-detail.html v3).

Opens over the chain like n8n's node view: settings of this one station on the left, a live
preview on an image of the study on the right. ‹ › step to the neighbouring station, Esc or ✕
closes. Save writes the study through pipeline.stations.apply (prerequisites, version).
"""

from __future__ import annotations

import copy
from dataclasses import asdict

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontMetrics, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox,
                               QDoubleSpinBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
                               QLabel, QListWidget, QMessageBox, QPushButton, QScrollArea,
                               QMenu, QSizePolicy, QSpinBox, QTableWidget, QTableWidgetItem, QToolButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..i18n import tr
from ..pipeline import stations as stn
from .icons import pixmap
from .style import T

MEASURE_GROUPS = (("Shape", ("area", "diameter_eq", "perimeter", "radius_eq", "axis_major", "axis_minor",
                             "circularity", "solidity")),
                  ("Staining", ("od_mean", "od_sum", "intensity")),
                  ("Edge", ("radial_rim",)))
SHORT = {"area": "Area", "diameter_eq": "Diameter", "perimeter": "Perimeter", "radius_eq": "Radius",
         "axis_major": "Long axis", "axis_minor": "Short axis", "circularity": "Roundness", "solidity": "Solidity",
         "od_mean": "OD (mean)", "od_sum": "OD (integrated)", "intensity": "Brightness", "radial_rim": "Knee",
         "od_foxp3": "FoxP3 OD", "od_dab": "DAB OD"}
COLUMN_OF = {"diameter_eq": "diameter", "radius_eq": "radius", "radial_rim": "rim"}
RESULT_STATIONS = ("detect", "measure")


# ── small building blocks ────────────────────────────────
class Switch(QCheckBox):
    """On/off as a small switch (keyboard: space, like any check box)."""
    def __init__(self, on: bool = False, small: bool = False):
        super().__init__()
        self._w, self._h = (28, 16) if small else (34, 20)
        self.setChecked(on); self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        return QSize(self._w, self._h)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, _):
        t, w, h = T(), self._w - 2, self._h - 2
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen)
        p.setOpacity(1 if self.isEnabled() else 0.5)
        p.setBrush(QColor(t["accent_primary"] if self.isChecked() else t["border"]))
        p.drawRoundedRect(QRectF(0, 1, w, h), h / 2, h / 2)
        p.setBrush(QColor(t["panel_bg"]))
        d = h - 4
        p.drawEllipse(QRectF(w - d - 2 if self.isChecked() else 2, 3, d, d))


def _section(text: str) -> QLabel:
    return QLabel(tr(text).upper(), objectName="sectionLabel")


def _hint(text: str, warn: bool = False) -> QLabel:
    lb = QLabel(text, objectName="caption"); lb.setWordWrap(True)
    if warn:
        lb.setProperty("class", "warnText")
    return lb


class Segmented(QWidget):
    """A few exclusive choices side by side (macOS segmented control)."""
    def __init__(self, choices: list[tuple[str, str]], current: str):
        super().__init__()
        h = QHBoxLayout(self); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(0)
        self.group = QButtonGroup(self); self.group.setExclusive(True)
        for i, (val, label) in enumerate(choices):
            b = QToolButton(text=tr(label), checkable=True); b.setProperty("class", "segBtn")
            b.setProperty("value", val); b.setChecked(val == current)
            self.group.addButton(b, i); h.addWidget(b)
        h.addStretch(1)

    def value(self) -> str:
        b = self.group.checkedButton()
        return b.property("value") if b else ""


def _field(label: str, *widgets) -> QWidget:
    w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 2, 0, 2)
    lb = QLabel(tr(label)); lb.setProperty("class", "muted"); h.addWidget(lb, 1)
    for x in widgets:
        h.addWidget(QLabel(x) if isinstance(x, str) else x)
    return w


def _spin(value: float, lo: float, hi: float, dec: int = 1, step: float = 0.5, suffix: str = "") -> QDoubleSpinBox:
    s = QDoubleSpinBox(decimals=dec, minimum=lo, maximum=hi, singleStep=step, suffix=suffix)
    s.setValue(float(value or 0)); s.setFixedWidth(112); s.setAlignment(Qt.AlignRight)
    return s


def _combo(items: list[tuple[str, str]], current) -> QComboBox:
    cb = QComboBox()
    for val, label in items:
        cb.addItem(tr(label), val)
    cb.setCurrentIndex(max(cb.findData(current), 0))
    return cb


def _advanced(*rows: QWidget) -> QWidget:
    """Rarely needed settings, folded in the same column."""
    from .cellpanel import Fold
    body = QWidget(); v = QVBoxLayout(body); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
    for r in rows:
        v.addWidget(r)
    f = Fold(tr("Advanced"), body); f.setObjectName("advancedFold")
    return f


def outline_rgb(rgb: np.ndarray, layers: list[tuple[np.ndarray, str]], width: int = 2) -> np.ndarray:
    """The image with each label image's contours drawn in its colour."""
    from scipy import ndimage as ndi
    out = rgb[..., :3].astype(np.uint8).copy()
    for lab, col in layers:
        edge = (lab > 0) & (ndi.minimum_filter(lab, 3) != ndi.maximum_filter(lab, 3))
        if width > 1:
            edge = ndi.binary_dilation(edge, iterations=width - 1)
        c = QColor(col)
        out[edge] = (c.red(), c.green(), c.blue())
    return out


def _qpix(rgb: np.ndarray) -> QPixmap:
    a = np.ascontiguousarray(rgb[..., :3].astype(np.uint8))
    h, w, _ = a.shape
    return QPixmap.fromImage(QImage(a.data, w, h, 3 * w, QImage.Format_RGB888).copy())


class ImageBox(QLabel):
    """An image that keeps its aspect ratio in whatever room it gets."""
    def __init__(self):
        super().__init__(); self._pm = None
        self.setAlignment(Qt.AlignCenter); self.setMinimumSize(160, 160); self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setObjectName("previewImage")

    def set(self, pm: QPixmap | None, text: str = "") -> None:
        self._pm = pm; self.setText("" if pm else text); self._fit()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e); self._fit()

    def _fit(self) -> None:
        if self._pm is not None:
            self.setPixmap(self._pm.scaled(self.size() - QSize(8, 8), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.setPixmap(QPixmap())


class _HoverBox(ImageBox):
    """The preview: hovering an object says which models found it."""
    def __init__(self):
        super().__init__(); self.setMouseTracking(True)
        self.labels, self.size_img, self.texts = None, None, []

    def mouseMoveEvent(self, e) -> None:
        pm = self.pixmap()
        if self.labels is None or pm is None or pm.isNull():
            return
        h, w = self.size_img
        x0, y0 = (self.width() - pm.width()) / 2, (self.height() - pm.height()) / 2
        x = int((e.position().x() - x0) * w / pm.width()); y = int((e.position().y() - y0) * h / pm.height())
        k = int(self.labels[y, x]) if 0 <= x < w and 0 <= y < h else 0
        self.setToolTip(self.texts[k - 1] if 0 < k <= len(self.texts) else "")


class _LineKey(QWidget):
    """A short solid or dashed line: the legend of a round (shape, not colour, carries it)."""
    def __init__(self, dashed: bool):
        super().__init__(); self.dashed = dashed; self.setFixedSize(26, 14)

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(T()["fg"]), 2.5); pen.setStyle(Qt.DashLine if self.dashed else Qt.SolidLine)
        p.setPen(pen); p.drawLine(2, 7, 24, 7)


class Histogram(QWidget):
    """Bars of one measure over the nuclei; class bounds as lines you drag."""
    moved = Signal()

    def __init__(self, values: list[float], bounds: list[tuple[str, str, QDoubleSpinBox]]):
        super().__init__()
        self.values, self.bounds, self._drag = [v for v in values if v is not None], bounds, None
        self.setMinimumHeight(180); self.setMouseTracking(True)
        self.lo, self.hi = 0.0, max(self.values + [b[2].value() for b in bounds] + [0.05]) * 1.1
        for *_x, sp in bounds:
            sp.valueChanged.connect(self.update)

    def _x(self, v) -> float:
        return 30 + (self.width() - 50) * (v - self.lo) / (self.hi - self.lo)

    def _v(self, x) -> float:
        return self.lo + (x - 30) / (self.width() - 50) * (self.hi - self.lo)

    def paintEvent(self, _):
        t = T(); p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen); p.setBrush(QColor(t["panel_bg"])); p.drawRoundedRect(QRectF(self.rect()), 10, 10)
        base, top, n = self.height() - 24, 22, 30
        counts = np.histogram(self.values, bins=n, range=(self.lo, self.hi))[0] if self.values else np.zeros(n)
        m, bw = max(counts.max(), 1), (self.width() - 50) / n
        c = QColor(t["accent_primary"]); c.setAlphaF(0.7); p.setBrush(c)
        for i, k in enumerate(counts):
            h = (base - top) * k / m
            p.drawRoundedRect(QRectF(30 + i * bw + 1, base - h, bw - 2, h), 2, 2)
        p.setPen(QColor(t["border"])); p.drawLine(30, base, self.width() - 20, base)
        p.setPen(QColor(t["fg_muted"]))
        for v in np.linspace(self.lo, self.hi, 5):
            p.drawText(QRectF(self._x(v) - 30, base + 4, 60, 16), Qt.AlignCenter, f"{v:.2g}")
        for _cls, col, sp in self.bounds:
            x = self._x(sp.value())
            p.setPen(QPen(QColor(col), 2)); p.drawLine(QPointF(x, top), QPointF(x, base))
            p.setPen(Qt.NoPen); p.setBrush(QColor(col)); p.drawEllipse(QPointF(x, top), 6, 6)
        if not self.values:
            p.setPen(QColor(t["fg_muted"])); p.drawText(self.rect(), Qt.AlignCenter, tr("No nuclei on this image"))

    def _hit(self, x) -> int | None:
        d, i = min(((abs(self._x(sp.value()) - x), i) for i, (*_x, sp) in enumerate(self.bounds)), default=(99, None))
        return i if d < 8 else None

    def mousePressEvent(self, e) -> None:
        self._drag = self._hit(e.position().x())

    def mouseMoveEvent(self, e) -> None:
        x = e.position().x()
        if self._drag is not None:
            self.bounds[self._drag][2].setValue(max(self._v(x), 0.0)); self.moved.emit()
        self.setCursor(Qt.SizeHorCursor if self._drag is not None or self._hit(x) is not None else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e) -> None:
        self._drag = None


class Profile(QWidget):
    """Radial OD profile from the centre to the edge, the seam shaded."""
    def __init__(self):
        super().__init__(); self.v, self.seam = None, 0.0; self.setMinimumHeight(110)

    def set(self, v, seam_frac: float) -> None:
        self.v, self.seam = v, seam_frac; self.update()

    def paintEvent(self, _):
        t = T(); p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(12, 10, self.width() - 24, self.height() - 34)
        p.setPen(Qt.NoPen); p.setBrush(QColor(t["panel_bg"])); p.drawRoundedRect(QRectF(self.rect()), 9, 9)
        if self.v is None or len(self.v) < 2:
            p.setPen(QColor(t["fg_muted"])); p.drawText(self.rect(), Qt.AlignCenter, tr("Profile: switch on Knee"))
            return
        if self.seam:
            c = QColor(t["accent_warn"]); c.setAlphaF(0.16); p.setBrush(c)
            p.drawRect(QRectF(r.right() - r.width() * self.seam, r.top(), r.width() * self.seam, r.height()))
        v = list(self.v)[::-1]                       # the profile runs edge → centre; drawn centre → edge
        lo, hi = min(v), max(v)
        hi = hi if hi > lo else lo + 1
        path = QPainterPath()
        for i, y in enumerate(v):
            pt = QPointF(r.left() + r.width() * i / (len(v) - 1), r.bottom() - r.height() * (y - lo) / (hi - lo))
            path.lineTo(pt) if i else path.moveTo(pt)
        p.setPen(QPen(QColor(t["accent_primary"]), 2)); p.setBrush(Qt.NoBrush); p.drawPath(path)
        p.setPen(QColor(t["fg_muted"]))
        p.drawText(QRectF(r.left(), r.bottom() + 4, 80, 16), Qt.AlignLeft, tr("centre"))
        p.drawText(QRectF(r.right() - 80, r.bottom() + 4, 80, 16), Qt.AlignRight, tr("edge"))


ROLE_COLOR_KEYS = ("accent_primary", "accent_positive", "accent_warn", "accent_error",
                   "state_in_progress", "state_finished", "fg_secondary")


def _role_color(role: str, roles: list[str]) -> str:
    """The colour of a meaning, the same under the name part and in the table head; grey for ignored."""
    from ..study import ROLE_IGNORE
    if role == ROLE_IGNORE:
        return T()["border"]
    return T()[ROLE_COLOR_KEYS[roles.index(role) % len(ROLE_COLOR_KEYS)]]


def _split_keep(stem: str, delims: list[str]) -> list[tuple[str, str]]:
    """'a-b_c' → [('a', '-'), ('b', '_'), ('c', '')]: each piece with the separator after it.
    Dates stay one piece, as in study.tokenize; empty pieces (two separators in a row) are dropped."""
    import re
    from ..study import _DATE_IN_NAME
    dates: list[str] = []

    def keep(m):
        dates.append(m.group(0))
        return f"\x00{len(dates) - 1}\x00"
    bits = re.split("(" + "|".join(re.escape(d) for d in delims) + ")", _DATE_IN_NAME.sub(keep, stem))
    out = []
    for i in range(0, len(bits), 2):
        text = re.sub("\x00(\\d+)\x00", lambda m: dates[int(m.group(1))], bits[i])
        if text:
            out.append((text, bits[i + 1] if i + 1 < len(bits) else ""))
    return out



# ── the view ─────────────────────────────────────────────
class StationView(QWidget):
    """One station over the chain. `app` gives the images and the preview data (MainWindow)."""
    closed = Signal()
    saved_study = Signal(object)
    step = Signal(str)

    def __init__(self, parent, study, key: str, app=None):
        super().__init__(parent)
        self.study, self.key, self.app = study, key, app
        self.saved = None
        self.work = copy.deepcopy(study)           # edited in place, written on Save
        self.images = list(getattr(app, "images", None) or [])
        self.n_images = len(self.images)
        self._thread = None
        st = {x["key"]: x for x in stn.stations(study)}[key]
        self.card = QFrame(self, objectName="stationCard")
        lay = QVBoxLayout(self.card); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        # header
        hd = QFrame(objectName="stationHead"); h = QHBoxLayout(hd); h.setContentsMargins(16, 10, 12, 10); h.setSpacing(10)
        from .chain import ICONS
        ic = QLabel(); ic.setPixmap(pixmap(ICONS[key], T()["accent_primary"], 22)); h.addWidget(ic)
        h.addWidget(QLabel(tr(stn.LABELS[key]), objectName="stationTitle"))
        h.addStretch(1)
        self._switchable = bool(st["nodes"]) and key != "images"   # nothing runs without importing
        self.switch = Switch(st["enabled"]); self.switch.setVisible(self._switchable)
        self.switch.setAccessibleName(tr("Switch this station on or off"))
        self.switch.setToolTip(tr("Switch this station on or off"))
        h.addWidget(self.switch)
        x = QToolButton(text="✕"); x.setProperty("class", "closeBtn"); x.setToolTip(tr("Close (Esc)"))
        x.setAccessibleName(tr("Close")); x.clicked.connect(self.cancel); h.addWidget(x)
        lay.addWidget(hd)
        # body: settings | preview
        body = QHBoxLayout(); body.setSpacing(0); body.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea(objectName="stationLeft"); sc.setWidgetResizable(True); sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self._sc = sc
        left = QWidget(objectName="stationLeftBody"); self.left = QVBoxLayout(left)
        self.left.setContentsMargins(18, 6, 18, 14); self.left.setSpacing(4)
        sc.setWidget(left); body.addWidget(sc)
        right = QFrame(objectName="stationRight"); self.right = QVBoxLayout(right)
        self.right.setContentsMargins(18, 14, 18, 14); self.right.setSpacing(10)
        body.addWidget(right, 1)
        lay.addLayout(body, 1)
        # footer
        ft = QFrame(objectName="stationFoot"); f = QHBoxLayout(ft); f.setContentsMargins(16, 10, 16, 10)
        self.warn = _hint("", warn=True); f.addWidget(self.warn, 1)
        cancel = QPushButton(tr("Cancel")); cancel.clicked.connect(self.cancel)
        save = QPushButton(tr("Save")); save.setProperty("class", "primary"); save.clicked.connect(self.save)
        self.save_btn = save
        f.addWidget(cancel); f.addWidget(save)
        lay.addWidget(ft)

        self._apply = []                           # f(study): writes this station's settings into a copy
        self._values = getattr(self, f"_build_{key}")()
        if not getattr(self, "_fill_left", False):
            self.left.addStretch(1)
        self._fit_left()
        self._start = (copy.deepcopy(self._values()), self.switch.isChecked(), self._settings_dict())
        self.switch.toggled.connect(self._update_warn)
        self.setFocusPolicy(Qt.StrongFocus)

    # ── frame ─────────────────────────────────────────────
    def paintEvent(self, _):
        p = QPainter(self); c = QColor("#0a1020"); c.setAlphaF(0.30); p.fillRect(self.rect(), c)

    def resizeEvent(self, e) -> None:
        self.card.setGeometry(self.rect().adjusted(24, 20, -24, -20))

    def mousePressEvent(self, e) -> None:           # clicks stay here: only ✕, Esc or Cancel close
        e.accept()

    def mouseReleaseEvent(self, e) -> None:
        e.accept()

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key_Escape:
            self.cancel()
        else:
            super().keyPressEvent(e)

    def _leave_ok(self) -> bool:
        if not self._changed():
            return True
        r = QMessageBox.question(self, tr(stn.LABELS[self.key]), tr("Discard the changes to this station?"),
                                 QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel)
        return r == QMessageBox.Discard

    def _finish(self) -> None:
        if self._thread is not None:
            self._thread.wait(100)
        self.close(); self.deleteLater()

    def cancel(self) -> None:
        if self._leave_ok():
            self._finish(); self.closed.emit()

    def _go(self, k: str) -> None:
        if self._leave_ok():
            self._finish(); self.step.emit(k)

    # ── preview data ──────────────────────────────────────
    def _picker(self, on_pick) -> QComboBox:
        cb = QComboBox(); cb.setMaximumWidth(260)
        cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon); cb.setMinimumContentsLength(14)
        for info in self.images:
            cb.addItem(info.path.name)
        cb.setCurrentIndex(max(getattr(self.app, "idx", 0), 0) if self.images else -1)
        cb.currentIndexChanged.connect(lambda i: on_pick(self._data(i)))
        return cb

    def _data(self, i: int):
        """(info, img, result, review) of image i: the open one as it is, others loaded."""
        if i < 0 or i >= len(self.images):
            return None
        app = self.app
        if i == getattr(app, "idx", -1) and getattr(app, "result", None) is not None:
            return self.images[i], app.img, app.result, app.review
        from ..analysis import analyze
        from ..segment import cached_cellpose
        from ..state import Review, load_image
        info = self.images[i]
        img = load_image(info.path); rv = Review.load(info.folder, info.path)
        cp = cached_cellpose(info.folder, info.path, self.study.settings.cellpose)
        if cp is None:
            cp = np.zeros(img.shape[:2], np.int32)
        return info, img, analyze(info.folder, info.path, img, self.study.settings, rv, cp), rv

    def _preview_head(self, title: str, *extra) -> QHBoxLayout:
        h = QHBoxLayout(); lb = QLabel(title); lb.setProperty("class", "muted"); h.addWidget(lb)
        for w in extra:
            h.addWidget(w)
        h.addStretch(1)
        self.right.addLayout(h)
        return h

    # ── stations ──────────────────────────────────────────
    def _build_images(self):
        """Import (mockup import-station v4): folder tree left, the example name as the control right."""
        from ..study import ROLE_IGNORE, ROLES, tokenize
        w = self.work
        self._fill_left = True                           # a sidebar, not a settings column
        self.left.setContentsMargins(8, 10, 8, 8)
        self.left.addWidget(QLabel(tr("Folders"), objectName="sideLabel"))
        self.tree = QTreeWidget(objectName="folderTree"); self.tree.setHeaderHidden(True); self.tree.setColumnCount(2)
        self.tree.setIndentation(14); self.tree.setTextElideMode(Qt.ElideMiddle)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._folder_menu)
        self.tree.currentItemChanged.connect(lambda *_: self._parts())
        self.left.addWidget(self.tree, 1)
        foot = QHBoxLayout(); foot.setSpacing(2)
        for text, tip, fn in (("+", tr("Add Folder…"), self._add_folder), ("−", tr("Remove Folder"), self._remove_folder)):
            b = QToolButton(text=text); b.setProperty("class", "sideBtn"); b.setToolTip(tip); b.setAccessibleName(tip)
            b.clicked.connect(lambda _=False, fn=fn: fn()); foot.addWidget(b)
        self.sum_line = QLabel(); self.sum_line.setProperty("class", "muted"); foot.addStretch(1); foot.addWidget(self.sum_line)
        self.left.addLayout(foot)
        for fo in w.folders:
            self._add_folder_item(str(fo))
        # right: how the name is read
        self.right.setContentsMargins(28, 20, 28, 20); self.right.setSpacing(6)
        self.right.addWidget(QLabel(tr("How the file name is read"), objectName="h2"))
        lede = QLabel(tr("The blue boxes are the separators: a click switches whether the name is split there. "
                         "Click a part to choose what it means."))
        lede.setWordWrap(True); lede.setProperty("class", "muted"); self.right.addWidget(lede)
        self.right.addSpacing(12)
        self.name_row = QHBoxLayout(); self.name_row.setSpacing(2); self.right.addLayout(self.name_row)
        self.right.addWidget(_hint(tr("Example: the image chosen in the sidebar. A date such as 2026-11-12 always stays one part.")))
        self.right.addSpacing(14)
        line = QFrame(); line.setFrameShape(QFrame.HLine); line.setProperty("class", "divider"); self.right.addWidget(line)
        head = QHBoxLayout(); head.addWidget(QLabel(tr("All files"), objectName="h3"))
        self.read_line = QLabel(); head.addWidget(self.read_line); head.addStretch(1); self.right.addLayout(head)
        self.names_table = QTableWidget(); self.names_table.verticalHeader().hide(); self.names_table.setShowGrid(False)
        self.names_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.names_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.right.addWidget(self.names_table, 1)
        self._delimiters = list(w.delimiters)
        self._roles = list(w.roles)
        self._tokenize, self._IGNORE, self._ROLES = tokenize, ROLE_IGNORE, ROLES
        self._parts()

        def apply(st):
            st.folders = [self.tree.topLevelItem(i).data(0, Qt.UserRole) for i in range(self.tree.topLevelItemCount())]
            st.delimiters = self._delims()
            st.roles = list(self._roles)
        self._apply.append(apply)
        return lambda: {}

    # folders
    def _add_folder_item(self, path: str) -> None:
        from pathlib import Path
        from ..state import list_images
        try:
            names = [p.name for p in list_images(Path(path))]
        except OSError:
            names = []
        it = QTreeWidgetItem([Path(path).name or path, str(len(names))])
        it.setData(0, Qt.UserRole, path); it.setToolTip(0, path)
        it.setIcon(0, QIcon(pixmap("folder", T()["accent_primary"], 16)))
        it.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter); it.setForeground(1, QColor(T()["fg_muted"]))
        for n in names:
            c = QTreeWidgetItem([n]); c.setData(0, Qt.UserRole + 1, n); c.setToolTip(0, n); it.addChild(c)
        self.tree.addTopLevelItem(it)
        it.setExpanded(self.tree.topLevelItemCount() == 1)
        hd = self.tree.header(); hd.setStretchLastSection(False)
        hd.setSectionResizeMode(0, QHeaderView.Stretch); hd.setSectionResizeMode(1, QHeaderView.ResizeToContents)

    def _folder_menu(self, pos) -> None:
        it = self.tree.itemAt(pos)
        if it is None:
            return
        top = it.parent() or it
        m = QMenu(self)
        m.addAction(tr("Show in Finder"), lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(top.data(0, Qt.UserRole))))
        m.addAction(tr("Remove Folder"), lambda: self._remove_folder(top))
        m.exec(self.tree.viewport().mapToGlobal(pos))

    def _remove_folder(self, item=None) -> None:
        it = item if item is not None else self.tree.currentItem()
        if it is not None:
            it = it.parent() or it
            self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(it))
            self._parts()

    def _add_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, tr("Add Folder…"))
        if d:
            self._add_folder_item(d); self._parts()

    def _delims(self) -> list[str]:
        return list(self._delimiters)

    def _names(self) -> list[str]:
        out = []
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            out += [top.child(j).data(0, Qt.UserRole + 1) for j in range(top.childCount())]
        return out

    # the example name
    def _sample(self, names: list[str]) -> str:
        from collections import Counter
        cur = self.tree.currentItem()
        if cur is not None and cur.data(0, Qt.UserRole + 1):
            return cur.data(0, Qt.UserRole + 1)
        d = self._delims()
        widths = Counter(len(self._tokenize(n, d)) for n in names[:500])
        common = widths.most_common(1)[0][0] if widths else 0
        return next((n for n in names if len(self._tokenize(n, d)) == common), "")

    def _parts(self) -> None:
        """The example name as pieces and separator boxes; pieces of one part share its role."""
        from ..study import CANDIDATE_DELIMS, strip_ext
        while self.name_row.count():
            x = self.name_row.takeAt(0).widget()
            x and x.deleteLater()
        names = self._names()
        k = self.tree.topLevelItemCount()
        self.sum_line.setText(tr("{n} images in 1 folder", n=len(names)) if k == 1
                              else tr("{n} images in {k} folders", n=len(names), k=k))
        sample = self._sample(names)
        pieces = _split_keep(strip_ext(sample), CANDIDATE_DELIMS) if sample else []
        n_parts = 1 + sum(1 for _t, sep in pieces[:-1] if sep in self._delimiters) if pieces else 0
        self._roles = (list(self._roles) + [self._IGNORE] * n_parts)[:n_parts]
        part = 0
        for text, sep in pieces:
            self.name_row.addWidget(self._piece(text, self._roles[part], part), 0, Qt.AlignTop)
            if sep:
                on = sep in self._delimiters
                self.name_row.addWidget(self._sep_box(sep, on), 0, Qt.AlignTop)
                part += on
        if sample:
            self.name_row.addWidget(QLabel(sample[len(strip_ext(sample)):], objectName="nameExt"), 0, Qt.AlignTop)
        self.name_row.addStretch(1)
        self._read_names(names)
        self._update_warn()

    def _piece(self, text: str, role: str, part: int) -> QWidget:
        from ..study import ROLE_LABELS
        b = QPushButton(objectName="namePart"); b.setCursor(Qt.PointingHandCursor)
        col = _role_color(role, self._ROLES)
        v = QVBoxLayout(b); v.setContentsMargins(8, 6, 8, 5); v.setSpacing(4)
        t = QLabel(text, objectName="namePartText"); t.setAlignment(Qt.AlignCenter)
        r = QLabel(tr("ignored") if role == self._IGNORE else tr(ROLE_LABELS[role]), objectName="namePartRole")
        r.setAlignment(Qt.AlignCenter)
        for x in (t, r):
            x.setAttribute(Qt.WA_TransparentForMouseEvents); v.addWidget(x)
        mono = QFont("Menlo"); mono.setPixelSize(18); small = QFont(r.font()); small.setPixelSize(11)
        wd = max(QFontMetrics(mono).horizontalAdvance(text), QFontMetrics(small).horizontalAdvance(r.text())) + 18
        ht = QFontMetrics(mono).height() + QFontMetrics(small).height() + 6 + 5 + 4 + 3
        b.setStyleSheet(f"QPushButton#namePart {{ border-bottom: 3px solid {col}; min-height: {ht}px; max-height: {ht}px;"
                        f" min-width: {wd}px; max-width: {wd}px; padding: 0; }}"
                        f" QLabel#namePartRole {{ color: {T()['fg_muted'] if role == self._IGNORE else col}; }}"
                        + (f" QLabel#namePartText {{ color: {T()['fg_muted']}; }}" if role == self._IGNORE else ""))
        b.setAccessibleName(f"{text}: {r.text()}")
        b.setToolTip(tr("Click to choose what this part means"))
        b.clicked.connect(lambda _=False, i=part, b=b: self._role_menu(i, b))
        return b

    def _sep_box(self, sep: str, on: bool) -> QWidget:
        box = QWidget(); v = QVBoxLayout(box); v.setContentsMargins(2, 0, 2, 0); v.setSpacing(4)
        b = QPushButton("␣" if sep == " " else sep, objectName="sepBox", checkable=True); b.setChecked(on)
        b.setCursor(Qt.PointingHandCursor)
        b.setToolTip(tr("The name is split here. Click: do not split") if on else tr("Not split here. Click: split"))
        b.setAccessibleName(tr("Separator {s}", s=sep))
        b.toggled.connect(lambda c, s=sep: self._toggle_delim(s, c))
        lab = QLabel(tr("splits") if on else tr("joins"), objectName="sepLabel"); lab.setAlignment(Qt.AlignCenter)
        lab.setProperty("on", on)
        v.addWidget(b, 0, Qt.AlignHCenter); v.addWidget(lab)
        return box

    def _toggle_delim(self, sep: str, on: bool) -> None:
        from ..study import CANDIDATE_DELIMS
        ds = (set(self._delimiters) | {sep}) if on else (set(self._delimiters) - {sep})
        self._delimiters = [d for d in CANDIDATE_DELIMS if d in ds]
        self._roles = []                                  # the parts changed: meanings start over
        QTimer.singleShot(0, self._parts)                 # not while the clicked box is being deleted

    def _role_menu(self, i: int, anchor: QWidget) -> None:
        from ..study import ROLE_LABELS
        m = QMenu(self)
        toks = self._tokenize(self._sample(self._names()), self._delims())
        for role in self._ROLES:
            if role == self._IGNORE:
                m.addSeparator()
            label = tr("ignore") if role == self._IGNORE else tr(ROLE_LABELS[role])
            other = next((j for j, r in enumerate(self._roles) if r == role and j != i), None)
            if other is not None and role != self._IGNORE and other < len(toks):
                label += "\t" + tr("at {part}", part=toks[other])
            a = m.addAction(label); a.setCheckable(True); a.setChecked(self._roles[i] == role)
            a.triggered.connect(lambda _=False, r=role: self._set_role(i, r))
        m.exec(anchor.mapToGlobal(anchor.rect().bottomLeft()))

    def _set_role(self, i: int, role: str) -> None:
        self._roles = [self._IGNORE if (r == role and role != self._IGNORE) else r for r in self._roles]   # one part per role
        self._roles[i] = role
        QTimer.singleShot(0, self._parts)

    def _read_names(self, names: list[str]) -> None:
        """All files: those that do not fit first, with the reason; then how each is read."""
        from ..study import ROLE_LABELS, align_roles, parse_name, slot_values
        d, roles = self._delims(), self._roles
        used = [r for r in roles if r != self._IGNORE]
        known = slot_values(names, d, roles)
        rows = []
        for n in names:
            toks = self._tokenize(n, d)
            fit = align_roles(toks, roles, known)
            if fit == "ambiguous":
                rows.append((0, n, tr("not unique, more than one part could be missing. Skipped on import.")))
            elif isinstance(fit, str):
                rows.append((0, n, tr("does not fit, {k} instead of {n} parts. Skipped on import.", k=len(toks), n=len(roles))))
            else:
                rows.append((1, n, parse_name(n, d, roles, known)))
        rows.sort(key=lambda x: x[0])
        t = self.names_table
        t.clear(); t.clearSpans(); t.setColumnCount(len(used) + 1); t.setRowCount(len(rows))
        for c, role in enumerate(used):
            h = QTableWidgetItem(tr(ROLE_LABELS[role])); h.setForeground(QColor(_role_color(role, self._ROLES)))
            t.setHorizontalHeaderItem(c, h)
        t.setHorizontalHeaderItem(len(used), QTableWidgetItem(tr("File")))
        warn = QColor(T()["accent_warn"])
        for r, (good, n, got) in enumerate(rows):
            f = QTableWidgetItem(n); f.setForeground(QColor(T()["fg_secondary"])); t.setItem(r, len(used), f)
            if good:
                for c, role in enumerate(used):
                    t.setItem(r, c, QTableWidgetItem(got.get(role) or "–"))
            else:                                        # the whole row: the file and why it is skipped
                t.takeItem(r, len(used))
                it = QTableWidgetItem(f"{n}: {got}"); it.setForeground(warn); t.setItem(r, 0, it)
                if len(used):
                    t.setSpan(r, 0, 1, len(used) + 1)
        t.setWordWrap(False)
        for c in range(len(used) + 1):                   # widths from the readable rows, not the long reasons
            t.setColumnWidth(c, max([t.horizontalHeader().sectionSizeHint(c)] +
                                    [t.fontMetrics().horizontalAdvance(t.item(r, c).text()) + 24
                                     for r in range(len(rows)) if rows[r][0] and t.item(r, c)]))
        t.horizontalHeader().setStretchLastSection(True)
        ok = sum(g for g, *_ in rows)
        self.read_line.setText(tr("{ok} of {n} read", ok=ok, n=len(rows)))
        self.read_line.setStyleSheet(f"color: {T()['accent_positive'] if ok == len(rows) else T()['accent_warn']};")

    def _build_detect(self):
        """Segmentation (mockup erkennung-station v2): the study's models in rank order, each with its
        own settings; settings for all models; the merged preview with the two round limits."""
        from ..detection import models as reg
        from .segmentation_station import RankList
        w, s = self.work, self.work.settings
        base = {"input": s.cellpose.input, "diameter": s.cellpose.diameter, "flow": s.cellpose.flow_threshold,
                "cellprob": s.cellpose.cellprob_threshold}
        self.left.addWidget(_section("Models, in rank order"))
        self.ranks = RankList([dict(m) for m in w.models], base)
        self.ranks.changed.connect(self._ranks_changed)
        self.left.addWidget(self.ranks)
        add = QPushButton(tr("+ Add model")); add.setProperty("class", "addModel")
        add.clicked.connect(lambda: self.catalogue_menu().exec(add.mapToGlobal(add.rect().bottomLeft())))
        self.left.addWidget(add)
        self.left.addWidget(_hint(tr("Drag changes the rank; the tick switches a model off without removing it. "
                                     "Where two find the same object, the higher rank's contour counts.")))
        self.left.addWidget(_section("For all models"))
        self.sizes = {}
        for o in sorted({i.objective for i in self.images if i.objective}):
            rule = w.settings.objectives.get(o, {})
            lo, hi = _spin(rule.get("min_d", 0), 0, 200), _spin(rule.get("max_d", 0), 0, 200)
            for sp in (lo, hi):
                sp.setSpecialValueText(tr("off")); sp.valueChanged.connect(self._update_warn)
            self.sizes[o] = (lo, hi)
            self.left.addWidget(_field(tr("Nucleus size {o}", o=o), "Ø", lo, "–", hi, "µm"))
        if self.sizes:
            self.left.addWidget(_hint(tr("“off” means no limit.")))
        from ..segment import METHOD_CELLPOSE, METHOD_HYBRID, METHOD_THRESHOLD
        self.method = Segmented([(METHOD_CELLPOSE, "Model"), (METHOD_HYBRID, "Model + OD edge"),
                                 (METHOD_THRESHOLD, "OD threshold")], s.method)
        self.method.group.buttonToggled.connect(lambda *_: self._update_warn())
        self.left.addWidget(_field("Contour")); self.left.addWidget(self.method)
        self.od_thr = _spin(s.threshold, 0.005, 1, dec=3, step=0.005)
        self.debris = _spin(s.debris_h, 0, 1, dec=3, step=0.005); self.debris.setSpecialValueText(tr("off"))
        self.px = _spin(s.cellpose.pixel_size, 0, 2, dec=3, step=0.01, suffix=" µm/px"); self.px.setSpecialValueText(tr("from file"))
        self.amin = QSpinBox(maximum=100000, value=s.min_cell_area, suffix=" px"); self.amin.setSpecialValueText(tr("off"))
        self.amax = QSpinBox(maximum=1000000, value=s.max_cell_area, suffix=" px"); self.amax.setSpecialValueText(tr("off"))
        for x in (self.amin, self.amax):
            x.setFixedWidth(112); x.setAlignment(Qt.AlignRight)
        self.left.addWidget(_advanced(
            _field("OD threshold", self.od_thr), _field("Debris flag", self.debris), _field("Pixel size", self.px),
            _field("Area without objective", self.amin), _field("… up to", self.amax)))
        for x in (self.od_thr, self.debris, self.px, self.amin, self.amax):
            x.valueChanged.connect(self._update_warn)

        def apply(st):
            t = st.settings
            for o, (lo, hi) in self.sizes.items():
                rule = {k: v for k, v in t.objectives.get(o, {}).items() if k not in ("min_d", "max_d")}
                for k, sp in (("min_d", lo), ("max_d", hi)):
                    if sp.value():
                        rule[k] = round(sp.value(), 1)
                t.objectives[o] = rule
            t.method, t.threshold = self.method.value(), round(self.od_thr.value(), 4)
            t.debris_h, t.cellpose.pixel_size = round(self.debris.value(), 4), round(self.px.value(), 3)
            t.min_cell_area, t.max_cell_area = self.amin.value(), self.amax.value()
        self._apply.append(apply)
        # preview
        self.run_btn = QPushButton(tr("▶ Run")); self.run_btn.setToolTip(tr("Run the ticked models on this image (nothing is saved)"))
        self.run_btn.clicked.connect(self._run_models)
        self._pick = self._picker(self._show_detect)
        self.view_switch = Segmented([("merged", "Merged")], "merged")
        self.view_switch.group.buttonToggled.connect(lambda *_: self._draw_ranked())
        h = self._preview_head(tr("Preview"), self._pick, self.view_switch)
        h.addWidget(self.run_btn)
        self.det_img = _HoverBox(); self.right.addWidget(self.det_img, 1)
        self.det_legend = QLabel(); self.det_legend.setProperty("class", "muted"); self.right.addWidget(self.det_legend)
        box = QFrame(objectName="roundsBox"); g = QGridLayout(box); g.setContentsMargins(14, 8, 14, 8)
        g.setHorizontalSpacing(12); g.setVerticalSpacing(6)
        r = w.rounds
        self.agree_spin = QSpinBox(minimum=1, maximum=9, value=int(r.get("agree_min", 2)))
        self.pale_spin = QSpinBox(minimum=0, maximum=100, value=int(round(float(r.get("pale_grey", 15.0)))))
        for sp in (self.agree_spin, self.pale_spin):
            sp.setFixedWidth(76); sp.setAlignment(Qt.AlignCenter)
            sp.valueChanged.connect(lambda *_: (self._resplit(), self._update_warn()))
        self.r1_line, self.r2_line = _LineKey(False), _LineKey(True)
        self.r1_n, self.r2_n = QLabel("", objectName="roundCount"), QLabel("", objectName="roundCount")
        self.r1_text, self.r2_text = QWidget(), QWidget()
        for wd, parts in ((self.r1_text, (tr("Round 1"), "agree")), (self.r2_text, (tr("Round 2"), "pale"))):
            hl = QHBoxLayout(wd); hl.setContentsMargins(0, 0, 0, 0); hl.setSpacing(6)
            hl.addWidget(QLabel(f"<b>{parts[0]}</b>"))
        self.r1_desc, self.r2_desc = QLabel(), QLabel()
        self.r1_text.layout().addWidget(self.r1_desc)
        self.r1_text.layout().addWidget(self.agree_spin)
        self.r1_desc2 = QLabel(); self.r1_text.layout().addWidget(self.r1_desc2); self.r1_text.layout().addStretch(1)
        self.r2_text.layout().addWidget(self.r2_desc)
        self.r2_text.layout().addWidget(self.pale_spin)
        self.r2_desc2 = QLabel(); self.r2_text.layout().addWidget(self.r2_desc2)
        self.r2_sub = QLabel(); self.r2_sub.setProperty("class", "muted"); self.r2_text.layout().addWidget(self.r2_sub)
        self.r2_text.layout().addStretch(1)
        for row, (ln, tx, n) in enumerate(((self.r1_line, self.r1_text, self.r1_n), (self.r2_line, self.r2_text, self.r2_n))):
            g.addWidget(ln, row, 0); g.addWidget(tx, row, 1); g.addWidget(n, row, 2, Qt.AlignRight)
        g.setColumnStretch(1, 1)
        self.right.addWidget(box)
        link = QLabel(tr("How many rounds there are and blind labelling: {link}",
                         link=f'<a href="review">{tr("Review ›")}</a>'))
        link.setProperty("class", "muted"); link.linkActivated.connect(lambda _: self._go("review"))
        self.right.addWidget(link)
        self._ranked = None                      # (proposals {name: labels}, image) of the last run
        self._ranks_changed()
        self._show_detect(self._data(self._pick.currentIndex()))
        return lambda: {"models": self.ranks.values(),
                        "rounds": {**w.rounds, "agree_min": self.agree_spin.value(),
                                   "pale_grey": float(self.pale_spin.value())}}

    def catalogue_menu(self) -> QMenu:
        """+ Add model: what this installation can run, and a file of one's own."""
        from ..detection import models as reg
        m = QMenu(self); have = {r.entry["name"] for r in self.ranks.rows}
        m.addSection(tr("In this installation"))
        for name, sp in reg.CATALOGUE.items():
            why = tr("already in the list") if name in have else tr(reg.available(name)) if reg.available(name) else ""
            a = m.addAction(f"{sp.label}  ({why})" if why else sp.label); a.setData(name)
            a.setToolTip(tr(sp.hint)); a.setEnabled(not why)
            a.triggered.connect(lambda _=False, n=name: self.ranks.add({"name": n, "enabled": True}))
        m.addSection(tr("Load"))
        a = m.addAction(tr("Own model …")); a.setData("file")
        a.triggered.connect(self._add_own_model)
        m.setToolTipsVisible(True)
        return m

    def _add_own_model(self) -> None:
        from ..detection import models as reg
        f, _ = QFileDialog.getOpenFileName(self, tr("Own model"), "", tr("Model files (*)"))
        if f:
            self.ranks.add(reg.own_model(f))

    def _ranks_changed(self) -> None:
        """Round box and view switch follow how many models are ticked."""
        on = self.ranks.enabled()
        multi = len(on) >= 2
        self.agree_spin.setVisible(multi); self.r1_desc2.setVisible(multi)
        self.pale_spin.setVisible(not multi); self.r2_desc2.setVisible(not multi)
        self.r1_desc.setText(tr("found by at least") if multi else tr("clearly stained"))
        self.r1_desc2.setText(tr("models"))
        self.r2_desc.setText(tr("found by one model only") if multi else tr("pale, less than"))
        self.r2_desc2.setText(tr("grey values darker than the background"))
        self.r2_sub.setVisible(multi)
        from ..detection import models as reg
        names = [("merged", "Merged")] + [(e["name"], reg.label(e)) for e in on]
        cur = self.view_switch.value()
        lay = self.view_switch.layout()
        for b in self.view_switch.group.buttons():
            self.view_switch.group.removeButton(b); b.setParent(None)
        while lay.count():
            lay.takeAt(0)
        for i, (val, label) in enumerate(names):
            b = QToolButton(text=tr(label), checkable=True); b.setProperty("class", "segBtn")
            b.setProperty("value", val); b.setChecked(val == cur or (i == 0 and cur not in dict(names)))
            self.view_switch.group.addButton(b, i); lay.addWidget(b)
        lay.addStretch(1)
        self.view_switch.setVisible(multi)
        self.save_btn.setEnabled(bool(on))
        self._update_warn()
        self._resplit()

    def _show_detect(self, data) -> None:
        self._det = data; self._ranked = None
        for r in self.ranks.rows:
            r.found.setText("")
        if data is None:
            self.det_img.set(None, tr("No image")); self.det_legend.setText(""); return
        _info, img, res, _rv = data
        self.det_img.labels = None
        if not res.labels.any():
            self.det_img.set(_qpix(img))
            self.det_legend.setText(tr("Not segmented yet: ▶ Run shows what the models find."))
        else:
            self.det_img.set(_qpix(outline_rgb(img, [(res.labels, T()["accent_primary"])], self._lw(img))))
            self.det_legend.setText(tr("{n} objects as saved, ▶ Run shows the models above",
                                       n=len(np.unique(res.labels[res.labels > 0]))))
        self.r1_n.setText(""); self.r2_n.setText(""); self.r2_sub.setText("")

    @staticmethod
    def _lw(img) -> int:
        return max(2, int(img.shape[1] / 700) + 1)

    def _run_models(self) -> None:
        if self._det is None or self._thread is not None or not self.ranks.enabled():
            return
        from ..segment import image_pixel_size
        from .segmentation_station import RankRun
        info, img, _res, _rv = self._det
        self.run_btn.setEnabled(False); self.run_btn.setText(tr("Running…"))
        self._thread = RankRun(img, image_pixel_size(info.path), self.ranks.enabled(), self.study.settings.stain_vectors)
        self._thread.done.connect(self._ranked_done); self._thread.start()

    def _ranked_done(self, out: dict, img) -> None:
        self._thread = None
        self.run_btn.setEnabled(True); self.run_btn.setText(tr("▶ Run"))
        failed = {k: v for k, v in out.items() if isinstance(v, str)}
        props = {k: v for k, v in out.items() if not isinstance(v, str)}
        for r in self.ranks.rows:
            lab = props.get(r.entry["name"])
            r.found.setText(str(len(np.unique(lab[lab > 0]))) if lab is not None else
                            tr("failed") if r.entry["name"] in failed else "")
            r.found.setToolTip(failed.get(r.entry["name"], tr("Found on the preview image")))
        self._ranked = (props, img)
        self._resplit()

    def _resplit(self) -> None:
        """Merge and split the last run with the limits as they are now."""
        if getattr(self, "_ranked", None) is None:
            return
        from ..detection.rank import rank
        props, img = self._ranked
        on = [e["name"] for e in self.ranks.enabled() if e["name"] in props]
        r = rank({k: props[k] for k in on}, img,
                 {"agree_min": self.agree_spin.value(), "pale_grey": float(self.pale_spin.value())})
        self._rank_result = r
        one = sum(1 for x in r.round_of if x == 1)
        self.r1_n.setText(str(one)); self.r2_n.setText(str(len(r.round_of) - one))
        from ..detection import models as reg
        only = [tr("{m} only {n}", m=reg.label(n), n=sum(1 for f in r.found_by if f == [n])) for n in on]
        self.r2_sub.setText(", ".join(only) if len(on) >= 2 else "")
        self._draw_ranked()

    def _draw_ranked(self) -> None:
        r = getattr(self, "_rank_result", None)
        if r is None or getattr(self, "_ranked", None) is None:
            return
        from ..detection import models as reg
        from .segmentation_station import ranked_rgb
        props, img = self._ranked
        view = self.view_switch.value() if self.view_switch.isVisible() else "merged"
        order = [e["name"] for e in self.ranks.enabled() if e["name"] in props]
        if view != "merged" and view in props:
            self.det_img.set(_qpix(outline_rgb(img, [(props[view], self.ranks.color_of(view))], self._lw(img))))
            self.det_img.labels = None
            return
        cols = [self.ranks.color_of(next(n for n in order if n in f)) for f in r.found_by]
        self.det_img.set(_qpix(ranked_rgb(img, r.labels, cols, [x == 2 for x in r.round_of], self._lw(img))))
        self.det_img.labels, self.det_img.size_img = r.labels, img.shape[:2]
        self.det_img.texts = [tr("found by {m}", m=", ".join(reg.label(n) for n in f)) for f in r.found_by]
        self.det_legend.setText(tr("Solid: round 1, dashed: round 2. Hover a nucleus to see who found it."))

    def _build_probability(self):
        p = self.work.probability
        self.hide_below = _spin(p.get("hide_below", 0), 0, 1, dec=2, step=0.05)
        self.learn_after = QSpinBox(minimum=1, maximum=10000, value=int(p.get("learn_after", 40)))
        self.left.addWidget(_section("Checker"))
        self.left.addWidget(_field("Hide below", self.hide_below))
        self.left.addWidget(_field("Learns after", self.learn_after, tr("judged")))
        for s in (self.hide_below, self.learn_after):
            s.valueChanged.connect(self._update_warn)
        self._preview_head(tr("Probability of the objects"))
        txt = (tr("A checker gives every object a probability of being a real nucleus. It learns from your "
                  "judgements once there are {n}.", n=self.learn_after.value()) if not p.get("detector")
               else tr("Objects below the threshold are hidden in the review."))
        box = QLabel(txt, objectName="emptyState"); box.setWordWrap(True); box.setAlignment(Qt.AlignCenter)
        self.right.addWidget(box, 1)
        return lambda: {"probability": {**p, "hide_below": round(self.hide_below.value(), 2),
                                        "learn_after": self.learn_after.value()}}

    def _build_review(self):
        w = self.work
        self.left.addWidget(_section("Order"))
        self.pale_last = Switch(int(w.rounds.get("n", 3)) >= 3, small=True)
        self.pale_last.toggled.connect(lambda *_: (self._update_warn(), self._round_text()))
        self.left.addWidget(_field("Pale nuclei last", self.pale_last))
        self.left.addWidget(_hint(tr("Off: pale nuclei come with the stained ones.")))
        self.left.addWidget(_section("Display"))
        self.blind = Switch(w.blind, small=True); self.blind.toggled.connect(self._update_warn)
        self.left.addWidget(_field("Blind", self.blind))
        self.left.addWidget(_hint(tr("Blind hides the measures and the rule's class until you have judged the image.")))
        self._preview_head(tr("How an image is reviewed"))
        self.round_txt = QLabel(objectName="emptyState"); self.round_txt.setWordWrap(True)
        self.round_txt.setAlignment(Qt.AlignLeft | Qt.AlignTop); self.right.addWidget(self.round_txt, 1)
        self._round_text()
        return lambda: {"rounds": {**w.rounds, "n": 3 if self.pale_last.isChecked() else 2},
                        "blind": self.blind.isChecked()}

    def _round_text(self) -> None:
        from .. import sidebar_model as sb
        steps = [tr("Stained nuclei: keep or discard each one."),
                 tr("Pale nuclei, dashed: keep or discard each one."),
                 tr("Enter: the whole image, draw what the models missed. Enter again finishes.")]
        if not self.pale_last.isChecked():
            steps = [tr("Every nucleus: keep or discard each one."), steps[2]]
        done = sum(1 for v in (getattr(self.app, "_side", None) or {}).values() if v == sb.FINISHED)
        self.round_txt.setText("<br><br>".join(steps) + "<br><br>"
                               + tr("{d} of {n} images done.", d=done, n=self.n_images))

    def _build_labels(self):
        from ..labels import groups
        w = self.work
        self._bounds = []
        cols = [T()["fg_muted"], "#E0B04A", "#D9822B", "#B5452A", "#8E2C1E"]   # class scale, same in light and dark
        rule_group = None
        for g in groups(w):
            if g["key"] == "quality":
                continue
            self.left.addWidget(_section(g["label"]))
            rule = g.get("rule") or {}
            if rule:
                rule_group = rule_group or g
                self.left.addWidget(_field("Rule on", tr(SHORT.get(rule["measure"], rule["measure"]))))
            bounds = {b["class"]: b.get("min") for b in rule.get("bounds", [])}
            for i, c in enumerate(g["classes"]):
                col = c.get("color") or cols[min(i, len(cols) - 1)]
                dot = QLabel(); dot.setFixedSize(10, 10); dot.setStyleSheet(f"background:{col};border-radius:5px")
                if i and bounds.get(c["key"]) is not None:
                    sp = _spin(bounds[c["key"]], 0, 10, dec=3, step=0.01); sp.valueChanged.connect(self._update_warn)
                    self._bounds.append((g, c["key"], sp, col))
                    self.left.addWidget(_field("", dot, c["label"], "≥", sp))
                else:
                    self.left.addWidget(_field("", dot, c["label"], _hint(tr("from 0") if c["key"] in bounds else "")))
        if rule_group is None:
            self.left.addWidget(_section("Positive or negative"))
            self.pos = _spin(w.settings.pos_threshold, 0, 2, dec=3, step=0.005); self.pos.setSpecialValueText(tr("off"))
            self.pos.valueChanged.connect(self._update_warn)
            self.left.addWidget(_field("Positive above OD", self.pos))
            self.left.addWidget(_hint(tr("Without a class rule; you can still set every class by hand.")))
            self._apply.append(lambda st: setattr(st.settings, "pos_threshold", round(self.pos.value(), 4)))
        self.left.addWidget(_section("Image"))
        self.quality = Switch(w.image_quality, small=True); self.lblind = Switch(w.blind, small=True)
        for s in (self.quality, self.lblind):
            s.toggled.connect(self._update_warn)
        self.left.addWidget(_field("Image quality", self.quality))
        self.left.addWidget(_field("Blind", self.lblind))
        if rule_group is not None:
            meas = rule_group["rule"]["measure"]
            self._lab_pick = self._picker(lambda d: self._show_labels(d, meas))
            self._preview_head(tr("Nuclei of"), self._lab_pick, QLabel(tr(SHORT.get(meas, meas))))
            self.hist_box = QVBoxLayout(); self.right.addLayout(self.hist_box, 1)
            self.counts = QHBoxLayout(); self.right.addLayout(self.counts)
            for *_x, sp, _c in self._bounds:
                sp.valueChanged.connect(self._count_classes)
            self._show_labels(self._data(self._lab_pick.currentIndex()), meas)
        else:
            self._preview_head(tr("Labels"))
            box = QLabel(tr("Without a rule there is nothing to preview."), objectName="emptyState")
            box.setAlignment(Qt.AlignCenter); self.right.addWidget(box, 1)

        def values():
            v = {"image_quality": self.quality.isChecked(), "blind": self.lblind.isChecked()}
            if w.label_groups:
                gs = copy.deepcopy(w.label_groups)
                for g, cls, sp, _c in self._bounds:
                    for b in next(x for x in gs if x["key"] == g["key"]).get("rule", {}).get("bounds", []):
                        if b["class"] == cls:
                            b["min"] = round(sp.value(), 4)
                v["label_groups"] = gs
            elif self._bounds:
                v["bounds"] = {cls: round(sp.value(), 4) for _g, cls, sp, _c in self._bounds}
            return v
        return values

    def _show_labels(self, data, meas: str) -> None:
        while self.hist_box.count():
            x = self.hist_box.takeAt(0).widget()
            x and x.deleteLater()
        key = {"od_mean": "od"}.get(meas, meas)
        vals = [r.get(key) for r in (data[2].rows if data else []) if r.get("counted", True)]
        self._vals = [v for v in vals if v is not None]
        self.hist = Histogram(self._vals, [(c, col, sp) for _g, c, sp, col in self._bounds])
        self.hist_box.addWidget(self.hist)
        self._count_classes()

    def _count_classes(self) -> None:
        while self.counts.count():
            x = self.counts.takeAt(0).widget()
            x and x.deleteLater()
        if not self._bounds:
            return
        cuts = [(c, sp.value()) for _g, c, sp, _col in self._bounds]
        edges = [-np.inf] + [v for _c, v in cuts] + [np.inf]
        names = [self._bounds[0][0]["classes"][0]["label"]] + [c for c, _v in cuts]
        for i, name in enumerate(names):
            n = sum(1 for v in self._vals if edges[i] <= v < edges[i + 1])
            self.counts.addWidget(QLabel(f"<b style='font-size:17px'>{n}</b><br>{name}", objectName="statTile"))

    def _build_measure(self):
        from ..measures import REGISTRY
        w = self.work
        need = stn.needs(w)
        self._chips = {}
        for title, keys in MEASURE_GROUPS:
            self.left.addWidget(_section(title))
            box = QWidget(); flow = QVBoxLayout(box); flow.setContentsMargins(0, 0, 0, 0); flow.setSpacing(6)
            line, used = None, 999
            for k in (k for k in keys if k in REGISTRY):
                b = QPushButton(tr(SHORT[k]), checkable=True); b.setProperty("class", "chip")
                b.setChecked(k in w.measures); b.setToolTip(tr(REGISTRY[k].label)); b.setCursor(Qt.PointingHandCursor)
                if need.get(k):                       # a rule uses it: change the rule first
                    b.setProperty("class", "chip needChip"); b.setEnabled(False)
                    b.setToolTip(tr("Needed by {who}", who=", ".join(need[k])))
                b.toggled.connect(self._measure_changed)
                self._chips[k] = b
                b.ensurePolished(); wb = b.sizeHint().width()
                if used + wb > 318:                 # wrap like text: a new row of chips
                    line = QHBoxLayout(); line.setSpacing(6); line.addStretch(1); flow.addLayout(line); used = 0
                line.insertWidget(line.count() - 1, b); used += wb + 6
            self.left.addWidget(box)
        rim = w.rim
        self.thr = _spin(rim["threshold_pct_per_um"], 0, 500, dec=0, step=5, suffix=" %/µm")
        self.min_um = _spin(rim["min_um"], 0, 10, suffix=" µm")
        self.max_frac = QSpinBox(maximum=90, suffix=" %", value=int(round(rim["max_frac"] * 100)))
        self.max_frac.setFixedWidth(112); self.max_frac.setAlignment(Qt.AlignRight)
        self.action = Segmented([("mark", "Mark"), ("trim", "Trim"), ("review", "Ask")], rim.get("action", "mark"))
        self.knee_box = QWidget(); kb = QVBoxLayout(self.knee_box); kb.setContentsMargins(0, 4, 0, 0); kb.setSpacing(0)
        for label, wdg in (("Threshold", self.thr), ("Seam at least", self.min_um), ("Seam at most", self.max_frac)):
            kb.addWidget(_field(label, wdg))
        kb.addWidget(_field("At a knee")); kb.addWidget(self.action)
        self.left.addWidget(self.knee_box)
        for s in (self.thr, self.min_um, self.max_frac):
            s.valueChanged.connect(self._measure_changed)
        self.action.group.buttonToggled.connect(lambda *_: self._update_warn())
        from ..od import STAIN_PRESETS
        from ..state import (GRAY_GREEN, GRAY_MEAN, GRAY_WEIGHTED, I0_ABSOLUTE, I0_LOCAL, I0_PER_CELL, I0_PER_IMAGE,
                             I0_RELATIVE, OD_DAB, OD_GREY)
        s = w.settings
        self.left.addWidget(_section("Optical density"))
        self.stain = _combo([(k, k) for k in STAIN_PRESETS], s.stain_preset)
        self.main_od = Segmented([(OD_GREY, "Grey value"), (OD_DAB, "DAB only")], s.main_od)
        self.left.addWidget(_field("Stain profile", self.stain))
        self.left.addWidget(_field("OD from")); self.left.addWidget(self.main_od)
        self.left.addWidget(_section("Background I₀"))
        self.i0 = Switch(True, small=True); self.i0.setEnabled(False)
        self.i0_hint = _hint("")
        self.left.addWidget(_field("Needed", self.i0)); self.left.addWidget(self.i0_hint)
        self.i0_scope = Segmented([(I0_PER_CELL, "Per nucleus"), (I0_PER_IMAGE, "Per image")], s.i0_scope)
        self.left.addWidget(self.i0_scope)
        self.i0_fields = QSpinBox(minimum=1, maximum=10, value=s.i0_fields); self.i0_fields.setFixedWidth(112)
        self.i0_check = _combo([(I0_LOCAL, "Fields agree"), (I0_RELATIVE, "Free background"),
                                (I0_ABSOLUTE, "Fixed range")], s.i0_check)
        self.i0_rel = _spin(s.i0_rel_pct, 0.1, 50, suffix=" %")
        self.left.addWidget(_field("Fields", self.i0_fields))
        self.left.addWidget(_field("Check", self.i0_check))
        self.left.addWidget(_field("Allowed deviation", self.i0_rel))
        self.gray = _combo([(GRAY_MEAN, "(R+G+B)/3"), (GRAY_WEIGHTED, "Weighted RGB"), (GRAY_GREEN, "Green channel")], s.gray_mode)
        self.fsize = QSpinBox(minimum=3, maximum=31, singleStep=2, value=s.i0_field_size, suffix=" px")
        self.rin = QSpinBox(minimum=1, maximum=200, value=s.i0_ring_inner, suffix=" px")
        self.rout = QSpinBox(minimum=2, maximum=400, value=s.i0_ring_outer, suffix=" px")
        self.imin = _spin(s.i0_min, 0, 255); self.imax = _spin(s.i0_max, 0, 255)
        self.od_high = _spin(s.od_high, 0.01, 3, dec=2, step=0.05)
        for x in (self.fsize, self.rin, self.rout):
            x.setFixedWidth(112); x.setAlignment(Qt.AlignRight)
        self.left.addWidget(_advanced(
            _field("RGB to grey", self.gray), _field("Field size", self.fsize),
            _field("Distance from contour", self.rin), _field("… up to", self.rout),
            _field("Fixed range from", self.imin), _field("… to", self.imax),
            _field("Share of pixels above OD", self.od_high)))
        for x in (self.stain, self.i0_check, self.gray):
            x.currentIndexChanged.connect(self._update_warn)
        for x in (self.i0_fields, self.i0_rel, self.fsize, self.rin, self.rout, self.imin, self.imax, self.od_high):
            x.valueChanged.connect(self._update_warn)
        for g in (self.main_od.group, self.i0_scope.group):
            g.buttonToggled.connect(lambda *_: self._update_warn())

        def apply(st):
            t = st.settings
            if self.stain.currentData() != t.stain_preset:   # leaves hand-set vectors of a preset alone
                t.stain_preset = self.stain.currentData()
                t.stain_vectors = [list(r) for r in STAIN_PRESETS[t.stain_preset]]
            t.main_od, t.i0_scope = self.main_od.value(), self.i0_scope.value()
            t.i0_fields, t.i0_check, t.i0_rel_pct = self.i0_fields.value(), self.i0_check.currentData(), round(self.i0_rel.value(), 2)
            t.gray_mode, t.i0_field_size = self.gray.currentData(), self.fsize.value()
            t.i0_ring_inner, t.i0_ring_outer = self.rin.value(), self.rout.value()
            t.i0_min, t.i0_max, t.od_high = self.imin.value(), self.imax.value(), round(self.od_high.value(), 3)
        self._apply.append(apply)
        # preview: one nucleus with its values
        self._cell_pick = QComboBox(); self._cell_pick.setMinimumWidth(130)
        self._mdata = None
        self._mpick = self._picker(self._load_cells)
        self._preview_head(tr("Preview"), self._mpick, self._cell_pick)
        row = QHBoxLayout(); row.setSpacing(12)
        self.cell_img = ImageBox(); self.cell_img.setFixedWidth(230); row.addWidget(self.cell_img)
        col = QVBoxLayout(); col.setSpacing(10)
        self.vals = QTableWidget(0, 2); self.vals.horizontalHeader().hide(); self.vals.verticalHeader().hide()
        self.vals.setShowGrid(False); self.vals.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.vals.horizontalHeader().setStretchLastSection(True)
        col.addWidget(self.vals, 1); self.profile = Profile(); col.addWidget(self.profile)
        row.addLayout(col, 1); self.right.addLayout(row, 1)
        self._cell_pick.currentIndexChanged.connect(lambda _i: self._show_cell())
        self._load_cells(self._data(self._mpick.currentIndex()))
        self._measure_changed()
        return lambda: {"measures": [k for k in REGISTRY if k in self._chips and self._chips[k].isChecked()],
                        "rim": {**rim, "threshold_pct_per_um": self.thr.value(), "min_um": self.min_um.value(),
                                "max_frac": self.max_frac.value() / 100, "action": self.action.value()}}

    def _measure_changed(self, *_):
        from ..measures import REGISTRY
        on = [k for k, b in self._chips.items() if b.isChecked()]
        users = [tr(SHORT[k]) for k in on if "i0" in REGISTRY[k].needs]
        self.i0.setChecked(bool(users))
        self.i0_hint.setText(tr("Needed by {who}", who=", ".join(users)) if users else tr("Not needed by any measure"))
        self.knee_box.setEnabled("radial_rim" in on)
        self._update_warn(); self._show_cell()

    def _load_cells(self, data) -> None:
        self._mdata = data
        self._cell_pick.blockSignals(True); self._cell_pick.clear()
        if data:
            sel = getattr(self.app, "selected", 0)
            rows = sorted((r for r in data[2].rows if r.get("counted", True)),
                          key=lambda r: (r["cell"] != sel, not r.get("rim_marked"), r["cell"]))
            for r in rows:
                self._cell_pick.addItem(tr("Nucleus {n}", n=r["cell"]), r["cell"])
        self._cell_pick.blockSignals(False)
        self._show_cell()

    def _show_cell(self) -> None:
        if not hasattr(self, "vals"):
            return
        cid = self._cell_pick.currentData()
        self.vals.setRowCount(0)
        if not self._mdata or cid is None:
            self.cell_img.set(None, tr("No nucleus on this image")); self.profile.set(None, 0); return
        from scipy import ndimage as ndi
        from ..analysis import pixel_size
        from ..measures import Ctx, rim, run
        info, img, res, _rv = self._mdata
        m = res.labels == cid
        sl = tuple(slice(max(s.start - 12, 0), s.stop + 12) for s in ndi.find_objects(m.astype(np.uint8))[0])
        mask, cm = m[sl], res.cells.get(cid)
        ps = pixel_size(self.study.settings, info.path)
        ctx = Ctx(rgb=img[sl], gray=res.gray[sl], i0=cm.i0 if cm else None, pixel_size=ps)
        on = [k for k, b in self._chips.items() if b.isChecked()]
        rs = {**self.work.rim, "threshold_pct_per_um": self.thr.value(), "min_um": self.min_um.value(),
              "max_frac": self.max_frac.value() / 100}
        v = run(ctx, mask, on, rs)
        knee = "radial_rim" in on and rim.has_knee(v, rs)
        layers = [(mask.astype(np.int32), T()["accent_primary"])]
        if knee:
            layers.append((rim.trim_mask(mask, v["rim_width_um"], ps).astype(np.int32), T()["accent_warn"]))
        self.cell_img.set(_qpix(outline_rgb(img[sl], layers, 1)))
        rows = [(c, val) for k in on for c, val in v.items()
                if c.startswith(COLUMN_OF.get(k, k)) and not c.endswith("_trim")]
        rows += [(tr("Knee"), tr("yes"))] if knee else []
        for c, val in dict(rows).items():
            r = self.vals.rowCount(); self.vals.insertRow(r)
            self.vals.setItem(r, 0, QTableWidgetItem(c))
            it = QTableWidgetItem(f"{val:.4g}" if isinstance(val, (int, float)) else str(val))
            it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter); self.vals.setItem(r, 1, it)
        self.vals.resizeColumnToContents(0)
        if ctx.i0 and "radial_rim" in on:
            _raw, sm, _step, radius = rim.profile(ctx, mask)
            self.profile.set(sm, (v.get("rim_width_um", 0) / (ps or 1)) / radius if knee and radius else 0)
        else:
            self.profile.set(None, 0)

    def _build_export(self):
        self.left.addWidget(_section("Tables"))
        for name, what in (("cells.csv", "one row per nucleus: measures, labels, who judged"),
                           ("images.csv", "one row per image: counts, quality, versions"),
                           ("summary.csv", "per subject and group")):
            self.left.addWidget(QLabel(f"<b>{name}</b>")); self.left.addWidget(_hint(tr(what)))
        b = QPushButton(tr("Export…")); b.setProperty("class", "primary")
        b.clicked.connect(self._export_now)
        self.left.addSpacing(8); self.left.addWidget(b, 0, Qt.AlignLeft)
        self._xpick = self._picker(self._show_export)
        self._preview_head(tr("cells.csv of"), self._xpick)
        self.xtable = QTableWidget(); self.xtable.verticalHeader().hide()
        self.xtable.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.right.addWidget(self.xtable, 1)
        self._show_export(self._data(self._xpick.currentIndex()))
        return lambda: {}

    def _export_now(self) -> None:
        self._finish(); self.closed.emit()
        if self.app is not None:
            self.app.export()

    def _show_export(self, data) -> None:
        self.xtable.clear(); self.xtable.setRowCount(0)
        if not data:
            return
        from ..export import measure_rows
        info, img, res, rv = data
        res2 = copy.copy(res); res2.rows = [dict(r) for r in res.rows if r.get("counted", True)][:12]
        measure_rows(self.study, info, img, res2, rv)
        cols = []
        for r in res2.rows:
            cols += [c for c in r if c not in cols and not isinstance(r[c], (list, dict))]
        first = ["cell", "decision"] + [c for c in cols if any(c.startswith(COLUMN_OF.get(k, k)) for k in self.study.measures)]
        cols = (first + [c for c in cols if c not in first])[:14]          # what the study measures first
        self.xtable.setColumnCount(len(cols)); self.xtable.setHorizontalHeaderLabels(cols)
        self.xtable.setRowCount(len(res2.rows))
        for i, r in enumerate(res2.rows):
            for j, c in enumerate(cols):
                v = r.get(c)
                self.xtable.setItem(i, j, QTableWidgetItem("" if v is None else f"{v:.4g}" if isinstance(v, float) else str(v)))
        self.xtable.resizeColumnsToContents()

    # ── save ──────────────────────────────────────────────
    def _applied(self):
        w = copy.deepcopy(self.work)
        for f in self._apply:
            f(w)
        return w

    def _settings_dict(self) -> dict:
        w = self._applied()
        return {"settings": asdict(w.settings), "folders": list(w.folders), "delimiters": list(w.delimiters),
                "roles": list(w.roles)}

    def _fit_left(self) -> None:
        """The settings column is as wide as its widest row, so nothing is cut."""
        if getattr(self, "_fill_left", False):
            self._sc.setFixedWidth(260); return
        body = self._sc.widget()
        body.adjustSize()
        need = max(body.minimumSizeHint().width(), body.sizeHint().width(), 340)
        self._sc.setFixedWidth(min(need + self._sc.verticalScrollBar().sizeHint().width() + 4, 520))

    def _changed(self) -> bool:
        return (self._values(), self.switch.isChecked(), self._settings_dict()) != self._start

    def _update_warn(self, *_) -> None:
        if not hasattr(self, "_start"):
            return
        on = self.key in RESULT_STATIONS and self._changed()
        if self.key == "detect" and hasattr(self, "ranks"):
            if not self.ranks.enabled():
                self.warn.setText(tr("Tick at least one model.")); return
            if on and self._new_key() != self.study.settings.cellpose.models_key:
                self.warn.setText(tr("After saving, {n} images wait for File › Segmentation …", n=self.n_images))
                return
        self.warn.setText(tr("⚠ affects {n} images", n=self.n_images) if on else "")

    def _new_key(self) -> str:
        from ..segment import models_key
        v = self._values()
        return models_key(v["models"], v["rounds"])

    def save(self) -> None:
        if not self._changed():
            self._finish(); self.closed.emit(); return
        w = self._applied()
        vals = self._values()
        if self._switchable and self.switch.isChecked() != self._start[1]:
            vals["enabled"] = self.switch.isChecked()
        if self.key == "review":                        # the Review step holds the rounds the app reads
            for n in w.pipeline.get("nodes", []):
                if n["type"] == "review":
                    n.setdefault("params", {})["rounds"] = vals["rounds"]["n"]
        if self.key == "labels" and "bounds" in vals:
            from ..classes import effective_schema
            bounds = vals.pop("bounds")
            schema = copy.deepcopy(effective_schema(w.settings))
            if schema:
                for c in schema["classes"]:
                    if c["key"] in bounds:
                        c["od_min"] = bounds[c["key"]]
                w.settings.class_schema = schema
        try:
            changed = stn.apply(w, self.key, vals)
        except stn.NeededError as e:
            QMessageBox.warning(self, tr(stn.LABELS[self.key]), str(e)); return
        if not changed:
            w.version += 1                              # only settings outside the station fields changed
        w.sync_models_key()                             # a new model list: images wait for File › Segmentation
        w.save()
        self.saved = w
        self._finish()
        self.saved_study.emit(w)


StationWindow = StationView        # old name, kept for callers and tests
