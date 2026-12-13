"""The cell panel: metric cards, I₀ status, OD map, radial profile, histogram
of the per-pixel OD — the distribution inside one cell (mockup "Auswertung")."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from ..i18n import tr
from .style import T

OD_SCALE = 0.4            # colour scale of map and histogram: 0 … 0.4 OD


def _magma(v: np.ndarray) -> np.ndarray:
    from matplotlib import colormaps
    return (colormaps["magma_r"](np.clip(v, 0, 1))[..., :3] * 255).astype(np.uint8)


def _fmt(v, n=3) -> str:
    return "–" if v is None else f"{v:.{n}f}"


STATUS_TEXT = {"kept": "counted, open", "confirmed": "confirmed", "warn": "I₀ warning, open",
               "excluded": "excluded",
               "discarded": "discarded"}
CONTOUR_TEXT = {"cellpose": "from the model", "hybrid": "hybrid (model + OD edge)",
                "threshold": "OD threshold", "manual": "drawn by hand"}
_STATUS_TOKEN = {"kept": "fg_secondary", "confirmed": "state_finished", "warn": "accent_warn",
                 "excluded": "accent_warn", "discarded": "fg_muted"}


def status_colors(status: str) -> tuple[str, str]:
    """Text and pill colour for a status, from the current theme's tokens."""
    from .style import T, _mix
    t = T(); fg = t[_STATUS_TOKEN[status]]
    return fg, _mix(t["panel_bg"], fg, 0.14)


def chip(text: str, status: str) -> str:
    """Rich-text pill in the status colours (same as the contours)."""
    fg, bg = status_colors(status)
    return f'<span style="color:{fg};background:{bg};">&nbsp;{text}&nbsp;</span>'


def state_of(row: dict) -> str:
    """'confirmed' (reviewer said yes), 'warn' (kept, I₀ check failed, still open), else the status."""
    if row.get("confirmed"):
        return "confirmed"
    return "warn" if row.get("i0_warning") else row["status"]


def edit_note(parent, title: str, text: str) -> str | None:
    """Remark editor as in ErysReview: returns the new text ('' deletes), None = cancelled.
    Keys typed here stay in the text field, so '1' or 'X' never trigger a shortcut."""
    from PySide6.QtWidgets import QDialog, QDialogButtonBox, QPlainTextEdit, QPushButton
    dlg = QDialog(parent); dlg.setWindowTitle(title); dlg.resize(440, 300)
    v = QVBoxLayout(dlg)
    edit = QPlainTextEdit(text); edit.setPlaceholderText("Remark for discussion – stays in the review, not in the export.")
    v.addWidget(edit, 1)
    box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
    result = {"text": None}
    if text:
        delete = QPushButton("Delete"); delete.setStyleSheet("color: #B83A3A;")
        box.addButton(delete, QDialogButtonBox.DestructiveRole)
        delete.clicked.connect(lambda: (result.update(text=""), dlg.accept()))
    box.accepted.connect(lambda: (result.update(text=edit.toPlainText().strip()), dlg.accept()))
    box.rejected.connect(dlg.reject)
    v.addWidget(box)
    edit.setFocus()
    dlg.exec()
    return result["text"]


