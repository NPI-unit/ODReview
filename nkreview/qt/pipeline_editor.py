"""Study setup as a workflow (US6, mockup "ODReview Studie als Workflow", 07.12.2026).

Steps on a canvas with the wires between them, branches allowed. The editor only sets the
study up: a step that costs time can be previewed on one sample image, nothing here runs the
whole study (no "Run all"); processing happens in the review window.
"""

from __future__ import annotations


import numpy as np
import json

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QFrame, QGraphicsItem, QGraphicsObject,
    QGraphicsPathItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMenu,
    QMessageBox, QProgressBar, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget, QWidgetAction,
)

from ..i18n import LANGUAGES, language, set_language, tr
from ..pipeline import Cancelled, Context, Node, Pipeline, PipelineError, run, template
from ..pipeline import registry
from ..pipeline.graph import TEMPLATES
from .icons import pixmap
from .studies import STEP_PAGE
from .style import T

W, H = 178, 108                      # step card
COL, ROW = 300, 170                  # auto layout grid
PER_ROW = 5                          # steps in a row before the layout wraps
STEPS = {  # type -> (label, icon)
    "import": ("Images", "list"), "objective": ("Objective", "search"), "preprocess": ("Contrast", "contrast"),
    "propose": ("Propose", "cell"), "merge": ("Merge", "cell"), "detect": ("Detect nuclei", "cell"),
    "check": ("Check", "check"), "review": ("Review", "eye"), "i0": ("I₀ fields", "field"),
    "unmix": ("Unmix", "contrast"), "measure": ("Measure OD", "notes"), "classify": ("Classify", "list"),
    "export": ("Export", "notes"),
}
TEMPLATE_NAMES = {"od_today": "Nuclei OD, as today", "two_stage": "Two-stage detection"}
NOUNS = {"image_original": "{n} images", "proposals": "{n} candidates", "candidates": "{n} candidates",
         "nuclei": "{n} nuclei", "measures": "{n} nuclei", "table": "{n} rows", "i0": "{n} fields"}
STUDY = "As in the study"
CHOICES = {  # (step type, param) -> {stored value: shown text}
    ("propose", "model"): {"dab": "Study segmentation", "instanseg_rgb": "InstanSeg, original image",
                           "nuclei": "Cellpose 3 nuclei, enhanced", "instanseg": "InstanSeg, enhanced",
                           "nuclei_ft": "Cellpose 3 nuclei, fine-tuned"},
    ("i0", "scope"): {"": STUDY, "zelle": "Per cell", "bild": "Per image"},
}
PARAMS = {"model": "Model", "denoise": "Denoise", "detector": "Checker", "rounds": "Rounds",
          "edge_margin": "Edge margin (px)", "scope": "Fields", "fields": "Fields per cell or image",
          "field_size": "Field size (px)", "ring_inner": "Ring from (px)", "ring_outer": "Ring to (px)"}
HIDDEN = {"detect"}         # replaced by propose + merge; old studies still run it


def label(t: str) -> str:
    return tr(STEPS.get(t, (t.capitalize(),))[0])


def shown(type_: str, key: str, v) -> str:
    c = CHOICES.get((type_, key))
    return tr(c.get(v, str(v))) if c else str(v)


def count_of(name: str, v) -> int | None:
    """How many objects a step output holds (for the wires), None if it is not countable."""
    if isinstance(v, np.ndarray) and v.ndim == 2 and v.dtype.kind in "iu":
        return int(len(np.unique(v[v > 0])))
    if isinstance(v, tuple) and v and isinstance(v[0], np.ndarray):        # (labels, sources)
        return count_of(name, v[0])
    if isinstance(getattr(v, "labels", None), np.ndarray):              # Candidates
        return count_of(name, v.labels)
    if hasattr(v, "rows"):
        return len(v.rows)
    if isinstance(v, list):
        return len(v)
    if isinstance(getattr(v, "fields", None), list):                   # I0Plan
        return len(v.fields)
    return None


