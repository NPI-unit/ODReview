"""Building blocks of the Segmentation station (mockup erkennung-station v2): the ranked model
list with one row per model, the run on the preview image and the merged preview drawing."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPoint, Qt, QThread, Signal
from PySide6.QtWidgets import (QCheckBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QMenu, QToolButton,
                               QVBoxLayout, QWidget)

from ..detection import models as reg
from ..i18n import tr
from .icons import icon, pixmap
from .style import T

DEFAULTS = reg.DEFAULTS


def model_colors() -> list[str]:
    t = T()
    return [t["accent_primary"], t["state_in_progress"], t["accent_positive"], t["accent_warn"], t["accent_error"]]


class ModelRow(QFrame):
    """grip | tick | rank | colour | name | found | › | ⋯ ; opens to this model's own settings."""
    changed = Signal()
    remove = Signal(object)
    drag = Signal(object, QPoint)            # (row, global position) while the grip is held
    dropped = Signal(object, QPoint)

    def __init__(self, entry: dict, base: dict):
        super().__init__(objectName="modelRow")
        self.entry = dict(entry)
        self.entry["params"] = {**DEFAULTS, **base, **(entry.get("params") or {})}
        v = QVBoxLayout(self); v.setContentsMargins(6, 4, 6, 4); v.setSpacing(0)
        h = QHBoxLayout(); h.setSpacing(8); v.addLayout(h)
        self.grip = QLabel(); self.grip.setPixmap(pixmap("grip", T()["fg_muted"], 16))
        self.grip.setCursor(Qt.OpenHandCursor); self.grip.setToolTip(tr("Drag to change the rank"))
        self.grip.installEventFilter(self)
        self.check = QCheckBox(); self.check.setChecked(entry.get("enabled", True))
        self.check.setAccessibleName(tr("Use {m}", m=reg.label(entry)))
        self.check.toggled.connect(lambda *_: self.changed.emit())
        self.rank, self.dot = QLabel(objectName="modelRank"), QLabel()
        self.name = QLabel(reg.label(entry), objectName="modelName")
        why = reg.available(entry)
        if why:
            self.name.setText(f"{reg.label(entry)}  ({tr(why)})"); self.name.setProperty("class", "warnText")
        self.found = QLabel("", objectName="modelFound"); self.found.setToolTip(tr("Found on the preview image"))
        self.chev = QToolButton(text="›", objectName="cardTool")
        self.chev.setToolTip(tr("Settings of this model")); self.chev.clicked.connect(self.toggle_open)
        more = QToolButton(objectName="cardTool"); more.setIcon(icon("more", T()["fg_secondary"], 16))
        more.setToolTip(tr("More")); more.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(more); m.addAction(tr("Remove"), lambda: self.remove.emit(self)); more.setMenu(m)
        for x in (self.grip, self.check, self.rank, self.dot):
            h.addWidget(x)
        h.addWidget(self.name, 1)
        for x in (self.found, self.chev, more):
            h.addWidget(x)
        self.settings_box = QWidget(); g = QVBoxLayout(self.settings_box); g.setContentsMargins(30, 6, 4, 6)
        self.fields: dict = {}
        p = self.entry["params"]
        for key in reg.spec(entry).settings:
            if key == "input":
                from .station_window import Segmented, _field
                w = Segmented([("dab", "DAB"), ("rgb", "RGB")], p["input"])
                w.group.buttonToggled.connect(lambda *_: self.changed.emit())
            else:
                lo, hi, dec, step, suf = {"diameter": (5, 300, 0, 1, " px"), "flow": (0, 3, 2, 0.05, ""),
                                          "cellprob": (-6, 6, 2, 0.25, "")}[key]
                w = QDoubleSpinBox(decimals=dec, minimum=lo, maximum=hi, singleStep=step, suffix=suf)
                w.setValue(float(p[key])); w.setFixedWidth(96); w.setAlignment(Qt.AlignRight)
                w.valueChanged.connect(lambda *_: self.changed.emit())
                from .station_window import _field
            self.fields[key] = w
            g.addWidget(_field({"input": "Input", "diameter": "Diameter", "flow": "Flow",
                                "cellprob": "Cell probability"}[key], w))
        if not self.fields:
            from .station_window import _hint
            g.addWidget(_hint(tr("{m} reads the image itself; there is nothing to set.", m=reg.label(entry))))
        self.settings_box.hide(); v.addWidget(self.settings_box)

    def toggle_open(self) -> None:
        opened = self.settings_box.isHidden()          # isVisible() is False while the window is not shown yet
        self.settings_box.setVisible(opened)
        self.chev.setText("⌄" if opened else "›")

    def set_rank(self, i: int | None, color: str) -> None:
        from PySide6.QtGui import QColor, QPainter, QPixmap
        self.rank.setText(str(i) if i else "")
        pm = QPixmap(18, 10); pm.fill(Qt.transparent)
        if i:
            p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setPen(Qt.NoPen)
            p.setBrush(QColor(color)); p.drawRoundedRect(0, 3, 18, 4, 2, 2); p.end()
        self.dot.setPixmap(pm)
        self.setProperty("off", i is None); self.style().unpolish(self); self.style().polish(self)

    def value(self) -> dict:
        p = dict(self.entry["params"])
        for k, w in self.fields.items():
            p[k] = w.value() if k == "input" else round(float(w.value()), 3)
        return {**{k: v for k, v in self.entry.items() if k != "params"}, "params": p,
                "enabled": self.check.isChecked()}

    def eventFilter(self, obj, e) -> bool:
        if obj is self.grip:
            t = e.type()
            if t == e.Type.MouseButtonPress:
                self.grip.setCursor(Qt.ClosedHandCursor); return True
            if t == e.Type.MouseMove and e.buttons() & Qt.LeftButton:
                self.drag.emit(self, e.globalPosition().toPoint()); return True
            if t == e.Type.MouseButtonRelease:
                self.grip.setCursor(Qt.OpenHandCursor); self.dropped.emit(self, e.globalPosition().toPoint()); return True
        return super().eventFilter(obj, e)