class Fold(QWidget):
    """A section with a title that opens and closes its body."""
    def __init__(self, title: str, body: QWidget, opened: bool = False, on_toggle=None, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(4)
        self.btn = QToolButton(text=title); self.btn.setCheckable(True)
        self.btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn.setStyleSheet("QToolButton { border: none; font-weight: 600; padding: 0; }")
        self.body = body
        lay.addWidget(self.btn); lay.addWidget(body)
        self.btn.setChecked(opened); self._show(opened)
        self.btn.toggled.connect(self._show)
        if on_toggle:
            self.btn.toggled.connect(on_toggle)

    def _show(self, on: bool) -> None:
        self.btn.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.body.setVisible(on)


class ODMap(QWidget):
    """Per-pixel OD inside the cell, cropped to the cell."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(150, 130)
        self._img: QImage | None = None

    def set_data(self, od: np.ndarray | None, mask: np.ndarray | None) -> None:
        if od is None or mask is None or not mask.any():
            self._img = None
        else:
            rgb = _magma(od / OD_SCALE)
            rgb[~mask] = (232, 228, 220)
            h, w, _ = rgb.shape
            self._img = QImage(np.ascontiguousarray(rgb).data, w, h, 3 * w, QImage.Format_RGB888).copy()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        if self._img is None:
            p.setPen(self.palette().mid().color())
            p.drawText(self.rect(), Qt.AlignCenter, "no cell selected")
            return
        bar = 14
        area = QRectF(0, 0, self.width(), self.height() - bar - 4)
        s = min(area.width() / self._img.width(), area.height() / self._img.height())
        w, h = self._img.width() * s, self._img.height() * s
        p.drawImage(QRectF((area.width() - w) / 2, (area.height() - h) / 2, w, h), self._img)
        # colour bar
        y = self.height() - bar
        ramp = _magma(np.linspace(0, 1, 100)[None, :])
        bimg = QImage(np.ascontiguousarray(ramp).data, 100, 1, 300, QImage.Format_RGB888).copy()
        p.drawImage(QRectF(22, y + 3, self.width() - 60, 6), bimg)
        p.setPen(self.palette().text().color())
        f = p.font(); f.setPointSizeF(f.pointSizeF() * 0.8); p.setFont(f)
        p.drawText(QRectF(0, y, 20, bar), Qt.AlignRight | Qt.AlignVCenter, "0")
        p.drawText(QRectF(self.width() - 36, y, 36, bar), Qt.AlignLeft | Qt.AlignVCenter, f" {_fmt(OD_SCALE, 1)}")


class Profile(QWidget):
    """Radial profile: mean pixel OD from the centre to the membrane."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(150, 130)
        self._v: list = []
        self._seam = 0.0

    def set_data(self, values: list, seam: float = 0.0) -> None:
        """seam: share of the radius on the membrane side that the knee cuts off (shaded)."""
        self._v = [v for v in values]
        self._seam = seam
        self.update()

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        fg = self.palette().text().color(); mid = self.palette().mid().color()
        L, R, mt, B = 8, 8, 14, 18
        W, H = self.width() - L - R, self.height() - mt - B
        if self._seam > 0:
            shade = QColor(T()["accent_warn"]); shade.setAlphaF(0.18)
            p.fillRect(QRectF(L + W * (1 - self._seam), mt, W * self._seam, H), shade)
        p.setPen(QPen(mid, 1)); p.drawLine(L, mt + H, L + W, mt + H)
        f = p.font(); f.setPointSizeF(f.pointSizeF() * 0.8); p.setFont(f)
        p.setPen(fg)
        p.drawText(QRectF(L, mt + H + 2, 80, 14), Qt.AlignLeft, "centre")
        p.drawText(QRectF(L + W - 80, mt + H + 2, 80, 14), Qt.AlignRight, "membrane")
        vals = [v for v in self._v if v is not None]
        if not vals:
            return
        top = max(max(vals) * 1.15, 0.05)
        n = len(self._v)
        pts = [QPointF(L + i * W / max(n - 1, 1), mt + H - (v / top) * H)
               for i, v in enumerate(self._v) if v is not None]
        accent = QColor("#2161D9")
        p.setPen(QPen(accent, 2)); p.drawPolyline(QPolygonF(pts))
        p.setBrush(accent)
        for q in pts:
            p.drawEllipse(q, 2.5, 2.5)
        p.setPen(fg)
        p.drawText(QPointF(pts[0].x() + 4, pts[0].y() - 4), _fmt(self._v[0], 2) if self._v[0] is not None else "")
        if self._v[-1] is not None:
            p.drawText(QRectF(pts[-1].x() - 40, pts[-1].y() - 16, 38, 14), Qt.AlignRight, _fmt(self._v[-1], 2))


def i0_band(row: dict, s) -> tuple[float, float] | None:
    """The I₀ range the check uses, so the axis turns red exactly where the check fails;
    None when there is nothing to check against (grey line)."""
    p = s.i0_rel_pct / 100
    if s.i0_check == "relativ":
        ref = row.get("i0_background")
        return None if ref is None else (ref * (1 - p), ref * (1 + p))
    if s.i0_check == "lokal":
        return None if row.get("i0_field_spread_pct") is None else (row["i0"] * (1 - p), row["i0"] * (1 + p))
    return (s.i0_min, s.i0_max)


class I0Axis(QWidget):
    """I₀ on a line: green where the check passes, red outside, the fields as dots,
    the mean as a bar. The range fits band and dots."""
    GREEN, RED, GREY = QColor("#9FD0B4"), QColor("#E3A29C"), QColor("#C9C9C4")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(70)
        self._fields: list = []; self._mean = None; self._band = None; self._ref = None; self._fmt_band = "g"

    def set_data(self, fields: list, mean: float, band, ref=None, fmt_band: str = "g") -> None:
        self._fields, self._mean, self._band, self._ref, self._fmt_band = fields, mean, band, ref, fmt_band
        self.update()

    def paintEvent(self, _):
        if self._mean is None:
            return
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        fg = self.palette().text().color(); muted = self.palette().placeholderText().color()
        f = p.font(); f.setPointSizeF(f.pointSizeF() * 0.8); p.setFont(f)
        vals = [*self._fields, self._mean, *(self._band or ()), *([self._ref] if self._ref is not None else [])]
        lo, hi = min(vals), max(vals)
        pad = max(hi - lo, 1.0) * 0.1
        lo, hi = lo - pad, hi + pad
        L, R, y = 14, 14, 38
        x = lambda v: L + (v - lo) / (hi - lo) * (self.width() - L - R)
        x0, x1 = x(lo), x(hi)
        if self._band is None:
            p.setPen(QPen(self.GREY, 6, Qt.SolidLine, Qt.RoundCap)); p.drawLine(QPointF(x0, y), QPointF(x1, y))
        else:
            b0, b1 = x(self._band[0]), x(self._band[1])
            p.setPen(QPen(self.RED, 6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, y), QPointF(b0, y)); p.drawLine(QPointF(b1, y), QPointF(x1, y))
            p.setPen(QPen(self.GREEN, 6, Qt.SolidLine, Qt.FlatCap)); p.drawLine(QPointF(b0, y), QPointF(b1, y))
        xm = x(self._mean)
        below = [(xm, f"Ø {self._mean:.1f}", fg, True)]
        if self._band is not None:
            below += [(x(v), f"{v:{self._fmt_band}}", muted, False) for v in self._band]
        if self._ref is not None:
            xr = x(self._ref)
            p.setPen(Qt.NoPen); p.setBrush(muted)
            p.drawPolygon(QPolygonF([QPointF(xr, y + 6), QPointF(xr - 4, y + 12), QPointF(xr + 4, y + 12)]))
            below.append((xr, f"BG {self._ref:.1f}", muted, False))
        placed: list = []
        for bx, text, col, bold in below:        # mean first; skip labels that would overlap one already drawn
            hw = p.fontMetrics().horizontalAdvance(text) / 2 + 3
            if any(abs(bx - q) < hw + qw for q, qw in placed):
                continue
            placed.append((bx, hw))
            f.setBold(bold); p.setFont(f); p.setPen(col)
            p.drawText(QRectF(bx - 30, y + 12, 60, 16), Qt.AlignCenter, text)
        f.setBold(False); p.setFont(f)
        last = -1e9; row = 0
        for v in sorted(self._fields):           # dots, labels above; close labels alternate rows
            fx = x(v)
            row = 1 - row if fx - last < 40 else 0
            last = fx
            p.setPen(muted); p.drawText(QRectF(fx - 30, y - 22 - 12 * row, 60, 14), Qt.AlignCenter, f"{v:.1f}")
        p.setPen(QPen(self.palette().base().color(), 1.5)); p.setBrush(fg)
        for v in self._fields:
            p.drawEllipse(QPointF(x(v), y), 5, 5)
        p.setPen(Qt.NoPen); p.drawRoundedRect(QRectF(xm - 1.5, y - 11, 3, 22), 1.5, 1.5)


UNIT = {"_um2": "µm²", "_px2": "px²", "_um": "µm", "_px": "px"}


def value_lines(measures: list, values: dict) -> list[tuple[str, str, str]]:
    """(label, value, unit) per chosen measure that is not OD or the rim: its first column."""
    from ..measures import REGISTRY
    out = []
    for k in measures:
        if k in ("od_mean", "od_sum", "radial_rim") or k not in REGISTRY:
            continue
        col = next((c for c in values if (c == k or c.startswith(k + "_")) and not c.endswith("_trim")), None)
        if col is None:
            continue
        unit = next((u for suf, u in UNIT.items() if col.endswith(suf)), "")
        v = values[col]
        out.append((tr(REGISTRY[k].label), f"{v:.3g}" if isinstance(v, float) and abs(v) < 10 else f"{v:.1f}", unit))
    return out


class CellPanel(QWidget):
    """One column for the selected nucleus (spec 2026-12-11): value, I₀, OD map and radial profile,
    pale seam, the study's label groups. What shows follows the study's measures."""
    picked = Signal(str, str)                   # group key, class key ("" = taken back)
    trim = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.measures: list = []; self.groups: list = []
        self.segments: dict[str, dict[str, QPushButton]] = {}
        self.rest_rows = 0
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(14)
        self.empty = QLabel(tr("No nucleus selected"), objectName="caption"); self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setMinimumHeight(60); lay.addWidget(self.empty)
        self.body = QWidget(); bl = QVBoxLayout(self.body); bl.setContentsMargins(0, 0, 0, 0); bl.setSpacing(14)
        top = QHBoxLayout(); top.setSpacing(6)
        self.big = QLabel("–", objectName="inspectorValue")
        f = self.big.font(); f.setPointSizeF(f.pointSizeF() * 2.1); f.setBold(True); self.big.setFont(f)
        self.unit = QLabel("", objectName="caption")
        self.badge = QLabel("")
        top.addWidget(self.big); top.addWidget(self.unit, 0, Qt.AlignBottom); top.addStretch(1)
        top.addWidget(self.badge, 0, Qt.AlignVCenter)
        bl.addLayout(top)
        self.rest = QGridLayout(); self.rest.setHorizontalSpacing(12); self.rest.setVerticalSpacing(4)
        bl.addLayout(self.rest)
        self.i0_axis = I0Axis(); bl.addWidget(self.i0_axis)
        self.i0_warn = QLabel(""); bl.addWidget(self.i0_warn)
        pics = QGridLayout(); pics.setHorizontalSpacing(10); pics.setVerticalSpacing(4)
        self.map_t = QLabel(tr("OD map"), objectName="caption"); self.map = ODMap()
        self.prof_t = QLabel(tr("Radial profile"), objectName="caption"); self.prof = Profile()
        pics.addWidget(self.map_t, 0, 0); pics.addWidget(self.map, 1, 0)
        pics.addWidget(self.prof_t, 0, 1); pics.addWidget(self.prof, 1, 1)
        pics.setColumnStretch(0, 1); pics.setColumnStretch(1, 1)
        bl.addLayout(pics)
        self.knee = QWidget(); kl = QHBoxLayout(self.knee); kl.setContentsMargins(0, 0, 0, 0); kl.setSpacing(10)
        self.knee_text = QLabel(""); self.knee_od = QLabel("", objectName="caption")
        self.b_trim = QPushButton(""); self.b_trim.setFocusPolicy(Qt.NoFocus); self.b_trim.clicked.connect(self.trim)
        kl.addWidget(self.knee_text); kl.addWidget(self.knee_od); kl.addStretch(1); kl.addWidget(self.b_trim)
        bl.addWidget(self.knee)
        self.labels_box = QFrame(objectName="labelsBox")
        self.labels_l = QVBoxLayout(self.labels_box); self.labels_l.setContentsMargins(0, 10, 0, 0); self.labels_l.setSpacing(10)
        bl.addWidget(self.labels_box)
        lay.addWidget(self.body)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self.show_cell(None, {})

    @property
    def od_study(self) -> bool:
        return "od_mean" in self.measures or "od_sum" in self.measures

    def configure(self, measures: list, groups: list) -> None:
        """The study's measures and its object label groups (set in the settings only)."""
        self.measures, self.groups = list(measures), list(groups)
        while self.labels_l.count():
            w = self.labels_l.takeAt(0).widget()
            if w:
                w.setParent(None); w.deleteLater()           # gone now, not at the next idle loop
        self.segments, self.proposal_note = {}, {}
        for g in self.groups:
            head = QHBoxLayout()
            head.addWidget(QLabel(g["label"], objectName="caption")); head.addStretch(1)
            keys = " ".join(c.get("hotkey", "") for c in g["classes"]).strip()
            head.addWidget(QLabel(keys, objectName="caption"))
            row = QFrame(objectName="labelTrack"); rl = QHBoxLayout(row); rl.setContentsMargins(2, 2, 2, 2); rl.setSpacing(2)
            self.segments[g["key"]] = {}
            for c in g["classes"]:
                b = QPushButton(c["label"], objectName="labelSegment"); b.setCheckable(True); b.setFocusPolicy(Qt.NoFocus)
                b.clicked.connect(lambda on, gk=g["key"], ck=c["key"]: self._click(gk, ck, on))
                rl.addWidget(b, 1); self.segments[g["key"]][c["key"]] = b
            box = QWidget(); bl = QVBoxLayout(box); bl.setContentsMargins(0, 0, 0, 0); bl.setSpacing(6)
            note = QLabel("", objectName="caption"); note.hide(); self.proposal_note[g["key"]] = note
            bl.addLayout(head); bl.addWidget(row); bl.addWidget(note)
            self.labels_l.addWidget(box)
        self.labels_box.setVisible(bool(self.groups))

    def _click(self, group: str, cls: str, on: bool) -> None:
        for k, b in self.segments[group].items():
            if k != cls:
                b.setChecked(False)
        self.picked.emit(group, cls if on else "")

    def _set_labels(self, chosen: dict, proposed: dict, values: dict | None = None) -> None:
        """A decision is checked; a proposal without a decision only gets a dashed frame and a note
        (Finn 2026-12-13: proposal and confirmation; only what is decided counts)."""
        for g, segs in self.segments.items():
            pick, prop = chosen.get(g), (None if chosen.get(g) else proposed.get(g))
            for k, b in segs.items():
                b.setChecked(k == pick)
                b.setProperty("proposed", k == prop)
                b.style().unpolish(b); b.style().polish(b)
            note = self.proposal_note.get(g)
            if note is not None:
                note.setVisible(prop is not None)
                if prop is not None:
                    note.setText(self._proposal_text(g, prop, values or {}))

    def _proposal_text(self, group: str, cls: str, values: dict) -> str:
        from ..labels import ROW_MEASURES
        g = next((x for x in self.groups if x["key"] == group), {})
        rule = g.get("rule") or {}
        meas = rule.get("measure", "")
        v = values.get(meas)
        bound = next((b.get("min") for b in rule.get("bounds", []) if b["class"] == cls), None)
        name = tr(ROW_MEASURES.get(meas, meas))
        if v is None:
            return tr("Proposed")
        if bound is not None:
            return tr("Proposed: {m} {v} ≥ {b}", m=name, v=f"{v:.2f}", b=f"{bound:g}")
        lows = [b.get("min") for b in rule.get("bounds", []) if b.get("min") is not None]
        return tr("Proposed: {m} {v} < {b}", m=name, v=f"{v:.2f}", b=f"{min(lows):g}") if lows else tr("Proposed")

    def _clear_rest(self) -> None:
        while self.rest.count():
            w = self.rest.takeAt(0).widget()
            if w:
                w.setParent(None); w.deleteLater()
        self.rest_rows = 0

    def show_cell(self, row: dict | None, values: dict, cm=None, gray=None, labels=None, s=None,
                  knee: dict | None = None, blind: bool = False, chosen: dict | None = None,
                  proposed: dict | None = None) -> None:
        """blind: values, I₀ and plots stay hidden until the image is finished (Study.blind)."""
        self.empty.setVisible(row is None); self.body.setVisible(row is not None)
        self._clear_rest()
        if row is None:
            self.map.set_data(None, None); self.prof.set_data([])
            return
        fg, bg = status_colors(state_of(row))
        self.badge.setText(tr(STATUS_TEXT[state_of(row)]))
        self.badge.setStyleSheet(f"color:{fg};background:{bg};border-radius:5px;padding:2px 8px;font-weight:600;")
        self._set_labels(chosen or {}, proposed or {}, {**(row or {}), **(values or {})})
        od, rim = self.od_study, "radial_rim" in self.measures
        lines = [] if blind else value_lines(self.measures, values)
        if blind:
            self.big.setText("–"); self.unit.setText("")
        elif od:
            self.big.setText(_fmt(row["od"])); self.unit.setText("OD")
        elif lines:
            self.big.setText(lines[0][1]); self.unit.setText(f"{lines[0][2]} {lines[0][0]}".strip())
            lines = lines[1:]
        else:
            self.big.setText("–"); self.unit.setText("")
        if not od:
            for i, (name, v, u) in enumerate(lines):
                self.rest.addWidget(QLabel(name, objectName="caption"), i, 0)
                val = QLabel(f"{v} {u}".strip()); val.setAlignment(Qt.AlignRight); self.rest.addWidget(val, i, 1)
            self.rest_rows = len(lines)
        show_od = od and not blind
        vals = [row[f"i0_field{k + 1}"] for k in range(s.i0_fields) if row.get(f"i0_field{k + 1}") is not None] if s else []
        self.i0_axis.setVisible(show_od and row.get("i0") is not None and bool(vals))
        if self.i0_axis.isVisibleTo(self):
            self.i0_axis.set_data(vals, row["i0"], i0_band(row, s),
                                  row.get("i0_background") if s.i0_check == "relativ" else None,
                                  "g" if s.i0_check not in ("relativ", "lokal") else ".1f")
        bad = show_od and (row.get("i0") is None or not row.get("i0_ok", True))
        self.i0_warn.setVisible(bad)
        if bad:
            self.i0_warn.setText(tr("⚠ No background found") if row.get("i0") is None else tr("⚠ I₀ outside the range"))
        self.i0_warn.setStyleSheet(f"color:{T()['accent_warn']};")
        self.map.setVisible(show_od); self.map_t.setVisible(show_od)
        self.prof.setVisible(rim and not blind); self.prof_t.setVisible(rim and not blind)
        if show_od and cm is not None and cm.i0 and labels is not None:
            from scipy import ndimage as ndi
            sl = ndi.find_objects((labels == row["cell"]).astype(np.uint8))
            if sl and sl[0] is not None:
                pad = 4; H, W = labels.shape; sl = sl[0]
                y0, y1 = max(sl[0].start - pad, 0), min(sl[0].stop + pad, H)
                x0, x1 = max(sl[1].start - pad, 0), min(sl[1].stop + pad, W)
                o = -np.log10(np.clip(gray[y0:y1, x0:x1], 1, None) / cm.i0)
                self.map.set_data(o, labels[y0:y1, x0:x1] == row["cell"])
            else:
                self.map.set_data(None, None)
        else:
            self.map.set_data(None, None)
        self.prof.set_data(cm.profile if cm is not None else [],
                           knee["width"] / knee["radius"] if knee and knee.get("radius") else 0.0)
        self.knee.setVisible(knee is not None and rim)
        if knee is not None:
            self.knee_text.setText(tr("Pale seam {w} µm", w=_fmt(knee["width"], 1)))
            self.knee_od.setText("" if blind else f"OD {_fmt(knee['od'])} → {_fmt(knee['od_trim'])}")
            self.b_trim.setText(tr("Keep Contour (T)") if knee["trim"] else tr("Trim (T)"))