# ── canvas items ─────────────────────────────────────────────
class StepItem(QGraphicsObject):
    def __init__(self, editor: "PipelineEditor", node: Node):
        super().__init__()
        self.editor, self.node = editor, node
        self.nt = registry.get(node.type)
        self.wires: list[WireItem] = []
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable
                      | QGraphicsItem.ItemSendsGeometryChanges)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip((self.nt.__doc__ or "").strip().split("\n")[0])

    def boundingRect(self) -> QRectF:
        return QRectF(-8, -4, W + 16, H + 8)

    def in_port(self) -> QPointF:
        return self.mapToScene(QPointF(0, H / 2))

    def out_port(self) -> QPointF:
        return self.mapToScene(QPointF(W, H / 2))

    def play_rect(self) -> QRectF:
        return QRectF(W - 26, H - 24, 18, 18)

    def out_rect(self) -> QRectF:
        return QRectF(W - 8, H / 2 - 8, 16, 16)

    def summary(self) -> list[str]:
        n = self.node
        if n.type == "import":
            k = len(self.editor.study.folders)
            return [tr("{n} folders", n=k) if k != 1 else tr("1 folder"), tr("{n} images", n=len(self.editor.images))]
        params = {**self.nt.params_schema, **n.params}
        if n.type == "objective":
            obj = self.editor.study.settings.objectives
            lines = [f"{k}: {r.get('min_d') or 0:g}–{r.get('max_d') or 0:g} µm" for k, r in obj.items()
                     if r.get("min_d") or r.get("max_d")]
            return lines[:2] or [tr("Size limits of the study")]
        lines = [f"{tr(PARAMS.get(k, k))}: {shown(n.type, k, v)}" for k, v in params.items()
                 if v not in ("", -1) or (n.type, k) in CHOICES][:2]
        if not lines and params:
            lines = [tr(STUDY)]
        return lines or [(self.nt.__doc__ or "").strip().split("\n")[0][:30]]

    def paint(self, p: QPainter, opt, widget=None) -> None:
        t = T()
        sel = self.isSelected()
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(t["accent_primary"] if sel else t["border"]), 2 if sel else 1))
        p.setBrush(QColor(t["panel_bg"]))
        p.drawRoundedRect(QRectF(0, 0, W, H), 10, 10)
        if not self.node.enabled:
            p.setOpacity(0.45)
        p.drawPixmap(10, 10, pixmap(STEPS.get(self.node.type, ("", "cell"))[1], t["accent_primary"], 18))
        f = QFont(p.font()); f.setPixelSize(13); f.setBold(True); p.setFont(f)
        p.setPen(QColor(t["fg"])); p.drawText(QRectF(34, 8, W - 40, 18), Qt.AlignVCenter, label(self.node.type))
        f.setBold(False); f.setPixelSize(10); f.setFamily("Menlo"); p.setFont(f)
        p.setPen(QColor(t["fg_muted"])); p.drawText(QRectF(34, 25, W - 40, 14), Qt.AlignVCenter, self.node.id)
        f.setFamily(QFont().family()); f.setPixelSize(11); p.setFont(f); p.setPen(QColor(t["fg_secondary"]))
        for k, line in enumerate(self.summary()):
            p.drawText(QRectF(10, 46 + 15 * k, W - 20, 14), Qt.AlignVCenter,
                       p.fontMetrics().elidedText(line, Qt.ElideRight, W - 20))
        p.setPen(QPen(QColor(t["border"]), 1)); p.drawLine(QPointF(0, H - 28), QPointF(W, H - 28))
        state = self.editor.status_text(self.node)
        dot = t["accent_positive"] if state[1] else t["fg_muted"]
        p.setPen(Qt.NoPen); p.setBrush(QColor(dot)); p.drawEllipse(QPointF(14, H - 14), 3.5, 3.5)
        p.setPen(QColor(t["fg"] if state[1] else t["fg_muted"])); p.drawText(QRectF(24, H - 24, W - 56, 20), Qt.AlignVCenter, state[0])
        if self.nt.preview:
            r = self.play_rect()
            p.setPen(QPen(QColor(t["border"]), 1)); p.setBrush(QColor(t["panel_bg"])); p.drawEllipse(r)
            tri = QPainterPath(); c = r.center()
            tri.moveTo(c.x() - 3, c.y() - 4.5); tri.lineTo(c.x() + 4.5, c.y()); tri.lineTo(c.x() - 3, c.y() + 4.5)
            p.setPen(Qt.NoPen); p.setBrush(QColor(t["fg_secondary"])); p.drawPath(tri)
        p.setOpacity(1)
        p.setPen(QPen(QColor(t["fg_muted"]), 1.5)); p.setBrush(QColor(t["panel_bg"]))
        if self.node.type != "import":
            p.drawEllipse(QPointF(0, H / 2), 4.5, 4.5)
        p.setBrush(QColor(t["fg_muted"])); p.drawEllipse(QPointF(W, H / 2), 4.5, 4.5)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.LeftButton and self.nt.preview and self.play_rect().contains(e.pos()):
            self.editor.select(self.node.id); self.editor.preview(); return
        if e.button() == Qt.LeftButton and self.out_rect().contains(e.pos()):
            self.editor.add_menu(self.node, e.screenPos()); return
        super().mousePressEvent(e)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.node.pos = [round(self.pos().x()), round(self.pos().y())]
            for w in self.wires:
                w.refresh()
        elif change == QGraphicsItem.ItemSelectedHasChanged and value:
            self.editor.select(self.node.id, from_scene=True)
        return super().itemChange(change, value)