class RankList(QWidget):
    """The study's models, top = rank 1. Drag a row by its grip to move it."""
    changed = Signal()

    def __init__(self, entries: list[dict], base: dict):
        super().__init__()
        self.base = base
        self.v = QVBoxLayout(self); self.v.setContentsMargins(0, 0, 0, 0); self.v.setSpacing(6)
        self.rows: list[ModelRow] = []
        for e in entries:
            self.add(e, emit=False)
        self._renumber()

    def add(self, entry: dict, emit: bool = True) -> ModelRow:
        r = ModelRow(entry, self.base)
        r.changed.connect(self._renumber); r.changed.connect(self.changed)
        r.remove.connect(self._remove); r.dropped.connect(self._drop)
        self.rows.append(r); self.v.addWidget(r)
        if emit:
            self._renumber(); self.changed.emit()
        return r

    def _remove(self, row: ModelRow) -> None:
        self.rows.remove(row); row.setParent(None); row.deleteLater()
        self._renumber(); self.changed.emit()

    def _drop(self, row: ModelRow, at: QPoint) -> None:
        y = self.mapFromGlobal(at).y()
        j = sum(1 for r in self.rows if r is not row and r.geometry().center().y() < y)
        self.move(self.rows.index(row), j)

    def move(self, i: int, j: int) -> None:
        if i == j:
            return
        row = self.rows.pop(i); self.rows.insert(j, row)
        for r in self.rows:
            self.v.removeWidget(r)
        for r in self.rows:
            self.v.addWidget(r)
        self._renumber(); self.changed.emit()

    def _renumber(self) -> None:
        cols, n = model_colors(), 0
        for r in self.rows:
            if r.check.isChecked():
                n += 1
                r.set_rank(n, cols[(n - 1) % len(cols)])
            else:
                r.set_rank(None, T()["fg_muted"])

    def enabled(self) -> list[dict]:
        return [r.value() for r in self.rows if r.check.isChecked()]

    def values(self) -> list[dict]:
        return [r.value() for r in self.rows]

    def color_of(self, name: str) -> str:
        cols = model_colors()
        on = [r.entry["name"] for r in self.rows if r.check.isChecked()]
        return cols[on.index(name) % len(cols)] if name in on else T()["fg_muted"]


class RankRun(QThread):
    """The ticked models on the preview image (nothing is saved)."""
    done = Signal(dict, object)                # {name: labels or error text}, image

    def __init__(self, img, pixel_size, entries, stains):
        super().__init__(); self.args = (img, pixel_size, entries, stains)

    def run(self) -> None:
        img, px, entries, stains = self.args
        out = {}
        for e in entries:
            try:
                out[e["name"]] = reg.run(e, img, px, stains)
            except Exception as ex:             # a model that cannot run: say so, keep the others
                out[e["name"]] = str(ex)
        self.done.emit(out, img)


def ranked_rgb(img: np.ndarray, labels: np.ndarray, color_of: list[str], dashed: list[bool], width: int) -> np.ndarray:
    """Object k+1's outline in color_of[k]; dashed[k] = round 2 (a gap every few pixels)."""
    from PySide6.QtGui import QColor
    from scipy import ndimage as ndi
    out = img[..., :3].astype(np.uint8).copy()
    if not labels.any():
        return out
    edge = (labels > 0) & (ndi.minimum_filter(labels, 3) != ndi.maximum_filter(labels, 3))
    lab = labels.copy()
    if width > 1:
        grown = ndi.grey_dilation(np.where(edge, labels, 0), size=(2 * width - 1, 2 * width - 1))
        edge = grown > 0; lab = grown
    yy, xx = np.indices(labels.shape)
    gap = ((yy + xx) // (4 * width)) % 2 == 1
    dash = np.array([False] + list(dashed))
    edge &= ~(dash[lab] & gap)
    rgb = np.array([(0, 0, 0)] + [(QColor(c).red(), QColor(c).green(), QColor(c).blue()) for c in color_of], np.uint8)
    out[edge] = rgb[lab[edge]]
    return out