class WireItem(QGraphicsPathItem):
    def __init__(self, editor: "PipelineEditor", a: StepItem, b: StepItem):
        super().__init__()
        self.editor, self.a, self.b = editor, a, b
        a.wires.append(self); b.wires.append(self)
        self.setZValue(-1)
        self.refresh()

    def refresh(self) -> None:
        s, e = self.a.out_port(), self.b.in_port()
        path = QPainterPath(s)
        if e.x() - s.x() >= 40:              # forward: a soft curve
            dx = (e.x() - s.x()) / 2
            path.cubicTo(s + QPointF(dx, 0), e - QPointF(dx, 0), e)
        else:                                # back into the next band: around, as in the mockup
            mid = (e.y() - H / 2 - (ROW - H) / 2 if e.y() > s.y() + H      # in the gap above the target's band
                   else (s.y() + e.y()) / 2)
            for pt in ((s.x() + 20, s.y()), (s.x() + 20, mid), (e.x() - 20, mid), (e.x() - 20, e.y()), (e.x(), e.y())):
                path.lineTo(QPointF(*pt))
        self.setPath(path)

    def boundingRect(self) -> QRectF:
        return super().boundingRect().adjusted(-60, -16, 60, 16)

    def paint(self, p: QPainter, opt, widget=None) -> None:
        t = T()
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(t["fg_muted"]), 1.5)); p.setBrush(Qt.NoBrush); p.drawPath(self.path())
        e = self.path().pointAtPercent(1.0)
        arrow = QPainterPath(e); arrow.lineTo(e + QPointF(-8, -4.5)); arrow.lineTo(e + QPointF(-8, 4.5)); arrow.closeSubpath()
        p.setPen(Qt.NoPen); p.setBrush(QColor(t["fg_muted"])); p.drawPath(arrow)
        text = self.editor.wire_text(self.a.node)
        if text:
            f = QFont(p.font()); f.setPixelSize(11); f.setBold(True); p.setFont(f)
            w = p.fontMetrics().horizontalAdvance(text) + 18
            c = self.path().pointAtPercent(0.5)
            r = QRectF(c.x() - w / 2, c.y() - 11, w, 22)
            p.setPen(QPen(QColor(t["border"]), 1)); p.setBrush(QColor(t["panel_bg"])); p.drawRoundedRect(r, 11, 11)
            p.setPen(QColor(t["fg"])); p.drawText(r, Qt.AlignCenter, text)


class Canvas(QGraphicsView):
    def __init__(self, scene, editor):
        super().__init__(scene)
        self.editor = editor
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def fit(self) -> None:
        """Whole workflow in view, never larger than 100 %."""
        steps = [it.sceneBoundingRect() for it in self.scene().items() if isinstance(it, StepItem)]
        if not steps:
            return
        r = steps[0]
        for x in steps[1:]:
            r = r.united(x)
        r = r.adjusted(-40, -40, 40, 40)
        self.resetTransform()
        self.fitInView(r, Qt.KeepAspectRatio)
        if self.transform().m11() > 1:
            self.resetTransform(); self.centerOn(r.center())

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self.fit()

    def drawBackground(self, p: QPainter, rect: QRectF) -> None:
        t = T()
        p.fillRect(rect, QColor(t["canvas_bg"]))
        p.setPen(QPen(QColor(t["border"]), 1.6))
        step = 20
        x0, y0 = int(rect.left()) // step * step, int(rect.top()) // step * step
        for x in range(x0, int(rect.right()) + step, step):
            for y in range(y0, int(rect.bottom()) + step, step):
                p.drawPoint(x, y)

    def wheelEvent(self, e) -> None:
        k = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.scale(k, k)

    def keyPressEvent(self, e) -> None:
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.editor.delete_selected(); return
        super().keyPressEvent(e)


class _Signals(QObject):
    progress = Signal(float, str)


def count_changes(a: dict, b: dict) -> int:
    """How many things differ between two snapshots ({"study": …, "pipeline": …}): changed
    settings, steps added, removed or changed (moving a step on the canvas is no change), wires."""
    sa, sb = a["study"], b["study"]
    n = sum(sa.get(k) != sb.get(k) for k in set(sa) | set(sb) if k not in ("settings", "pipeline"))
    xa, xb = sa.get("settings", {}), sb.get("settings", {})
    n += sum(xa.get(k) != xb.get(k) for k in set(xa) | set(xb) if k != "cellpose")
    ca, cb = xa.get("cellpose", {}), xb.get("cellpose", {})
    n += sum(ca.get(k) != cb.get(k) for k in set(ca) | set(cb))
    strip = lambda p: {d["id"]: {k: v for k, v in d.items() if k != "pos"} for d in p.get("nodes", [])}
    na, nb = strip(a["pipeline"]), strip(b["pipeline"])
    n += sum(na.get(k) != nb.get(k) for k in set(na) | set(nb))
    n += sorted(map(tuple, a["pipeline"].get("edges", []))) != sorted(map(tuple, b["pipeline"].get("edges", [])))
    return int(n)


# ── the window ───────────────────────────────────────────────
class PipelineEditor(QDialog):
    """Edits a copy of the study's workflow; Done writes it back (`self.saved` = True).

    panel=True (spec 002, E2/E8): it sits in the main window's Workflow panel. Changes are a
    draft with Apply/Discard; `applied` carries the saved Study, `rescue` is a file the draft is
    kept in until it is applied or discarded, so a crash loses nothing."""

    applied = Signal(object)
    discarded = Signal()

    def __init__(self, parent, study, images: list, panel: bool = False, rescue=None):
        super().__init__(parent)
        self.panel, self.rescue = panel, rescue
        if panel:
            self.setWindowFlags(Qt.Widget)
        self.study, self.images = study, images
        self.pipe = Pipeline.from_dict(study.pipeline)
        self.saved = False
        self.saved_study = None           # the Study written by Done (settings pages + workflow), for the app
        # One hidden settings dialog keeps the state of the pages that moved here (images, objective, I₀, measure).
        from .studies import StudySettings
        self.holder = QWidget()           # parks the pages while no inspector shows them
        self.cfg = StudySettings(self, study, embedded=True)
        self.pages = {k: self._take_page(k) for k in STEP_PAGE.values()}
        self._mirror_edge_margin()
        self.sel: str | None = None
        self.counts: dict = {}            # step id -> (n, noun) from the last preview
        self.ran: set = set()             # steps the previews ran (for those without a count)
        self.cache: dict = {}
        self._job = None; self._cancel = False
        self.sig = _Signals(); self.sig.progress.connect(self._progress)
        self.setWindowTitle(tr("Study setup"))
        self.resize(1440, 900)
        self.root = QVBoxLayout(self); self.root.setContentsMargins(0, 0, 0, 0); self.root.setSpacing(0)
        self.body: QWidget | None = None
        self._build()
        self.base = self.snapshot()         # what the study holds now; the draft is the difference
        self.n_changes = 0
        if panel:
            # shortcut: polls the draft once a second instead of hooking every field, fine for one form
            self._poll = QTimer(self, interval=1000, timeout=self._update_draft); self._poll.start()

    # ── draft (panel mode) ──
    def snapshot(self) -> dict:
        return {"study": self.cfg._work().to_dict(), "pipeline": self.pipe.to_dict()}

    def load_draft(self, snap: dict) -> None:
        """Puts a rescued draft into the editor (the study stays as it is until Apply)."""
        from .studies import StudySettings
        from ..study import Study
        orig = self.cfg.orig
        draft = Study.from_dict(snap["study"], self.study.file)
        self.cfg.deleteLater(); self.cfg = StudySettings(self, draft, embedded=True); self.cfg.orig = orig
        self.pages = {k: self._take_page(k) for k in STEP_PAGE.values()}
        self.pipe = Pipeline.from_dict(snap["pipeline"])
        self.sel = None; self.counts.clear(); self.cache.clear()
        self._build(); self._update_draft()

    def _update_draft(self) -> None:
        snap = self.snapshot()
        n = count_changes(self.base, snap)
        if self.rescue is not None:
            if n:
                self.rescue.write_text(json.dumps({"study_file": self.study.file, "snapshot": snap}), "utf-8")
            elif self.rescue.exists():
                self.rescue.unlink()
        self.n_changes = n
        if hasattr(self, "draft_label"):
            self.draft_label.setText(tr("1 change not applied") if n == 1 else tr("{n} changes not applied", n=n))
            for w in (self.draft_label, self.b_discard, self.b_apply):
                w.setVisible(bool(n))

    def discard(self) -> None:
        if self.rescue is not None and self.rescue.exists():
            self.rescue.unlink()
        self.discarded.emit()

    def apply(self) -> bool:
        w = self._commit()
        if w is None:
            return False
        if self.rescue is not None and self.rescue.exists():
            self.rescue.unlink()
        self.applied.emit(w)
        return True

    def event(self, e) -> bool:
        # In the main window, plain keys (Delete, arrows, letters) belong to the field or canvas
        # with focus, not to the review shortcuts of the Image panel.
        if self.panel and e.type() == QEvent.ShortcutOverride and not (
                e.modifiers() & (Qt.ControlModifier | Qt.MetaModifier)):
            e.accept(); return True
        return super().event(e)

    def shutdown(self) -> None:
        if hasattr(self, "_poll"):
            self._poll.stop()
        self._cancel = True
        if self._job is not None:
            self._job.wait(10000)

    def _take_page(self, key: str) -> QWidget:
        w = self.cfg.stack.widget(self.cfg._pages[key]).takeWidget()
        w.setParent(self.holder); return w

    def _rescue_pages(self) -> None:
        for w in self.pages.values():     # a deleted inspector would take them along
            w.setParent(self.holder)

    def _mirror_edge_margin(self) -> None:
        """The study setting is the single source: the Review step shows it instead of "Study"."""
        for n in self.pipe.nodes:
            if n.type == "review" and n.params.get("edge_margin", -1) < 0:
                n.params["edge_margin"] = int(self.study.settings.edge_margin)

    # ── building (again after a language switch) ──
    def _build(self) -> None:
        self._rescue_pages()
        if self.panel:                    # one column in the narrow step inspector: labels above fields
            for page in self.pages.values():
                for form in page.findChildren(QFormLayout):
                    form.setRowWrapPolicy(QFormLayout.WrapAllRows)
                for lab in page.findChildren(QLabel):
                    if lab.objectName() != "sampleImage":
                        lab.setWordWrap(True)
                for c in page.findChildren(QComboBox):
                    c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                    c.setMinimumContentsLength(10)
        if self.body is not None:
            self.body.setParent(None); self.body.deleteLater()
        self.body = QWidget(); self.root.addWidget(self.body)
        v = QVBoxLayout(self.body); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
        v.addWidget(self._top())
        mid = QHBoxLayout(); mid.setSpacing(0)
        left = QVBoxLayout(); left.setSpacing(0)
        left.addWidget(self._chips())
        self.scene = QGraphicsScene(self)
        self.view = Canvas(self.scene, self)
        left.addWidget(self.view, 1)
        left.addWidget(self._dock())
        self.inspector = QScrollArea(); self.inspector.setWidgetResizable(True)
        self.inspector.setFrameShape(QFrame.NoFrame); self.inspector.setObjectName("sidebar")
        if self.panel:                    # the step inspector can be dragged wider (E7: one column)
            from PySide6.QtWidgets import QSplitter
            lw = QWidget(); lw.setLayout(left)
            self.split = QSplitter(Qt.Horizontal, childrenCollapsible=False)
            self.split.addWidget(lw); self.split.addWidget(self.inspector)
            self.split.setStretchFactor(0, 1); self.split.setStretchFactor(1, 0)
            self.inspector.setMinimumWidth(300)
            self.split.setSizes([10_000, getattr(self, "insp_width", 360)])
            self.split.splitterMoved.connect(lambda *_: setattr(self, "insp_width", self.inspector.width()))
            mid.addWidget(self.split, 1)
        else:
            mid.addLayout(left, 1)
            self.inspector.setFixedWidth(340)
            mid.addWidget(self.inspector)
        v.addLayout(mid, 1)
        self._draw()
        self._inspect()

    def _top(self) -> QWidget:
        bar = QFrame(objectName="toolbar"); h = QHBoxLayout(bar); h.setContentsMargins(16, 10, 16, 10); h.setSpacing(12)
        hint = QLabel(tr("Steps preview on one sample image. Processing happens in the review window."),
                      objectName="caption", wordWrap=self.panel)
        if not self.panel:
            name = QLabel(self.study.name); f = name.font(); f.setBold(True); f.setPointSize(f.pointSize() + 2)
            name.setFont(f); h.addWidget(name)
            title = QLabel(tr("Study setup")); title.setFont(f)
            h.addSpacing(24); h.addWidget(title)
        h.addWidget(hint); h.addStretch(1)
        self.error = QLabel("", objectName="banner"); h.addWidget(self.error)
        seg = QFrame(objectName="segment"); sh = QHBoxLayout(seg); sh.setContentsMargins(3, 3, 3, 3); sh.setSpacing(2)
        for code in LANGUAGES:
            b = QPushButton(code.upper()); b.setCheckable(True); b.setChecked(code == language())
            b.setToolTip(LANGUAGES[code]); b.clicked.connect(lambda _=False, c=code: self._language(c))
            sh.addWidget(b)
        h.addWidget(seg)
        if self.panel:
            self.draft_label = QLabel("", objectName="draftNote")
            self.b_discard = QPushButton(tr("Discard")); self.b_discard.clicked.connect(self.discard)
            self.b_apply = QPushButton(tr("Apply")); self.b_apply.setProperty("class", "primary")
            self.b_apply.clicked.connect(self.apply)
            for w in (self.draft_label, self.b_discard, self.b_apply):
                h.addWidget(w); w.setVisible(False)          # _update_draft shows them
            return bar
        done = QPushButton(tr("Done")); done.setProperty("class", "primary"); done.setDefault(True)
        done.clicked.connect(self._done)
        h.addWidget(done)
        return bar

    def _chips(self) -> QWidget:
        row = QFrame(); h = QHBoxLayout(row); h.setContentsMargins(16, 10, 16, 6); h.setSpacing(8)
        h.addWidget(QLabel(tr("Start from"), objectName="caption"))
        for key, text in TEMPLATE_NAMES.items():
            b = QPushButton(tr(text)); b.setProperty("class", "chip"); b.setCheckable(True)
            b.setMinimumWidth(b.fontMetrics().horizontalAdvance(tr(text)) + 40)    # bold when checked
            b.setChecked(self.pipe.template == key); b.clicked.connect(lambda _=False, k=key: self._template(k))
            h.addWidget(b)
        h.addStretch(1)
        return row

    def _dock(self) -> QWidget:
        d = QFrame(objectName="paneHead"); d.setFixedHeight(230)
        h = QHBoxLayout(d); h.setContentsMargins(16, 10, 16, 10); h.setSpacing(10 if self.panel else 16)
        col = QVBoxLayout(); col.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(QLabel(tr("Sample")))
        self.sample = QComboBox()
        for info in self.images:
            self.sample.addItem(info.path.name, info)
        self.sample.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.sample.setMinimumContentsLength(14)
        self.sample.currentIndexChanged.connect(lambda _: (self.cache.clear(), self.counts.clear(), self.ran.clear(),
                                                            self._refresh()))
        top.addWidget(self.sample, 1)
        col.addLayout(top)
        self.b_preview = QPushButton(tr("Preview on sample image") + "   ⌘↵"); self.b_preview.setProperty("class", "primary")
        self.b_preview.clicked.connect(self.preview); self.b_preview.setShortcut("Ctrl+Return")
        col.addWidget(self.b_preview)
        prow = QHBoxLayout()
        self.bar = QProgressBar(); self.bar.setRange(0, 100); self.bar.setTextVisible(False); self.bar.setFixedHeight(6)
        self.b_cancel = QPushButton(tr("Cancel")); self.b_cancel.clicked.connect(self._cancel_preview)
        prow.addWidget(self.bar, 1); prow.addWidget(self.b_cancel)
        col.addLayout(prow)
        self.status = QLabel("", objectName="caption"); self.status.setWordWrap(True)
        col.addWidget(self.status); col.addStretch(1)
        h.addLayout(col, 1)
        self.out_img = QLabel(); self.out_img.setFixedSize(*((160, 110) if self.panel else (300, 200)))
        self.out_img.setAlignment(Qt.AlignCenter)
        self.out_img.setObjectName("sampleImage")
        h.addWidget(self.out_img)
        self.out_text = QLabel(""); self.out_text.setWordWrap(True); self.out_text.setAlignment(Qt.AlignTop)
        h.addWidget(self.out_text, 1)
        self._running(False)
        return d

    # ── canvas ──
    def _layout_missing(self) -> None:
        """Steps without a position go into columns by their depth in the graph."""
        depth: dict = {}
        for n in self.pipe.order():
            depth[n.id] = max([depth[p] + 1 for p in self.pipe.parents(n.id)] or [0])
        width = {}                                   # steps per depth
        for d in depth.values():
            width[d] = width.get(d, 0) + 1
        bands = max(depth.values(), default=0) // PER_ROW + 1
        lanes = [max(width.get(d, 0) for d in range(b * PER_ROW, (b + 1) * PER_ROW)) for b in range(bands)]
        rows: dict = {}
        for n in self.pipe.order():
            d = depth[n.id]; r = rows.get(d, 0); rows[d] = r + 1
            if n.pos is None:                # wrap long chains into the next band, like the mockup;
                band, col = divmod(d, PER_ROW)   # parallel steps fan out around the main line
                top = sum(lanes[:band]) * ROW + (lanes[band] - width[d]) * ROW / 2
                n.pos = [40 + col * COL, round(40 + top + r * ROW)]

    def _draw(self) -> None:
        self.scene.clear()
        try:
            self._layout_missing()
        except PipelineError:
            pass
        self.items: dict[str, StepItem] = {}
        for n in self.pipe.nodes:
            it = StepItem(self, n); it.setPos(*(n.pos or [40, 40]))
            self.scene.addItem(it); self.items[n.id] = it
        for a, b in self.pipe.edges:
            if a in self.items and b in self.items:
                self.scene.addItem(WireItem(self, self.items[a], self.items[b]))
        if self.sel in self.items:
            self.items[self.sel].setSelected(True)
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-400, -300, 600, 400))
        self.view.fit()
        self._validate()

    def _refresh(self) -> None:
        self.scene.update(); self._validate()

    def _validate(self) -> bool:
        try:
            self.pipe.validate()
        except PipelineError as e:
            self.error.setText(str(e)); return False
        self.error.setText(""); return True

    def status_text(self, n: Node) -> tuple[str, bool]:
        if n.type == "import":
            return tr("{n} images", n=len(self.images)), True
        if n.id in self.counts:
            k, noun = self.counts[n.id]
            return tr(noun, n=k), True
        if n.id in self.ran:
            return tr("Previewed"), True
        return (tr("Not previewed") if registry.get(n.type).preview else tr("Updates at once")), False

    def wire_text(self, n: Node) -> str:
        if n.type == "import":
            return tr("{n} images", n=len(self.images))
        if n.id in self.counts:
            k, noun = self.counts[n.id]
            return tr(noun, n=k)
        return ""

    # ── selection and inspector ──
    def select(self, nid: str | None, from_scene: bool = False) -> None:
        self.sel = nid
        if not from_scene and nid in self.items:
            self.scene.clearSelection(); self.items[nid].setSelected(True)
        self._inspect()

    def _inspect(self) -> None:
        self._rescue_pages()
        old = self.inspector.takeWidget()
        if old is not None:
            old.deleteLater()
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(18, 18, 18, 18); v.setSpacing(10)
        n = next((x for x in self.pipe.nodes if x.id == self.sel), None)
        if n is None:
            v.addWidget(QLabel(tr("Select a step to set it up. The + on a step's output adds a step or a branch."),
                               wordWrap=True))
            v.addStretch(1)
            if not self.panel:
                self.inspector.setFixedWidth(340)
            self.inspector.setWidget(w); self.b_preview.setEnabled(False); return
        nt = registry.get(n.type)
        t = QLabel(label(n.type)); f = t.font(); f.setBold(True); f.setPointSize(f.pointSize() + 3); t.setFont(f)
        v.addWidget(t)
        v.addWidget(QLabel(" ".join((nt.__doc__ or "").split()), objectName="caption", wordWrap=True))
        if n.type != "import":
            on = QCheckBox(tr("Step is on")); on.setChecked(n.enabled)
            on.toggled.connect(lambda val: (setattr(n, "enabled", val), self._changed()))
            v.addWidget(on)
        page = self.pages.get(STEP_PAGE.get(n.type, ""))
        # the embedded study page sets these values; the step's own copies only if already changed
        params = {} if page is not None and not n.params else nt.params_schema
        form = QFormLayout(); form.setSpacing(8); form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        for key, default in params.items():
            val = n.params.get(key, default)
            choices = CHOICES.get((n.type, key))
            if choices:
                wdg = QComboBox()
                for stored, text in choices.items():
                    wdg.addItem(tr(text), stored)
                wdg.setCurrentIndex(max(0, wdg.findData(val)))
                wdg.currentIndexChanged.connect(lambda _i, k=key, b=wdg: self._param(n, k, b.currentData()))
            elif isinstance(default, bool):
                wdg = QCheckBox(); wdg.setChecked(bool(val))
                wdg.toggled.connect(lambda x, k=key: self._param(n, k, bool(x)))
            elif isinstance(default, int):
                wdg = QSpinBox(); wdg.setRange(-1 if default == -1 else -100000, 100000)
                if default == -1:
                    wdg.setSpecialValueText(tr(STUDY))
                wdg.setValue(int(val))
                wdg.valueChanged.connect(lambda x, k=key: self._param(n, k, int(x)))
            elif isinstance(default, float):
                wdg = QDoubleSpinBox(); wdg.setDecimals(3); wdg.setRange(-1e6, 1e6); wdg.setValue(float(val))
                wdg.valueChanged.connect(lambda x, k=key: self._param(n, k, float(x)))
            else:
                wdg = QLineEdit(str(val))
                wdg.editingFinished.connect(lambda k=key, e=wdg: self._param(n, k, e.text()))
            form.addRow(tr(PARAMS.get(key, key)), wdg)
        if params:
            v.addLayout(form)
        if page is not None:              # this step's settings, moved here from the Settings window
            v.addWidget(page); page.show()
        if not self.panel:                # in the Workflow panel the user sets its width (splitter)
            self.inspector.setFixedWidth((880 if n.type == "objective" else 720) if page is not None else 340)
        v.addWidget(QLabel(f"<b>{tr('Takes')}</b>  " + (", ".join(nt.inputs + tuple(f'{o}?' for o in nt.optional)) or "–"),
                           wordWrap=True))
        v.addWidget(QLabel(f"<b>{tr('Gives')}</b>  " + ", ".join(nt.outputs), wordWrap=True))
        if n.type != "import":
            rm = QPushButton(tr("Remove step")); rm.clicked.connect(self.delete_selected)
            v.addWidget(rm)
        v.addStretch(1)
        self.inspector.setWidget(w)
        self.b_preview.setEnabled(nt.preview and self._job is None)

    def _param(self, n: Node, key: str, val) -> None:
        n.params[key] = val; self._changed()

    def _changed(self) -> None:
        down = self._downstream(self.sel)
        self.counts = {k: v for k, v in self.counts.items() if k not in down}
        self.ran -= down
        self._refresh()

    def _downstream(self, nid: str | None) -> set:
        return {n.id for n in self.pipe.nodes if nid in self.pipe.ancestors(n.id)} | ({nid} if nid else set())

    # ── adding, removing ──
    def add_menu(self, src: Node, screen_pos) -> None:
        menu = QMenu(self)
        box = QWidget(); v = QVBoxLayout(box); v.setContentsMargins(8, 8, 8, 8)
        search = QLineEdit(); search.setPlaceholderText(tr("Search steps"))
        lst = QListWidget(); lst.setFixedSize(260, 220)
        types = sorted(t for t in registry.NODE_TYPES if t != "import" and t not in HIDDEN and not t.startswith("t_"))
        def fill(text=""):
            lst.clear()
            for t in types:
                if text.lower() in (label(t) + t).lower():
                    lst.addItem(label(t)); lst.item(lst.count() - 1).setData(Qt.UserRole, t)
            if lst.count():
                lst.setCurrentRow(0)
        fill()
        search.textChanged.connect(fill)
        def pick(*_):
            it = lst.currentItem()
            if it is not None:
                menu.close(); self.add_step(src, it.data(Qt.UserRole))
        search.returnPressed.connect(pick); lst.itemActivated.connect(pick)
        v.addWidget(QLabel(tr("Add a step"), objectName="caption")); v.addWidget(search); v.addWidget(lst)
        act = QWidgetAction(menu); act.setDefaultWidget(box); menu.addAction(act)
        search.setFocus()
        menu.exec(screen_pos)

    def add_step(self, src: Node, type_: str) -> None:
        ids = {n.id for n in self.pipe.nodes}
        nid, k = type_, 2
        while nid in ids:
            nid = f"{type_}_{k}"; k += 1
        kids = [b for a, b in self.pipe.edges if a == src.id]
        x, y = src.pos or [40, 40]
        node = Node(nid, type_, pos=[x + COL, y + ROW * len(kids)])
        self.pipe.nodes.append(node); self.pipe.edges.append([src.id, nid])
        self.sel = nid
        self._draw(); self._inspect()

    def delete_selected(self) -> None:
        n = next((x for x in self.pipe.nodes if x.id == self.sel), None)
        if n is None or n.type == "import":
            return
        ins = self.pipe.parents(n.id); outs = [b for a, b in self.pipe.edges if a == n.id]
        self.pipe.edges = [e for e in self.pipe.edges if n.id not in e] + [[a, b] for a in ins for b in outs]
        self.pipe.nodes.remove(n); self.counts.pop(n.id, None)
        self.sel = None
        self._draw(); self._inspect()

    def _template(self, key: str) -> None:
        if self.pipe.template == key:
            return
        if QMessageBox.question(self, tr("Start from"), tr("Replace the steps with this template?")) != QMessageBox.Yes:
            self._build(); return
        self.pipe = template(key); self._mirror_edge_margin(); self.sel = None; self.counts.clear(); self.cache.clear()
        self._build()

    def _language(self, code: str) -> None:
        set_language(code)
        self.setWindowTitle(tr("Study setup"))
        from .studies import StudySettings
        edited, orig = self.cfg._work(), self.cfg.orig      # the pages are built with tr(): build them again
        self.cfg.deleteLater(); self.cfg = StudySettings(self, edited, embedded=True); self.cfg.orig = orig
        self.cfg._form_changed()
        self.pages = {k: self._take_page(k) for k in STEP_PAGE.values()}
        self._build()

    # ── preview on one sample image ──
    def _running(self, on: bool) -> None:
        self.bar.setVisible(on); self.b_cancel.setVisible(on)

    def preview(self) -> None:
        if self._job is not None or self.sel is None or not self._validate() or self.sample.currentData() is None:
            return
        from ..pipeline.runner import source_key
        from ..state import Review
        from .review_mode import Job
        info, s, upto, pipe = self.sample.currentData(), self.cfg._work().settings, self.sel, Pipeline.from_dict(self.pipe.to_dict())
        self._cancel = False
        ctx = Context({"source": info, "settings": s, "review": Review.load(info.folder, info.path)},
                      progress=lambda f, text: self.sig.progress.emit(f, text), cancelled=lambda: self._cancel)
        self._job = Job(lambda: run(pipe, ctx, self.cache, source_key(info.path, s), upto=upto), self)
        self._job.done.connect(lambda res, err: self._preview_done(res, err, upto))
        self._running(True); self.bar.setValue(0); self.b_preview.setEnabled(False)
        self.status.setText(tr("Preview running on {name}", name=info.path.name))
        self._job.start()

    def _progress(self, f: float, text: str) -> None:
        self.bar.setValue(int(100 * f))
        if text:
            self.status.setText(tr("Preview {p} %, step {step}", p=int(100 * f), step=text))

    def _cancel_preview(self) -> None:
        self._cancel = True

    def _preview_done(self, ctx, err: str, upto: str) -> None:
        self._job = None; self._running(False); self._inspect()
        if err:
            self.status.setText(tr("Stopped.") if "Cancelled" in err else err)
            return
        for nid, outs in self._outputs(ctx).items():
            self.ran.add(nid)
            for name, v in outs.items():
                k = count_of(name, v)
                if k is not None and name in NOUNS:
                    self.counts[nid] = (k, NOUNS[name])
        self.status.setText(tr("Preview done."))
        self._show_output(ctx, upto)
        self.scene.update()

    @staticmethod
    def _outputs(ctx) -> dict:
        out: dict = {}
        for name, pairs in ctx.branches.items():
            for nid, v in pairs:
                out.setdefault(nid, {})[name] = v
        return out

    def _show_output(self, ctx, nid: str) -> None:
        outs = self._outputs(ctx).get(nid, {})
        img = ctx.get("image_display")
        if img is None:
            img = ctx.get("image_original")
        arrs = [getattr(v, "labels", v) for v in outs.values()]           # Proposal, Candidates: .labels
        lab = next((v for v in arrs if isinstance(v, np.ndarray) and v.ndim == 2 and v.dtype.kind in "iu"), None)
        plan = outs.get("i0")
        if img is not None:
            rgb = np.ascontiguousarray(img[..., :3] if img.ndim == 3 else np.repeat(img[..., None], 3, -1)).astype(np.uint8)
            if lab is not None and lab.shape == rgb.shape[:2]:
                from scipy.ndimage import binary_dilation
                from skimage.segmentation import find_boundaries
                c = QColor(T()["accent_primary"])
                k = max(1, rgb.shape[1] // 300)          # about one pixel wide in the small preview
                edge = binary_dilation(find_boundaries(lab, mode="inner"), iterations=k)
                rgb = rgb.copy(); rgb[edge] = (c.red(), c.green(), c.blue())
            if plan is not None:                    # I₀ fields as squares, a little thicker than their size
                c = QColor(T()["accent_positive"]); rgb = rgb.copy()
                k = max(1, rgb.shape[1] // 300); r = max(plan.size // 2 + 1, 4 * k)
                for x, y in plan.fields:
                    x0, x1, y0, y1 = int(x) - r - k, int(x) + r + k, int(y) - r - k, int(y) + r + k
                    box = rgb[max(y0, 0):y1, max(x0, 0):x1]
                    inner = box[k:-k or None, k:-k or None].copy()
                    box[:] = (c.red(), c.green(), c.blue()); box[k:-k or None, k:-k or None] = inner
            h, w = rgb.shape[:2]
            q = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
            self.out_img.setPixmap(QPixmap.fromImage(q).scaled(self.out_img.size(), Qt.KeepAspectRatio,
                                                               Qt.SmoothTransformation))
        lines = [f"<b>{label(next(n.type for n in self.pipe.nodes if n.id == nid))}</b>"]
        for name, v in outs.items():
            k = count_of(name, v)
            if k is not None and name in NOUNS:
                lines.append(tr(NOUNS[name], n=k))
        self.out_text.setText("<br>".join(lines))

    # ── done ──
    def _done(self) -> None:
        w = self._commit()
        if w is not None:
            self.accept()

    def _commit(self):
        """Checks and saves the study with this workflow; the saved Study, or None if it was not saved."""
        if not self._validate():
            QMessageBox.warning(self, tr("Study setup"), self.error.text()); return None
        cfg = self.cfg
        if not cfg.e_name.text().strip():
            QMessageBox.information(self, tr("Study setup"), tr("Give the study a name.")); return None
        if not cfg.f_list.count():
            QMessageBox.information(self, tr("Study setup"), tr("Add at least one image folder.")); return None
        if any(c.startswith("cellpose.") for c in cfg._changes()) and QMessageBox.question(
                self, tr("Study setup"), tr("The segmentation settings changed – run File › Segmentation … "
                                            "afterwards. Save?")) != QMessageBox.Yes:
            return None
        self._cancel = True
        w = cfg._work()
        w.pipeline = self.pipe.to_dict()
        rv = next((n for n in self.pipe.nodes if n.type == "review"), None)
        if rv is not None and rv.params.get("edge_margin", -1) >= 0:
            w.settings.edge_margin = int(rv.params["edge_margin"])
        w.save()
        self.saved_study, self.saved = w, True
        return w

    def closeEvent(self, e) -> None:
        self._cancel = True
        if self._job is not None:
            self._job.wait(10000)
        super().closeEvent(e)
