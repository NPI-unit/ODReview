"""Main window: images of a study, image view, cell panel.

Flow: pick or create a study → Cellpose runs in the background (the image on
screen first) → go through the images with ←/→, check each cell's contour and
I₀ fields, discard or draw cells → Export writes the study's tables.
"""

from __future__ import annotations

import copy
import datetime
import gc
import json
import sys
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEvent, QThread, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox,
    QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMenu, QMessageBox,
    QProgressBar, QProgressDialog, QPushButton, QScrollArea, QSizePolicy, QSplitter, QStackedWidget, QTableWidget,
    QTableWidgetItem, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .. import __version__
from ..analysis import IMAGE_KEY, STATUS_KEPT, ImageResult, analyze
from ..review import decisions as dc
from ..review import pale
from ..review import queue as rq
from ..segment import (
    METHOD_CELLPOSE, METHOD_HYBRID, METHOD_THRESHOLD, cached_cellpose, cached_contrast, cached_pale, has_cellpose_cache, image_pixel_size, is_stale,
    polygon_mask,
)
from ..objects import CLASSIFICATION_OF, OWNER, QUALITY_OF
from ..state import I0_PER_IMAGE, MANUAL_ID_BASE, Review, app_support_dir, load_image, move_image
from ..study import (
    LEVEL_OBJECTIVE, META_ROLES, ROLE_CELLTYPE, ROLE_LABELS, ROLE_MARKER, ROLE_PROBAND, TARGET_NUCLEUS, ImageInfo, Study, image_class, is_counted, pale_round, save_progress,
    level_value, list_studies, proband_progress,
)
from .batch import mag_order
from .cellpanel import CellPanel, Fold, chip, edit_note, state_of
from .style import T, apply_look
from .studies import StudyPicker, _clear_layout
from .review_mode import DecisionPill, NucleusCard, OnResize, StepBar, ToolRail, fit_head, zooms
from .view import LEGEND, TOOL_DRAW, TOOL_NOTE, TOOL_SELECT, ImageView, legend_icon
from .docking import CENTER, LEFT, RIGHT, Panels
from .palette import reveal
from ..i18n import tr
from .worker import CellposeWorker
from .. import sidebar_model as sb
from ..pipeline import stations as stn
from .sidebar import PROGRESS as sb_PROGRESS

METHOD_LABELS = {METHOD_HYBRID: "Hybrid (Cellpose + OD edge)",
                 METHOD_CELLPOSE: "Model contour only",
                 METHOD_THRESHOLD: "OD threshold only (backup)"}
VIEWS = (("rgb", "Original"), ("contrast", "Enhanced contrast"), ("gray", "Grey OD"), ("dab", "DAB channel"))
OD_DISPLAY_MAX = 0.4          # fixed scale so images stay comparable

COLUMNS = [("cell", "#"), ("status", "Status"), ("od", "OD"), ("i0", "I₀"),
           ("area_px", "Area"), ("note", "")]

ST_WAIT, ST_RUN, ST_SEG, ST_DONE, ST_ERR = "○", "◐", "●", "✔", "✕"
LIST_FILTERS = {"all": "All", "open": "Open", "warn": "⚠ I₀", "confirmed": "✔ Confirmed",
                "discarded": "Discarded", "marked": "Knee"}
FILTERS = {"all": "All images", "open": "Open only", "hidden": "Hidden", "unsegmented": "○ Not segmented", "in_progress": "● In progress",
           "finished": "✔ Finished", "with_notes": "❝ With notes", "outdated": "⟲ Outdated"}
OUTDATED_HINT = "Made with an older workflow: decisions kept, contours may differ."
OLDER_SEG_HINT = "Shows the older segmentation: the study's model list has changed."
ALL_MARKERS = ""
SETS = ("adapt", "test")                  # reference study: tuning part, untouched test part
SET_LEVEL = "_set"
SOURCES = {"dab": "today's segmentation", "instanseg_rgb": "InstanSeg on the original",
           "nuclei": "Cellpose nuclei", "instanseg": "InstanSeg on the enhanced image"}


def _app_file() -> Path:
    return app_support_dir() / "app.json"


def _remember(**kw) -> None:
    try:
        d = json.loads(_app_file().read_text("utf-8"))
    except (OSError, ValueError):
        d = {}
    d.update(kw)
    try:
        _app_file().write_text(json.dumps(d), "utf-8")
    except OSError:
        pass


def _recall(key: str):
    try:
        return json.loads(_app_file().read_text("utf-8")).get(key)
    except (OSError, ValueError):
        return None


def sidebar_local(study) -> dict:
    """This Mac's sidebar for the study: grouping, filter, shown, collapsed (spec 003 T016)."""
    old = _recall("sidebar_filter")
    stored = (_recall("sidebar") or {}).get(study.file or "")
    hidden = list(study.hidden_levels)
    if stored is None or "group_by" not in stored:      # first seed: skip levels no image fills
        from ..study import level_value
        imgs = study.images()
        hidden += [lv for lv in study.level_order if not any(level_value(study, i, lv) for i in imgs)]
    return sb.local_view(stored, study.level_order, hidden, old if old in FILTERS else "all")


def set_sidebar_local(study, **kw) -> None:
    allv = _recall("sidebar") or {}
    allv[study.file or ""] = {**sidebar_local(study), **kw}
    _remember(sidebar=allv)


class SortItem(QTableWidgetItem):
    """Table cell that sorts by its key (numbers as numbers), not by its text."""
    def __lt__(self, other):
        a, b = self.data(Qt.UserRole + 1), other.data(Qt.UserRole + 1)
        try:
            return a < b
        except TypeError:
            return str(a) < str(b)


class MainWindow(QMainWindow):
    def __init__(self, study: Study | None = None, splash=None):
        super().__init__()
        self._splash = splash                   # start picture from __main__, closed once the study is open
        self.resize(1500, 920)
        self.study: Study | None = None
        self.images: list[ImageInfo] = []
        self.visible: list[int] = []            # indices into images, in tree order
        self.marker = ALL_MARKERS
        self.filter_mode = _recall("sidebar_filter") if _recall("sidebar_filter") in FILTERS else "all"
        self._group: dict[int, str] = {}           # image -> its subject row in the sidebar
        self._side: dict[int, str] = {}            # image -> open / started / finished / hidden
        self.mag_filter = ""                    # "" = every magnification
        self.idx = -1
        self.img: np.ndarray | None = None
        self.review = Review()
        self.result: ImageResult | None = None
        self.selected = 0
        self.view_mode = "rgb"
        self.undo_stack: list[Review] = []
        self.running: set[str] = set()
        self.failed: dict[str, str] = {}
        self._items: dict[int, QTreeWidgetItem] = {}
        self._reviewed: set[int] = set()        # images reviewed, for the study cards
        self.round = 1                          # review round: 1 stained, 2 pale, 3 whole image
        self.sel_prop = -1                      # round 2: selected pale candidate (index), -1 none

        self.worker = CellposeWorker()
        self.unsegmented = False
        self.worker.started.connect(self._cp_started)
        self.worker.finished.connect(self._cp_finished)
        self.worker.failed.connect(self._cp_failed)
        self.worker.idle.connect(self._update_status)

        self._build_ui()
        self.docks.restore(_recall("layout"))
        self._build_shortcuts()
        QTimer.singleShot(0, lambda: self._startup(study))

    def _startup(self, study: Study | None) -> None:
        import time
        from .splash import T0
        sp, self._splash = self._splash, None
        t = time.monotonic()
        print(f"start: window after {t - T0:.1f} s", flush=True)
        if sp is not None:
            self.repaint()                      # paint the window before the study keeps the GUI thread busy
            sp.step("study"); sp.raise_()
        if study is None:
            last = _recall("study")
            study = next((s for s in list_studies() if s.file == last), None)
        if study is not None:
            self.open_study(study)
            print(f"start: study opened in {time.monotonic() - t:.1f} s", flush=True)
        if sp is not None:
            sp.finish(self)
        if study is None:
            self.choose_study()

    # ── UI ──────────────────────────────────────────────────
    def _build_ui(self) -> None:
        m_file = self.menuBar().addMenu("File")
        m_file.addAction("Choose Study…", self.choose_study)
        m_file.addAction("Segmentation…", self.open_batch, QKeySequence("Ctrl+Shift+S"))
        from ..i18n import tr
        m_file.addAction(tr("Workflow Steps…"), self.edit_steps)
        m_file.addSeparator()
        m_file.addAction("Export…", self.export)
        from PySide6.QtGui import QAction
        a_set = QAction("Settings…", self); a_set.setMenuRole(QAction.PreferencesRole)   # macOS: in the app menu
        a_set.setShortcut(QKeySequence.Preferences); a_set.triggered.connect(self.open_settings_popover)
        m_file.addAction(a_set)
        m_view = self.m_view = self.menuBar().addMenu("View")     # panel toggles are added with the panels
        m_view.addAction("Brightness and Contrast…  (B)", self.adjust_display)
        m_view.addAction("Enhanced Contrast for Pale Nuclei  (K)", self.toggle_contrast)
        m_view.addAction("How the OD Is Measured  (F1)", self.show_help)
        m_img = self.menuBar().addMenu("Image")
        for n, (cls, text) in enumerate((("include", "Include"), ("maybe", "Maybe"), ("exclude", "Exclude")), 1):
            m_img.addAction(f"Classify as {text}", lambda c=cls: self.set_class(c), QKeySequence(f"Alt+{n}"))

        # left: study switcher, image filter, image tree, settings (AFFiNE-style nav)
        left = QWidget(objectName="sidebar"); ll = QVBoxLayout(left); ll.setContentsMargins(10, 10, 6, 10)
        ll.setSpacing(6)
        self.b_study = QPushButton("Choose study"); self.b_study.setObjectName("study")
        self.b_study.clicked.connect(self.choose_study)
        from .icons import icon
        from .sidebar import ProgressDelegate
        top = QHBoxLayout(); top.setContentsMargins(0, 0, 0, 0); top.setSpacing(4)
        self.filter_btn = QPushButton(objectName="filterButton")   # marker + status in one menu, one tick each
        self.filter_btn.setMenu(QMenu(self.filter_btn))
        top.addWidget(self.filter_btn, 1)
        self.b_hide_side = QToolButton(objectName="sideHide"); self.b_hide_side.setAutoRaise(True)
        self.b_hide_side.setToolTip(tr("Hide Sidebar") + "  (⌃⌘S)")
        self.b_hide_side.setAccessibleName(tr("Hide Sidebar"))
        top.addWidget(self.b_hide_side)
        ll.addLayout(top)
        self.b_next_open = QPushButton(tr("Next Open Image") + "    ⇧N", objectName="nextOpen")
        self.b_next_open.setFocusPolicy(Qt.NoFocus)
        self.b_next_open.clicked.connect(self.next_open_image)
        ll.addWidget(self.b_next_open)
        self.tree = QTreeWidget(); self.tree.setHeaderHidden(True); self.tree.setColumnCount(2)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.setFocusPolicy(Qt.NoFocus)
        self.tree.setItemDelegateForColumn(0, ProgressDelegate(self.tree))
        self.tree.itemExpanded.connect(lambda h: self._fold(h, False))
        self.tree.itemCollapsed.connect(lambda h: self._fold(h, True))
        self.drop_hint = QLabel(tr("Drop images or folders"), self.tree, objectName="dropHint")
        self.drop_hint.setAlignment(Qt.AlignCenter); self.drop_hint.hide()
        self.setAcceptDrops(True)                  # files and folders dropped anywhere on the window
        self.tree.currentItemChanged.connect(self._tree_changed)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        ll.addWidget(self.tree, 1)
        self.hidden_note = QLabel("", objectName="caption", wordWrap=True)
        self.hidden_note.linkActivated.connect(lambda _: self._set_filter(mode="all"))
        self.hidden_note.hide()
        ll.addWidget(self.hidden_note)
        self.b_settings = QPushButton("Settings", objectName="navItem"); self.b_settings.setToolTip(tr("Settings (⌘,)"))
        self.b_settings.clicked.connect(self.open_settings_popover)

        # centre card: header (image name, tools, view) over the image
        head_c = QFrame(objectName="cardHead"); tl = QHBoxLayout(head_c); tl.setContentsMargins(12, 8, 10, 8)
        self.crumb = QLabel("", objectName="crumb"); self._crumb_full = ""
        self.crumb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)    # elided to fit, never pushes
        tl.addWidget(self.crumb, 1)
        self.status = QLabel(""); self.status.setObjectName("caption")      # in the status bar
        self._icon_buttons: list[tuple[QPushButton, str]] = []
        self.view_combo = QComboBox(); self.view_combo.setToolTip("Image view (D), enhanced contrast (K)")
        for key, text in VIEWS:
            self.view_combo.addItem(text, key)
        self.view_combo.currentIndexChanged.connect(lambda _: self.set_view_mode(self.view_combo.currentData()))
        self.view_combo.activated.connect(lambda _: self.view_combo.currentData() == "contrast" and self._prepare_contrast())
        tl.addWidget(self.view_combo)
        self.split_combo = QComboBox(); self.split_combo.setToolTip("Picture on the right side of the split view")
        for key, text in VIEWS:
            self.split_combo.addItem(f"Right: {text}", key)
        self.split_combo.setCurrentIndex(self.split_combo.findData(_recall("split_mode") or "gray"))
        self.split_combo.currentIndexChanged.connect(lambda _: self._split_mode_changed())
        self.split_combo.hide()
        tl.addWidget(self.split_combo)
        # overlays: switched on the tool rail (O, I); the actions hold the state
        self.cb_contours = QAction("Outlines", self); self.cb_contours.setCheckable(True)
        self.cb_contours.setChecked(True)
        self.cb_contours.toggled.connect(lambda on: self.view.set_contours_visible(on))
        self.cb_fields = QAction("I₀ fields", self); self.cb_fields.setCheckable(True)
        self.cb_fields.setChecked(True)
        self.cb_fields.toggled.connect(lambda on: self.view.set_fields_visible(on))

        self.view = ImageView()
        self.view.cellClicked.connect(self.select_cell)
        self.view.noteClicked.connect(self.edit_note)
        self.view.markDrawn.connect(self.add_mark)
        self.view.markClicked.connect(self.edit_mark)
        from .comment_card import CommentCard
        self.card_c = CommentCard(self.view, self._comment_send, self._comment_edit, self._comment_delete,
                                  self._circle_delete, self._comment_closed)
        self.view.moved.connect(self.card_c.place)
        self._new_circle = -1               # a circle drawn just now: gone again if closed with nothing written
        self.view.polygonDrawn.connect(self.add_manual)
        self.view.i0Moved.connect(self.move_i0_field)
        self.view.menuRequested.connect(self._image_menu)
        self.view.proposalClicked.connect(lambda i: self.select_proposal(i))
        self.view.moved.connect(self._place_pill)
        self.pill = DecisionPill(self.view.viewport(), self.approve, self.reject, self.mark_unsure)
        # split view: a second side, same spot and contours, another picture (Grey OD by default)
        self.split_on, self._linking = False, False
        self.view2 = ImageView(); self.view2.hide()
        self.view2.cellClicked.connect(self.select_cell)
        self.view2.proposalClicked.connect(lambda i: self.select_proposal(i))
        self.view2.menuRequested.connect(self._image_menu)
        self.view.moved.connect(lambda: self._link(self.view, self.view2))
        self.view2.moved.connect(lambda: self._link(self.view2, self.view))
        self.pane_labels = [QLabel("", v.viewport(), objectName="paneLabel") for v in (self.view, self.view2)]
        for lb in self.pane_labels:
            lb.move(10, 10); lb.hide()
        self.banner = QLabel("", objectName="banner"); self.banner.setWordWrap(True)
        centre = QFrame(objectName="surface"); outer = QHBoxLayout(centre)
        outer.setContentsMargins(1, 1, 1, 1); outer.setSpacing(0)
        self.rail = ToolRail({"approve": self.approve, "reject": self.reject, "unsure": self.mark_unsure,
                              "trim": self.toggle_trim,
                              "select": lambda: self.set_tool(TOOL_SELECT), "draw": lambda: self.set_tool(TOOL_DRAW),
                              "note": lambda: self.set_tool(TOOL_NOTE),
                              "delete": self.delete_key, "contrast": self.toggle_contrast, "split": self.toggle_split,
                              "fit": lambda: self.view.fit(), "undo": self.undo,
                              "outlines": lambda: self.cb_contours.toggle(), "fields": lambda: self.cb_fields.toggle()})
        for key, act in (("outlines", self.cb_contours), ("fields", self.cb_fields)):
            self.rail.buttons[key].setChecked(act.isChecked())
            act.toggled.connect(self.rail.buttons[key].setChecked)
        self.rail.set_tool(TOOL_SELECT)
        outer.addWidget(self.rail)
        col = QWidget(); cl = QVBoxLayout(col); cl.setContentsMargins(0, 0, 0, 8); cl.setSpacing(0)
        outer.addWidget(col, 1)
        cl.addWidget(head_c)
        self.steps = StepBar(self.set_round)                # in the header: name | rounds | view
        self.steps.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)    # never squeezed: fit_head shortens it
        tl.insertWidget(1, self.steps)
        OnResize(head_c, self._fit_head)
        inner = QVBoxLayout(); inner.setContentsMargins(10, 10, 10, 0)
        panes = QHBoxLayout(); panes.setSpacing(2)
        panes.addWidget(self.view, 1); panes.addWidget(self.view2, 1)
        inner.addLayout(panes, 1)
        legend = self._build_legend(); legend.hide(); inner.addWidget(legend)   # kept for its refs, not shown
        inner.addWidget(self.banner)
        self.stale_bar = QLabel("", objectName="staleBar"); self.stale_bar.hide()
        self.stale_bar.setTextFormat(Qt.RichText)
        self.stale_bar.linkActivated.connect(lambda _: self.open_batch(self._stale_waiting()))
        inner.insertWidget(0, self.stale_bar)
        from .sidebar import Toast
        self.toast = Toast(self._back_from_toast)
        inner.insertWidget(0, self.toast)
        cl.addLayout(inner, 1)

        # right: fixed head (image, progress, tabs), Nucleus | List | Notes, fixed foot
        right = QFrame(objectName="surface")
        rv = QVBoxLayout(right); rv.setContentsMargins(0, 0, 0, 0); rv.setSpacing(0)
        head = QFrame(objectName="paneHead"); hv = QVBoxLayout(head)
        hv.setContentsMargins(14, 12, 14, 10); hv.setSpacing(6)
        hr = QHBoxLayout()
        self.img_name = QLabel(""); f = self.img_name.font(); f.setBold(True); self.img_name.setFont(f)
        self.img_done = QLabel("")
        hr.addWidget(self.img_name, 1); hr.addWidget(self.img_done)
        hv.addLayout(hr)
        self.progress = QProgressBar(); self.progress.setTextVisible(False); self.progress.setFixedHeight(6)
        hv.addWidget(self.progress)
        self.summary = QLabel(""); self.summary.setWordWrap(True)
        hv.addWidget(self.summary)
        tabw = QFrame(objectName="segment"); tl2 = QHBoxLayout(tabw)
        tl2.setContentsMargins(0, 0, 0, 0); tl2.setSpacing(0)
        self.tab_group = QButtonGroup(self); self.tabs: dict[str, QPushButton] = {}
        for i, (key, text) in enumerate((("cell", "Cell"), ("list", "List"), ("notes", "Notes"))):
            b = QPushButton(text); b.setCheckable(True); self._icon_buttons.append((b, key))
            b.setProperty("first", i == 0); b.setProperty("last", i == 2)
            b.clicked.connect(lambda _=False, k=key: self.show_tab(k))
            self.tab_group.addButton(b); tl2.addWidget(b, 1); self.tabs[key] = b
        hv.addWidget(tabw)
        rv.addWidget(head)

        def page() -> tuple[QScrollArea, QVBoxLayout]:
            w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(14, 12, 14, 12); lay.setSpacing(10)
            sc = QScrollArea(); sc.setWidgetResizable(True); sc.setWidget(w); sc.setFrameShape(QFrame.NoFrame)
            return sc, lay

        self.pages = QStackedWidget()
        # Cell: result and why, its buttons, then details
        sc, lay = page()
        self.panel = CellPanel(more_open=bool(_recall("more_open")), on_more=lambda on: _remember(more_open=on),
                               dist_open=_recall("dist_open") is not False, on_dist=lambda on: _remember(dist_open=on),
                               i0_open=_recall("i0_open") is not False, on_i0=lambda on: _remember(i0_open=on))
        self.card = NucleusCard(self.back_nucleus, self.next_nucleus, self.next_unsure)
        lay.addWidget(self.card)
        lay.addWidget(self.panel.head)
        acts = QGridLayout(); acts.setSpacing(8)
        self.b_confirm = QPushButton("Confirm (C)"); self.b_confirm.clicked.connect(self.approve)
        self.b_confirm.setToolTip("Confirm this counted cell and jump to the next open one. C again undoes it.")
        self.b_confirm.setProperty("class", "confirm")
        self.b_discard = QPushButton("Discard (X)"); self.b_discard.clicked.connect(self.reject)
        self.b_note = QPushButton("Note (N)"); self.b_note.clicked.connect(lambda: self.edit_note(self.selected))
        self.b_redraw = QPushButton("New I₀ Fields (R)"); self.b_redraw.clicked.connect(self.redraw_fields)
        self.b_delete = QPushButton("Delete Drawn Contour"); self.b_delete.clicked.connect(self.delete_manual)
        acts.addWidget(self.b_confirm, 0, 0); acts.addWidget(self.b_discard, 0, 1)
        self.b_confirm.hide(); self.b_discard.hide()        # on the rail and the pill now
        acts.addWidget(self.b_note, 1, 0); acts.addWidget(self.b_redraw, 1, 1)
        acts.addWidget(self.b_delete, 2, 0, 1, 2)
        acts.setColumnStretch(0, 7); acts.setColumnStretch(1, 5)
        lay.addLayout(acts)
        lay.addWidget(self.panel.details); lay.addStretch(1)
        self.pages.addWidget(sc)
        # List: filter chips, sortable table
        sc, lay = page()
        self.list_filter = "all"; self.list_chips: dict[str, QPushButton] = {}
        rows_ = [QHBoxLayout(), QHBoxLayout()]          # two rows: six chips do not fit the inspector
        for n, key in enumerate(LIST_FILTERS):
            b = QPushButton(); b.setCheckable(True); b.setProperty("class", "chip")
            b.clicked.connect(lambda _=False, k=key: self._set_list_filter(k))
            rows_[n >= 4].addWidget(b); self.list_chips[key] = b
        for crow in rows_:
            crow.setSpacing(6); crow.addStretch(1); lay.addLayout(crow)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([c[1] for c in COLUMNS])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setMinimumHeight(420)
        self.table.itemSelectionChanged.connect(self._table_selection)
        lay.addWidget(self.table, 1)
        lay.addWidget(QLabel("Click a row: select it and zoom to it. Click a column head to sort.", objectName="caption"))
        self.pages.addWidget(sc)
        # Notes: the image's note, its comment circles, the cells' notes
        sc, lay = page()
        self.notes_box = QWidget(); self.notes_l = QVBoxLayout(self.notes_box)
        self.notes_l.setContentsMargins(0, 0, 0, 0); self.notes_l.setSpacing(8)
        lay.addWidget(self.notes_box)
        nrow = QHBoxLayout()
        b_in = QPushButton("+ Image Note"); b_in.clicked.connect(lambda: self.edit_note(0))
        b_circ = QPushButton("◯ Draw Circle (4)"); b_circ.clicked.connect(lambda: self.set_tool(TOOL_NOTE))
        nrow.addWidget(b_in); nrow.addWidget(b_circ)
        lay.addLayout(nrow)
        lay.addWidget(QLabel("Click an entry to jump to it. Notes stay in the review file and are not exported.",
                             objectName="caption", wordWrap=True))
        lay.addStretch(1)
        self.pages.addWidget(sc)
        rv.addWidget(self.pages, 1)

        foot = QFrame(objectName="paneFoot"); fv = QVBoxLayout(foot)
        fv.setContentsMargins(14, 10, 14, 12); fv.setSpacing(8)
        frow = QHBoxLayout()
        self.b_confirm_all = QPushButton("Confirm All Open"); self.b_confirm_all.clicked.connect(self.confirm_all_open)
        self.b_confirm_all.setToolTip("Confirms every open cell without an I₀ warning – those need a look, one by one.")
        self.b_more = QToolButton(text="⋯"); self.b_more.setPopupMode(QToolButton.InstantPopup)
        self.b_more.setToolTip("More for this image"); self.b_more.setAccessibleName("More for this image")
        menu = QMenu(self.b_more)
        menu.addAction("Contour method and OD threshold …", self._contour_dialog)
        self.b_more.setMenu(menu)
        frow.addStretch(1); frow.addWidget(self.b_more)
        self.b_confirm_all.hide()                # gone: an open nucleus confirmed unseen is learned as truth
        fv.addLayout(frow)
        self.b_done = QPushButton("✔ Image Reviewed (Enter)"); self.b_done.setProperty("class", "primary")
        self.b_done.clicked.connect(self.toggle_reviewed)                    # in the top bar
        rv.addWidget(foot)

        # contour method / threshold: rarely changed, so in a small dialog from ⋯
        self.contour_dlg = QDialog(self); self.contour_dlg.setWindowTitle("Contour method and OD threshold")
        form = QFormLayout(self.contour_dlg)
        self.method_combo = QComboBox()
        for k, v in METHOD_LABELS.items():
            self.method_combo.addItem(v, k)
        self.method_combo.activated.connect(lambda _: self._method_changed())
        self.thr_spin = QDoubleSpinBox(); self.thr_spin.setRange(0.005, 1.0)
        self.thr_spin.setSingleStep(0.005); self.thr_spin.setDecimals(3)
        self.thr_spin.setKeyboardTracking(False)
        self.thr_spin.valueChanged.connect(lambda _: self._threshold_changed())
        self.cb_only_this = QCheckBox("this image only")
        self.cb_only_this.setToolTip("Off: method and threshold apply to the whole study.")
        form.addRow("Contour:", self.method_combo)
        form.addRow("OD threshold:", self.thr_spin)
        form.addRow("", self.cb_only_this)
        right.setMinimumWidth(400)
        self.show_tab(_recall("tab") or "cell", remember=False)

        left.setMinimumWidth(200)          # the centre's minimum comes from its header: rounds never squeezed
        self._build_panels(left, centre, right)
        self._icon_buttons += [(self.b_settings, "settings"), (self.b_confirm, "check"),
                               (self.b_discard, "x"), (self.b_more, "more")]
        self.b_more.setText("")
        self._paint_icons()
        self._set_enabled(False)
        self.panel.show_cell(None)
        if _recall("split"):
            self.toggle_split()

    def _build_panels(self, left: QWidget, centre: QWidget, right: QWidget) -> None:
        """Spec 002: four panels, a top bar for what always applies, a status bar."""
        from PySide6.QtWidgets import QToolBar
        from ..i18n import tr
        bar = QToolBar(tr("Main"), objectName="topBar")
        bar.setMovable(False); bar.setFloatable(False)
        bar.toggleViewAction().setVisible(False)
        bar.addWidget(self.b_study)
        self.b_search = QPushButton(f"⌕  {tr('Search')}    ⌘K", objectName="searchBtn")
        self.b_search.setFocusPolicy(Qt.NoFocus)
        self.b_search.clicked.connect(self.open_palette)
        bar.addWidget(self.b_search)
        gap = QWidget(); gap.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        bar.addWidget(gap)
        bar.addWidget(self.b_done)
        bar.addWidget(self.b_settings)
        self.b_right = QToolButton(objectName="paneBtn"); bar.addWidget(self.b_right)
        self.addToolBar(bar)
        self._topbar = bar
        self.setUnifiedTitleAndToolBarOnMac(True)

        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        sb.addWidget(self.status, 1)
        self.zoom_label = QLabel("", objectName="caption")
        sb.addPermanentWidget(self.zoom_label)
        self.view.moved.connect(self._show_zoom)

        # The workflow lives in its own window (open_workflow); the main window has no tabs.
        self.workflow_win = None

        self.docks = Panels(self)
        self.docks.add("image", tr("Image"), centre, CENTER)
        self.docks.add("images", tr("Images"), left, LEFT)
        self.docks.add("inspector", tr("Inspector"), right, RIGHT)
        self.docks.finish({LEFT: 280, CENTER: 800, RIGHT: 440})

        m = self.m_view
        first = m.actions()[0] if m.actions() else None
        keys = {"images": "Ctrl+Meta+S", "inspector": "Ctrl+Meta+I"}
        for key, btn, icon in (("images", None, "sidebar"), ("inspector", self.b_right, "panel")):
            a = self.docks.toggle_action(key)
            a.setShortcut(QKeySequence(keys[key]))
            m.insertAction(first, a)
            if btn is None:                 # the image list hides with its own button (Finn: no second one)
                continue
            btn.setDefaultAction(a); btn.setAutoRaise(True); btn.setToolButtonStyle(Qt.ToolButtonIconOnly)
            tip = tr("Show or hide the image list") if key == "images" else tr("Show or hide the inspector")
            btn.setToolTip(f"{tip}  ({QKeySequence(keys[key]).toString(QKeySequence.NativeText)})")
            btn.setAccessibleName(tip)
            self._icon_buttons.append((btn, icon))
        a_reset = m.addAction(tr("Reset Layout"), self.docks.reset)
        m.insertAction(first, a_reset)
        m.insertSeparator(first)

        # Go › Next Open Image (⇧N; N alone is the note for a nucleus)
        m_go = QMenu(tr("Go"), self)
        self.menuBar().insertMenu(self.menuBar().actions()[-1], m_go)
        a_next = m_go.addAction(tr("Next Open Image"), self.next_open_image)
        a_next.setShortcut(QKeySequence("Shift+N"))
        self.addAction(a_next)

        # collapsed sidebar: a 40 px strip with show, next open image and the subject's ring
        from PySide6.QtWidgets import QToolBar as _TB
        from .sidebar import SubjectBadge
        strip = self.side_strip = _TB(tr("Images"), objectName="sideStrip")
        strip.setMovable(False); strip.setFloatable(False); strip.setOrientation(Qt.Vertical)
        strip.toggleViewAction().setVisible(False)
        side = self.docks.toggle_action("images")
        self.b_show_side = QToolButton(objectName="sideHide"); self.b_show_side.setAutoRaise(True)
        self.b_show_side.setToolTip(tr("Show Sidebar") + "  (⌃⌘S)"); self.b_show_side.setAccessibleName(tr("Show Sidebar"))
        self.b_strip_next = QToolButton(objectName="sideHide"); self.b_strip_next.setAutoRaise(True)
        self.b_strip_next.setToolTip(tr("Next Open Image") + "  (⇧N)"); self.b_strip_next.setAccessibleName(tr("Next Open Image"))
        self.b_strip_next.clicked.connect(self.next_open_image)
        self.badge = SubjectBadge()
        for w in (self.b_show_side, self.b_strip_next, self.badge):
            strip.addWidget(w)
        self.addToolBar(Qt.LeftToolBarArea, strip)
        if side is not None:
            # the panel listens to triggered, not to setChecked
            self.b_hide_side.clicked.connect(lambda: side.trigger() if side.isChecked() else None)
            self.b_show_side.clicked.connect(lambda: None if side.isChecked() else side.trigger())
            side.toggled.connect(lambda on: strip.setVisible(
                not on and (self.study is None or sidebar_local(self.study)["visible"])))
            strip.setVisible(not side.isChecked())
        else:
            strip.hide(); self.b_hide_side.hide()
        self._icon_buttons += [(self.b_hide_side, "sidebar"), (self.b_show_side, "sidebar"),
                               ]

    def _show_zoom(self) -> None:
        z = self.view.transform().m11()
        self.zoom_label.setText(f"Zoom {round(z * 100)} %" if self.img is not None else "")

    def _paint_icons(self) -> None:
        """Line icons in the theme's text colour (palette comes from the tokens)."""
        from .icons import icon
        col = QApplication.palette().color(QPalette.ButtonText).name()
        for b, name in self._icon_buttons:
            a = b.defaultAction() if isinstance(b, QToolButton) else None
            (a or b).setIcon(icon(name, col))              # on the action: a toggle would clear the button's
        for b in (self.b_next_open, getattr(self, "b_strip_next", None)):
            if b is not None:
                b.setIcon(icon("next", T()["accent_primary"]))

    def changeEvent(self, e) -> None:
        if e.type() == QEvent.PaletteChange and hasattr(self, "_icon_buttons"):
            self._paint_icons()
            self.rail.paint_icons()
        super().changeEvent(e)

    def _build_legend(self) -> QWidget:
        """What the contour colours mean – always under the image."""
        w = QWidget(); g = QGridLayout(w); g.setContentsMargins(4, 4, 4, 0)
        g.setHorizontalSpacing(4); g.setVerticalSpacing(2)
        self._legend_icons = {}
        for i, (kind, text) in enumerate(LEGEND):             # two rows, so nothing is cut off
            ic = QLabel(); self._legend_icons[kind] = ic
            t = QLabel(text, objectName="caption")
            if kind == "field":
                self._legend_field = t
            row, col = divmod(i, 4)
            g.addWidget(ic, row, 2 * col); g.addWidget(t, row, 2 * col + 1)
        g.setColumnStretch(8, 1)
        self.apply_display_prefs()
        return w

    def apply_display_prefs(self) -> None:
        """Fill of the kept cells: an app-wide display choice (app.json), not a study setting."""
        on = _recall("fill_kept")
        on = True if on is None else bool(on)
        alpha = float(_recall("fill_alpha") or 0.35)
        self.view.set_fill(on, alpha)
        for kind, ic in self._legend_icons.items():
            ic.setPixmap(legend_icon(kind, alpha if (kind == "keep" and on) else 0.0))

    def _fit_head(self) -> None:
        fit_head(self.crumb, self._crumb_full, self.steps, self.crumb.width() + self.steps.width())

    def _build_shortcuts(self) -> None:
        keys = {
            Qt.Key_Right: lambda: self.go(+1), Qt.Key_Left: lambda: self.go(-1),
            Qt.Key_1: lambda: self.set_tool(TOOL_SELECT), Qt.Key_2: lambda: self.set_tool(TOOL_DRAW),
            Qt.Key_3: lambda: self.set_tool(TOOL_NOTE),
            Qt.Key_C: self.approve, Qt.Key_N: lambda: self.edit_note(self.selected),
            Qt.Key_X: self.reject, Qt.Key_Delete: self.delete_key, Qt.Key_U: self.mark_unsure,
            Qt.Key_Space: lambda: self.cb_contours.toggle(), Qt.Key_V: self.toggle_split, Qt.Key_S: self.next_nucleus, Qt.Key_G: lambda: self.set_round(3),
            Qt.Key_Backspace: self.reject, Qt.Key_R: self.redraw_fields,
            Qt.Key_D: self.cycle_view, Qt.Key_O: lambda: self.cb_contours.toggle(),
            Qt.Key_I: lambda: self.cb_fields.toggle(),
            Qt.Key_Return: self.enter_key, Qt.Key_Enter: self.enter_key,
            Qt.Key_F: lambda: self.view.fit(), Qt.Key_Escape: lambda: self.view.cancel_field_drag() or self.select_cell(0),
            Qt.Key_B: self.adjust_display, Qt.Key_K: self.toggle_contrast, Qt.Key_E: self.toggle_counted,
            Qt.Key_T: self.toggle_trim, Qt.Key_Q: lambda: self.edit_quality([self.idx] if self.idx >= 0 else []),
        }
        for key, fn in keys.items():
            QShortcut(QKeySequence(key), self, activated=fn)
        QShortcut(QKeySequence.Undo, self, activated=self.undo)
        QShortcut(QKeySequence(Qt.Key_F1), self, activated=self.show_help)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.open_palette)     # ⌘K on macOS

    def _set_enabled(self, on: bool) -> None:
        for w in (self.method_combo, self.thr_spin, self.cb_only_this, self.b_more,
                  self.b_discard, self.b_redraw, self.b_delete, self.b_done, self.b_confirm,
                  self.b_confirm_all, self.b_note, self.rail, self.steps):
            w.setEnabled(on)

    # ── study ───────────────────────────────────────────────
    def choose_study(self) -> None:
        if not self.settle_workflow():
            return
        dlg = StudyPicker(self, self.study)
        if dlg.exec() == QDialog.Accepted and dlg.chosen is not None:
            self.open_study(dlg.chosen)
        elif self.study is not None:
            # settings may have been edited in the picker
            fresh = next((s for s in list_studies() if s.file == self.study.file), None)
            if fresh is not None and fresh.to_dict() != self.study.to_dict():
                self.open_study(fresh)

    def open_study(self, study: Study) -> None:
        self.study = study
        self.panel.noun = "Nucleus" if study.target == TARGET_NUCLEUS else "Cell"
        self.tabs["cell"].setText(self.panel.noun)
        self._legend_field.setText("I₀ fields 1–3 of this image" if study.settings.i0_scope == I0_PER_IMAGE
                                   else "I₀ fields 1–3 of the selected")
        self.images = study.images()
        self.failed.clear(); self.running.clear()
        self.idx = -1
        _remember(study=study.file)
        self.setWindowTitle(f"ODReview {__version__} — {study.name}")
        self.filter_mode = sidebar_local(study)["filter"]
        self._build_tree()
        self.apply_sidebar_local(build=False)
        self.worker.stain_vectors = study.settings.stain_vectors
        self.worker.settings, self.worker.pale = study.settings, pale_round(study.pipeline)
        self.worker.models, self.worker.rounds = study.models, study.rounds
        self.worker.set_queue([], study.settings.cellpose)   # nothing runs until File › Segmentation …
        self._update_study_button()
        self._mount_workflow()
        if self.visible:
            self.go_to(self.visible[0])
        else:
            self.img = None; self.result = None
            self._set_enabled(False)
            self.banner.setText("This study has no images – check the folders in its settings.")

    def _update_study_button(self) -> None:
        done, n = proband_progress(self.images)
        markers = ", ".join(self.study.markers(self.images)) or "–"
        self.b_study.setText(f"{self.study.name}   ▾")
        self.b_study.setToolTip(f"{markers}, {done}/{n} subjects done – click to switch study")

    def apply_sidebar_local(self, build: bool = True) -> None:
        """Settings › Sidebar changed (or a study opened): grouping, filter, list and strip."""
        v = sidebar_local(self.study)
        self.filter_mode = v["filter"] if v["filter"] in FILTERS else "all"
        side = self.docks.toggle_action("images")
        if side.isChecked() != (v["visible"] and not v["collapsed"]):
            side.trigger()
        self.side_strip.setVisible(v["visible"] and not side.isChecked())
        if build:
            self._build_tree()

    def _set_filter(self, marker: str | None = None, mode: str | None = None, mag: str | None = None) -> None:
        if mag is not None:
            self.mag_filter = mag
        if marker is not None:
            self.marker = marker
        if mode is not None:
            self.filter_mode = mode
            set_sidebar_local(self.study, filter=mode)    # this Mac keeps the filter, per study (spec 003)
        self._build_tree()
        if self.visible and self.idx not in self.visible:
            self.go_to(self.visible[0])

    def _counted(self, i: int) -> bool:
        info = self.images[i]
        return is_counted(info, Review.load(info.folder, info.path), self.study.settings)

    def toggle_counted(self) -> None:
        """E: this image counts toward the results – or not (⊘, never exported)."""
        if self.idx < 0:
            return
        now = self._counted(self.idx)
        self._edit(lambda rv: setattr(rv, "counted", not now))

    def set_class(self, cls: str) -> None:
        """⌥1–3: include / maybe / exclude for this image; the same key again goes back to the folder's value."""
        if self.idx < 0 or not self.study.settings.classify_folders:
            return
        def f(rv):
            rv.classification = "" if rv.classification == cls else cls
            rv.counted = None                       # the class decides whether it counts
        self._edit(f)

    def _build_filter_menu(self, per_marker: dict, counts: dict, per_mag: dict) -> None:
        menu = self.filter_btn.menu(); menu.clear()
        if len(per_marker) > 1:
            menu.addSection("Marker")
            for m, n in [(ALL_MARKERS, sum(per_marker.values()))] + sorted(per_marker.items()):
                a = menu.addAction(f"{m or 'All markers'} ({n})"); a.setCheckable(True); a.setChecked(m == self.marker)
                a.triggered.connect(lambda _=False, mk=m: self._set_filter(marker=mk))
        menu.addSection("Show")
        for key, label in FILTERS.items():
            a = menu.addAction(f"{label} ({counts[key]})"); a.setCheckable(True); a.setChecked(key == self.filter_mode)
            a.triggered.connect(lambda _=False, k=key: self._set_filter(mode=k))
        if len(per_mag) > 1:
            menu.addSeparator()
            menu.addSection("Magnification")
            for m, n in [("", sum(per_mag.values()))] + sorted(per_mag.items(), key=lambda kv: mag_order(kv[0])):
                a = menu.addAction(f"{m or 'All'} ({n})"); a.setCheckable(True); a.setChecked(m == self.mag_filter)
                a.triggered.connect(lambda _=False, mg=m: self._set_filter(mag=mg))
        shown = f"{FILTERS[self.filter_mode]} ({counts[self.filter_mode]})"
        bits = [b for b in (self.marker, self.mag_filter) if b]
        self.filter_btn.setText(", ".join(bits + [shown]))

    def _workflow_now(self) -> str:
        from ..pipeline import Pipeline
        try:
            return Pipeline.from_dict(self.study.pipeline).fingerprint()
        except Exception:                       # a broken workflow: nothing is marked
            return ""

    def _is_outdated(self, rv: Review, now: str | None = None, info=None) -> bool:
        """Made with another workflow than the study has now, or segmented with another model
        list (an older segmentation). Decisions stay either way."""
        now = self._workflow_now() if now is None else now
        return bool(rv.workflow and now and rv.workflow != now) or bool(
            info is not None and is_stale(info.folder, info.path, self.study.settings.cellpose))

    def _stale_waiting(self) -> list[str]:
        """Images with an older segmentation and no judgements: they wait for File › Segmentation …"""
        from .batch import has_judgements
        p = self.study.settings.cellpose if self.study else None
        if p is None or not p.models_key:
            return []
        return [str(i.path) for i in self.images
                if is_stale(i.folder, i.path, p) and not has_judgements(Review.load(i.folder, i.path))]

    def _update_stale_bar(self) -> None:
        from ..i18n import tr
        n = len(self._stale_waiting())
        self.stale_bar.setText(tr("{n} images wait for the new segmentation.", n=n) if n != 1 else
                               tr("1 image waits for the new segmentation."))
        self.stale_bar.setText(self.stale_bar.text() + f'  <a href="start">{tr("Start ›")}</a>')
        self.stale_bar.setVisible(n > 0)

    def _filter_state(self, i: int, now: str | None = None) -> tuple[str, bool, bool]:
        """('unsegmented' | 'in_progress' | 'finished', has a note or comment, outdated) of image i."""
        st = self._status_of(i)
        info = self.images[i]
        rv = Review.load(info.folder, info.path)
        noted = bool(rv.note or rv.notes or rv.marks)
        old = self._is_outdated(rv, now, info)
        if st == ST_DONE:
            return "finished", noted, old
        return ("in_progress" if st == ST_SEG else "unsegmented"), noted, old

    def _build_tree(self) -> None:
        self.tree.blockSignals(True)
        self.tree.clear(); self._items.clear(); self.visible = []; self._heads = {}
        mode = self.filter_mode
        markers = self.study.markers(self.images)
        if self.marker not in markers:
            self.marker = ALL_MARKERS
        per_marker = {m: sum(info.marker == m for info in self.images) for m in markers}
        counts = dict.fromkeys(FILTERS, 0)
        per_mag: dict = {}
        levels = [lv for lv in sidebar_local(self.study)["group_by"]
                  if any(level_value(self.study, info, lv) for info in self.images)]   # skip empty levels
        shown = []
        now = self._workflow_now()
        self._reviewed = set()
        for i, info in enumerate(self.images):
            state, noted, old = self._filter_state(i, now)
            if state == "finished":
                self._reviewed.add(i)
            if self.marker and info.marker != self.marker:
                continue
            obj = info.objective or "unknown"
            per_mag[obj] = per_mag.get(obj, 0) + 1
            if self.mag_filter and obj != self.mag_filter:
                continue
            hid = not self._counted(i)
            counts["all"] += 1; counts[state] += 1; counts["with_notes"] += noted; counts["outdated"] += old
            counts["open"] += state != "finished" and not hid; counts["hidden"] += hid
            if mode != "all" and not (noted if mode == "with_notes" else old if mode == "outdated" else
                                      hid if mode == "hidden" else
                                      (state != "finished" and not hid) if mode == "open" else state == mode):
                continue
            shown.append(i)
        self._save_progress()
        self._update_stale_bar()
        self._build_filter_menu(per_marker, counts, per_mag)
        if self._sets():                        # reference study: adapt / test on top
            levels = [SET_LEVEL] + levels
        val = lambda info, lv: ((self._set_of(info) or "other") if lv == SET_LEVEL else
                                " ".join(v for v in (level_value(self.study, info, p) for p in lv.split("+")) if v))
        key = lambda i: tuple(val(self.images[i], lv) for lv in levels)
        order = lambda i: tuple(mag_order(v) if lv == LEVEL_OBJECTIVE else v.lower()
                                for lv, v in zip(levels, key(i)))
        # Two levels at most (macOS sidebars): every grouping level goes into one subject row
        self._group = {i: sb.header(v for v in key(i) if v != "unknown") for i in range(len(self.images))}
        heads: dict = {}
        folded = set(self._folded())
        for i in sorted(shown, key=lambda i: (order(i), not self._counted(i), self.images[i].marker,
                                              self.images[i].path.name)):
            g = self._group[i]
            parent = heads.get(g)
            if g and parent is None:
                parent = heads[g] = QTreeWidgetItem([g, ""])
                f = parent.font(0); f.setBold(True); parent.setFont(0, f)
                parent.setFlags(parent.flags() & ~Qt.ItemIsSelectable)
                self.tree.addTopLevelItem(parent)
            it = QTreeWidgetItem(["", ""])
            it.setData(0, Qt.UserRole, i)
            (parent.addChild(it) if parent else self.tree.addTopLevelItem(it))
            self._items[i] = it
            self.visible.append(i)
            self._refresh_item(i)
        self._heads = heads
        for g, h in heads.items():
            h.setExpanded(g not in folded or self._group.get(self.idx) == g)
        self._refresh_heads()
        gone = sorted({self._group[i] for i in range(len(self.images)) if i not in shown and self._group[i]}
                      - set(heads)) if mode == "open" else []
        self.hidden_note.setText(tr("{names} finished and not shown.", names=", ".join(gone[:3])
                                    + (f" +{len(gone) - 3}" if len(gone) > 3 else ""))
                                 + f' <a href="all">{tr("Show all images")}</a>')
        self.hidden_note.setVisible(bool(gone))
        self.filter_btn.setProperty("active", mode != "all" or bool(self.marker or self.mag_filter))
        self.filter_btn.style().unpolish(self.filter_btn); self.filter_btn.style().polish(self.filter_btn)
        self.tree.blockSignals(False)
        if self.idx in self._items:
            self.tree.setCurrentItem(self._items[self.idx])
        self._update_strip()

    def _refresh_heads(self) -> None:
        """Subject rows: finished of usable images, a bar under the name, a tick when all are done."""
        for g, h in getattr(self, "_heads", {}).items():
            done, n = sb.progress([i for i in range(len(self.images)) if self._group.get(i) == g], self._side)
            h.setText(1, f"{done}/{n} ✓" if n and done >= n else f"{done}/{n}")
            h.setForeground(1, QColor(T()["state_finished" if n and done >= n else "fg_muted"]))
            h.setData(0, sb_PROGRESS, (done, n))

    def _folded(self) -> list:
        return (_recall("sidebar_folded") or {}).get(self.study.file or "", []) if self.study else []

    def _fold(self, h, folded: bool) -> None:
        """Remember which subjects are folded, per study, on this computer."""
        if self.study is None or self.tree.signalsBlocked():
            return
        allf = _recall("sidebar_folded") or {}
        mine = set(allf.get(self.study.file or "", []))
        (mine.add if folded else mine.discard)(h.text(0))
        allf[self.study.file or ""] = sorted(mine)
        _remember(sidebar_folded=allf)

    # ── adapt / test sets and moving images (sidebar context menu) ──
    def _set_of(self, info) -> str:
        part = info.path.relative_to(info.folder).parts
        return part[0].lower() if len(part) > 1 and part[0].lower() in SETS else ""

    def _sets(self) -> bool:
        return any(self._set_of(info) for info in self.images)

    def _selected(self) -> list[int]:
        return sorted(int(it.data(0, Qt.UserRole)) for it in self.tree.selectedItems()
                      if it.data(0, Qt.UserRole) is not None)

    def _tree_menu(self, pos) -> None:
        it = self.tree.itemAt(pos)
        if it is None or it.data(0, Qt.UserRole) is None:
            return
        if not it.isSelected():
            self.tree.clearSelection(); it.setSelected(True)
        sel = self._selected()
        menu = QMenu(self)
        menu.addAction(f"{len(sel)} image{'s' if len(sel) > 1 else ''} selected").setEnabled(False)
        menu.addSeparator()
        menu.addAction(tr("Image Quality…") + "\tQ", lambda: self.edit_quality(sel))
        menu.addAction(tr("Good"), lambda: self.set_quality(sel, "good"))
        menu.addAction(tr("Limited…"), lambda: self.edit_quality(sel, "limited"))
        menu.addAction(tr("Unusable…"), lambda: self.edit_quality(sel, "unusable"))
        menu.addSeparator()
        if self._sets():
            here = {self._set_of(self.images[i]) for i in sel}
            for name in SETS:
                a = menu.addAction(f"Move to {name}", lambda n=name: self._move_to_set(sel, n))
                a.setEnabled(here != {name})
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def _move(self, moves: list) -> None:
        """moves: (index, new folder, new path). Reloads the study's images afterwards."""
        cur = self.images[self.idx].path if self.idx >= 0 else None
        gone = {self.images[i].path for i, _, _ in moves}
        errors = []
        for i, folder, new in moves:
            info = self.images[i]
            try:
                move_image(info.folder, info.path, folder, new)
            except OSError as e:
                errors.append(f"{info.path.name}: {e}")
        if errors:
            QMessageBox.warning(self, "Not moved", "\n".join(errors))
        pos = self.visible.index(self.idx) if self.idx in self.visible else 0
        after = [self.images[i].path for i in self.visible[pos:] + self.visible[:pos][::-1]
                 if self.images[i].path not in gone]
        self.images = self.study.images()
        self.idx = -1
        self._build_tree()
        paths = [info.path for info in self.images]
        target = cur if cur in paths else next((p for p in after if p in paths), None)
        if target is not None:
            self.go_to(paths.index(target))

    def _move_to_set(self, sel: list[int], name: str) -> None:
        moves = []
        for i in sel:
            info = self.images[i]
            if self._set_of(info) == name:
                continue
            rel = info.path.relative_to(info.folder)
            rel = rel.relative_to(rel.parts[0]) if self._set_of(info) else Path(rel.name)
            moves.append((i, info.folder, info.folder / name / rel))
        self._move(moves)

    def _status_of(self, i: int) -> str:
        info = self.images[i]
        if str(info.path) in self.failed:
            return ST_ERR
        if str(info.path) in self.running:
            return ST_RUN
        if Review.load(info.folder, info.path).reviewed:
            return ST_DONE
        return ST_SEG if has_cellpose_cache(info.folder, info.path, self.study.settings.cellpose) else ST_WAIT

    def _save_progress(self) -> None:
        if self.study is not None and self.study.file:
            save_progress(self.study.file, len(self._reviewed), len(self.images))

    def _refresh_item(self, i: int) -> None:
        it = self._items.get(i)
        if it is None:
            return
        info = self.images[i]
        st = self._status_of(i)
        if (st == ST_DONE) != (i in self._reviewed):
            (self._reviewed.add if st == ST_DONE else self._reviewed.discard)(i)
            self._save_progress()
        rv = Review.load(info.folder, info.path)
        sun = "  ☀︎" if rv.display else ""
        noted = "  ❝" if rv.note or rv.notes or rv.marks else ""
        old = self._is_outdated(rv)
        off = not is_counted(info, rv, self.study.settings)
        t = T()
        started = st in (ST_SEG, ST_WAIT) and bool(rv.decisions)
        self._side[i] = (sb.HIDDEN if off else sb.FINISHED if st == ST_DONE else
                         sb.STARTED if started else sb.OPEN)
        # the shape says the state, the colour only supports it (mockup sidebar.html)
        name, col = {ST_WAIT: ("st_wait", "fg_muted"), ST_RUN: ("st_run", "accent_warn"), ST_SEG: ("st_wait", "fg_secondary"),
                     ST_DONE: ("st_done", "state_finished"), ST_ERR: ("st_err", "accent_error")}[st]
        if started:
            name, col = "st_run", "accent_primary"
        from .icons import icon
        it.setIcon(0, icon("st_off" if off else name, t["fg_muted" if off else col], 14))
        g = self._group.get(i, "")
        it.setText(0, f"{sb.short_name(info.path.stem, g.split(', ')) if g else info.path.name}{sun}{noted}")
        f = it.font(0); f.setStrikeOut(off); it.setFont(0, f)
        it.setForeground(0, QColor(T()["fg_muted"]) if off else QColor(self.palette().text().color()))
        what = {ST_WAIT: "Not segmented", ST_RUN: "Running", ST_SEG: "Started" if started else "Segmented",
                ST_DONE: "Reviewed", ST_ERR: "Failed"}[st] + (", hidden: not counted (E)" if off else "")
        if old:
            from ..i18n import tr
            what += "\n" + tr(OUTDATED_HINT)
        it.setToolTip(0, f"{what}\n{self.failed.get(str(info.path), str(info.path))}")
        cls = image_class(info, rv, self.study.settings)
        it.setText(1, cls if self.study.settings.classify_folders else info.marker)
        if cls:
            it.setForeground(1, QColor(T()[{"include": "state_finished", "maybe": "accent_warn"}.get(cls, "fg_muted")]))
        if old:                             # in the narrow right column: never cut off like a suffix
            it.setText(1, f"⟲ {it.text(1)}".strip()); it.setForeground(1, QColor(T()["accent_warn"]))
            it.setToolTip(1, it.toolTip(0))
        if self._heads:                          # one image changed: its subject's count and bar too
            self._refresh_heads(); self._update_strip()

    def _tree_changed(self, cur, _prev) -> None:
        if cur is None:
            return
        i = cur.data(0, Qt.UserRole)
        if i is not None and i != self.idx:
            self.load(int(i))

    def go(self, step: int) -> None:
        if not self.visible:
            return
        pos = self.visible.index(self.idx) if self.idx in self.visible else -1
        self.go_to(self.visible[max(0, min(len(self.visible) - 1, pos + step))])

    def go_to(self, i: int) -> None:
        if i in self._items:
            self.tree.setCurrentItem(self._items[i])
        else:
            self.load(i)

    def load(self, i: int) -> None:
        if getattr(self, "card_c", None) is not None:
            self.card_c.hide(); self.card_c.link.hide(); self.card_c.k = -1; self._new_circle = -1
        self.idx = i
        info = self.images[i]
        self.img = load_image(info.path)
        self.review = Review.load(info.folder, info.path)
        self._update_strip()
        self._take_pale(info)
        self.undo_stack.clear()
        self.selected = 0
        self.sel_prop = -1
        self._set_enabled(True)
        m = info.meta
        bits = [f"{ROLE_LABELS[k].lower()}: {m[k]}" for k in META_ROLES if m.get(k)]
        self._crumb_full = info.path.name
        self.crumb.setToolTip("\n".join([info.path.name, ", ".join(bits)]).strip()); self._fit_head()
        self._recompute(fit=True)
        if not self.unsegmented and not self.review.workflow:      # first time with this workflow
            self.review.workflow = self._workflow_now()
            if self.review.workflow:
                self.review.save(info.folder, info.path)
        self._mark_edge()
        self.set_round(self._auto_round())

    # ── analysis / redraw ───────────────────────────────────
    def _recompute(self, fit: bool = False) -> None:
        if self.img is None:
            return
        info = self.images[self.idx]
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            cp = cached_cellpose(info.folder, info.path, self.study.settings.cellpose)
            # not segmented yet: no contours at all (no OD-threshold stand-in)
            self.unsegmented = cp is None
            if cp is None:
                cp = np.zeros(self.img.shape[:2], np.int32)
            self.result = analyze(info.folder, info.path, self.img, self.study.settings, self.review, cp)
            if self.result.pins_changed:
                self.review.save(info.folder, info.path)
            self._annotate_rims()
        finally:
            QApplication.restoreOverrideCursor()
        if self.selected and self._row(self.selected) is None:
            self.selected = 0
        if not self.selected and self.result.rows:
            self.selected = self.result.rows[0]["cell"]
        self._render_base(fit)
        self.view.set_cells(self.result.labels, self.result.rows, self.selected)
        self.view.set_marks(self.review.marks)
        self._fill_comments()
        self._draw_fields()
        self._sync_controls()
        self._fill_table()
        self._update_detail()
        self._update_status()
        self._update_review()

    def _draw_fields(self) -> None:
        cm = self.result.cells.get(self.selected)
        r = self._row(self.selected)
        if self._per_image():                      # one set for the whole image: always shown
            pts = self.result.image_fields or []
        else:
            pts = cm.fields if cm is not None and r and r["status"] != "discarded" else []
        self.view.set_fields(pts, self.study.settings.i0_field_size)

    def _render_base(self, fit: bool = False) -> None:
        self.view.set_pixmap(self._base(self.view_mode), fit=fit)
        if self.split_on:
            self.view2.set_pixmap(self._base(self.split_combo.currentData()))
            self._link(self.view, self.view2)
        self._label_panes()

    def _base(self, mode: str) -> np.ndarray:
        """The picture for a view mode (display only, never measured)."""
        rgb = self._contrast_image() if mode == "contrast" and self.img is not None else None
        if rgb is not None:
            pass
        elif mode in ("rgb", "contrast") or self.result is None:      # enhanced view not prepared: original
            rgb = self.img.astype(np.uint8)
            if self.review.display:                       # brightness/contrast/gamma: view only
                from .. import display_adjust as da
                adj = da.apply(rgb.astype(np.float32) / 255.0, self.review.display)
                rgb = (adj * 255.0 + 0.5).astype(np.uint8)
        else:
            if mode == "dab":
                ch = self.result.stains[..., 1]
            else:
                i0 = float(np.median(self.result.gray))
                ch = -np.log10(np.clip(self.result.gray, 1, None) / i0)
            v = np.clip(ch / OD_DISPLAY_MAX, 0, 1)
            from matplotlib import colormaps
            if mode == "dab":
                g = (255 * (1 - v)).astype(np.uint8)
                rgb = np.stack([g, g, g], axis=-1)
            else:
                rgb = (colormaps["magma_r"](v)[..., :3] * 255).astype(np.uint8)
        return rgb

    # ── split view ──────────────────────────────────────────
    def toggle_split(self) -> None:
        """V: the image twice, side by side, zoom and pan linked; right side Grey OD by default."""
        self.split_on = not self.split_on
        _remember(split=self.split_on)
        self.rail.buttons["split"].setChecked(self.split_on)
        self.view2.setVisible(self.split_on); self.split_combo.setVisible(self.split_on)
        self.view.twin = self.view2 if self.split_on else None
        if self.split_on and self.result is not None:
            v2 = self.view2
            v2.set_pixmap(self._base(self.split_combo.currentData()))
            v2.set_cells(self.result.labels, self.result.rows, self.selected)
            v2.set_marks(self.review.marks)
            v2.set_proposals((self.review.proposals or []) if self.round >= 2 and self._pale_round() else [], self.sel_prop)
            v2.set_contours_visible(self.view.contours_visible); v2.set_fields_visible(self.view.fields_visible)
            v2.set_fill(self.view.fill_kept, self.view.fill_alpha)
            self._draw_fields()
            QTimer.singleShot(0, lambda: self._link(self.view, self.view2))   # after the layout gave it its size
        self._label_panes()

    def _split_mode_changed(self) -> None:
        _remember(split_mode=self.split_combo.currentData())
        if self.split_on and self.img is not None:
            self.view2.set_pixmap(self._base(self.split_combo.currentData()))
            self._label_panes()

    def _link(self, a, b) -> None:
        """Both sides show the same spot at the same zoom."""
        if not self.split_on or self._linking:
            return
        self._linking = True
        try:
            b._apply_view(*a._view)
        finally:
            self._linking = False

    def _label_panes(self) -> None:
        names = dict(VIEWS)
        for lb, mode in zip(self.pane_labels, (self.view_mode, self.split_combo.currentData())):
            lb.setText(names.get(mode, mode)); lb.adjustSize(); lb.setVisible(self.split_on)

    def _sync_controls(self) -> None:
        r = self.result
        own = self.review.method is not None or self.review.threshold is not None
        for w, fn in ((self.method_combo, lambda: self.method_combo.setCurrentIndex(
                          self.method_combo.findData(self.review.method or self.study.settings.method))),
                      (self.thr_spin, lambda: self.thr_spin.setValue(r.threshold)),
                      (self.cb_only_this, lambda: self.cb_only_this.setChecked(own))):
            w.blockSignals(True); fn(); w.blockSignals(False)
        self.banner.setText("Not segmented yet – File › Segmentation …"
                            if self.unsegmented else r.note)
        if not self.unsegmented and self._is_outdated(self.review):
            from ..i18n import tr
            self.banner.setText((self.banner.text() + "  " + tr(OUTDATED_HINT)).strip())
        info = self.images[self.idx] if 0 <= self.idx < len(self.images) else None
        if not self.unsegmented and info is not None and is_stale(info.folder, info.path, self.study.settings.cellpose):
            from ..i18n import tr
            self.banner.setText((tr(OLDER_SEG_HINT) + "  " + self.banner.text()).strip())
        self._quality_banner()
        self._done_text()

    def _fill_table(self) -> None:
        rows = self.result.rows
        n = {k: 0 for k in ("confirmed", "kept", "warn", "excluded", "discarded")}
        for r in rows:
            n[state_of(r)] += 1
        label = {"confirmed": "confirmed", "kept": "open", "warn": "I₀ warning", "excluded": "excluded",
                 "discarded": "discarded"}
        todo = n["confirmed"] + n["kept"] + n["warn"]
        self.img_name.setText(self.images[self.idx].path.name if self.idx >= 0 else "")
        self.img_done.setText(f"{n['confirmed']} / {todo} confirmed" if todo else "")
        self.progress.setRange(0, max(todo, 1)); self.progress.setValue(n["confirmed"])
        self.summary.setText("  ".join(chip(f"{n[k]} {label[k]}", k) for k in n if n[k]))
        self.b_confirm_all.setEnabled(n["kept"] > 0)
        self.tabs["list"].setText(f"List {len(rows)}")
        counts = {"all": len(rows), "open": n["kept"], "warn": n["warn"], "confirmed": n["confirmed"],
                  "discarded": n["discarded"], "marked": sum(bool(r.get("rim_marked")) for r in rows)}
        for key, b in self.list_chips.items():
            b.setText(f"{tr(LIST_FILTERS[key])} {counts[key]}"); b.setChecked(key == self.list_filter)
            b.setVisible(key != "marked" or counts[key] > 0 or self.list_filter == key)
        blind = self._blind()
        self.table.blockSignals(True)
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        t = T()
        colors = {"discarded": QColor(t["fg_muted"]), "excluded": QColor(t["accent_warn"]),
                  "warn": QColor(t["accent_warn"]), "confirmed": QColor(t["state_finished"])}
        shown = {"open": "kept"}
        for i, r in enumerate(rows):
            hint = []
            if r["manual"]: hint.append("drawn")
            if r["edge_cell"]: hint.append("image edge")
            if r["debris_suspect"]: hint.append("Debris?")
            if r.get("positive") is not None: hint.append("pos" if r["positive"] else "neg")
            if r["reason"] and r["status"] != "discarded": hint.append(r["reason"])
            if r.get("has_note"): hint.insert(0, "❝")
            if r.get("rim_marked"):
                hint.append(tr("knee, trimmed") if r.get("rim_trim") else tr("knee"))
            state = state_of(r)
            vals = {**r, "note": ", ".join(hint), "status": {"kept": "open", "warn": "I₀ warning"}.get(state, state)}
            for c, (key, _) in enumerate(COLUMNS):
                v = vals[key]
                if v is None or (blind and key == "od"):
                    text = "–"
                elif key == "od":
                    text = f"{v:.4f}"
                elif key == "i0":
                    text = f"{v:.1f}"
                else:
                    text = str(v)
                it = SortItem(text)
                it.setData(Qt.UserRole, r["cell"])
                it.setData(Qt.UserRole + 1, v if isinstance(v, (int, float)) else text)
                if state in colors:
                    it.setForeground(colors[state])
                self.table.setItem(i, c, it)
        self.table.setSortingEnabled(True)
        want = shown.get(self.list_filter, self.list_filter)
        self.table.clearSelection()
        for row in range(self.table.rowCount()):
            cid = self.table.item(row, 0).data(Qt.UserRole)
            r = self._row(cid)
            self.table.setRowHidden(row, want != "all" and (not r.get("rim_marked") if want == "marked"
                                                             else state_of(r) != want))
            if cid == self.selected:
                self.table.selectRow(row)
        self.table.blockSignals(False)

    def _set_list_filter(self, key: str) -> None:
        self.list_filter = key
        if self.result:
            self._fill_table()

    def show_tab(self, key: str, remember: bool = True) -> None:
        self.pages.setCurrentIndex(list(self.tabs).index(key))
        self.tabs[key].setChecked(True)
        if remember:
            _remember(tab=key)

    def _contour_dialog(self) -> None:
        self.contour_dlg.exec()

    def _row(self, cid: int) -> dict | None:
        return next((r for r in self.result.rows if r["cell"] == cid), None) if self.result else None

    def _update_detail(self) -> None:
        r = self._row(self.selected)
        self.b_discard.setEnabled(r is not None)
        self.b_confirm.setEnabled(bool(r and r["status"] == STATUS_KEPT))
        self.b_confirm.setText("Undo Confirm (C)" if r and r.get("confirmed") else "Confirm (C)")
        self.b_note.setEnabled(r is not None)
        self.b_redraw.setEnabled(r is not None or self._per_image())
        self.b_redraw.setText("New image I₀ fields (R)" if self._per_image() else "New I₀ Fields (R)")
        self.b_delete.setVisible(bool(r and r["manual"]))      # only a contour drawn by hand
        if r is None:
            self.panel.show_cell(None)
            return
        self.b_discard.setText("Restore (X)" if r["status"] == "discarded" else "Discard (X)")
        self.panel.show_cell(r, self.result.cells.get(r["cell"]), self.result.gray,
                             self.result.labels, self.study.settings,
                             note=self.review.notes.get(str(r["cell"]), ""),
                             knee=self._knee_of(r), blind=self._blind())
        self.panel.show_object(self._object_lines(r))

    def _update_status(self) -> None:
        if not self.images:
            self.status.setText("")
            return
        pend = self.worker.pending() + len(self.running)
        cp = f"Segmentation: {pend} to go" if pend else ""
        pos = self.visible.index(self.idx) + 1 if self.idx in self.visible else 0
        rows = self.result.rows if self.result else []
        kept = sum(r["status"] == STATUS_KEPT for r in rows)
        conf = sum(bool(r.get("confirmed")) for r in rows)
        nouns = "nuclei" if self.study and self.study.target == TARGET_NUCLEUS else "cells"
        self.status.setText(f"Image {pos}/{len(self.visible)}, {conf}/{kept} {nouns} confirmed" + (f", {cp}" if cp else ""))

    # ── review edits ────────────────────────────────────────
    def _edit(self, fn) -> None:
        info = self.images[self.idx]
        self.undo_stack.append(copy.deepcopy(self.review))
        fn(self.review)
        self.review.save(info.folder, info.path)
        self._recompute()
        self._refresh_item(self.idx)

    def undo(self) -> None:
        if self.undo_stack:
            k = self.card_c.k
            info = self.images[self.idx]
            props = self.review.proposals
            self.review = self.undo_stack.pop()
            if self.review.proposals is None:
                self.review.proposals = props
            self.review.save(info.folder, info.path)
            self._recompute()
            self._refresh_item(self.idx)
            if 0 <= k < len(self.review.marks):             # an open card shows the restored entry
                self.edit_mark(k)
            elif k >= 0:
                self.card_c.hide(); self.card_c.link.hide(); self.card_c.k = -1

    def select_cell(self, cid: int) -> None:
        self.selected, self.sel_prop = cid, -1
        if self.result:
            self.view.restyle(self.result.rows, cid)
            self._draw_fields()
            self._fill_table()
            self._update_detail()
            self._update_review()

    def _table_selection(self) -> None:
        items = self.table.selectedItems()
        if items:
            cid = items[0].data(Qt.UserRole)
            self.select_cell(cid)
            r = self._row(cid)
            if r:
                self.view.zoom_to(r["x"], r["y"], 300)

    # ── knee (spec 003 §2a) ─────────────────────────────────
    def _annotate_rims(self) -> None:
        """Marked = the study's knee rule on the stored continuous values; the choice is the review's."""
        from ..analysis import pixel_size
        from ..measures.rim import has_knee
        ps = pixel_size(self.study.settings, self.images[self.idx].path) or 1.0
        on = "radial_rim" in self.study.measures
        auto = "trim" if self.study.rim.get("action") == "trim" else "keep"
        for r in self.result.rows:
            choice = (self.review.objects.get(str(r["cell"])) or {}).get("contour_choice")
            r["rim_marked"] = on and has_knee(r, self.study.rim)
            r["rim_width_px"] = r.get("rim_width_um", 0.0) / ps
            r["rim_trim"] = r["rim_marked"] and (choice or auto) == "trim"

    def _knee_of(self, r: dict) -> dict | None:
        if not r.get("rim_marked"):
            return None
        from scipy import ndimage as ndi
        from ..analysis import pixel_size
        from ..measures import Ctx, run
        cid, lab = r["cell"], self.result.labels
        cm = self.result.cells.get(cid)
        sl = ndi.find_objects((lab == cid).astype(np.uint8))[0]
        ps = pixel_size(self.study.settings, self.images[self.idx].path)
        v = run(Ctx(gray=self.result.gray[sl], i0=cm.i0, pixel_size=ps), lab[sl] == cid,
                ["area", "od_mean", "radial_rim"], self.study.rim)
        a = "area_um2" if ps else "area_px2"
        return {"width": r["rim_width_um"], "radius": r.get("rim_radius_um"), "slope": r["rim_slope_pct_per_um"],
                "threshold": self.study.rim["threshold_pct_per_um"], "od": v.get("od_mean"),
                "od_trim": v.get("od_mean_trim"), "area": v.get(a), "area_trim": v.get(a + "_trim"),
                "unit": "µm²" if ps else "px²", "trim": r["rim_trim"], "action": self.study.rim.get("action", "mark")}

    def _object_lines(self, r: dict) -> list[tuple[str, str]]:
        """Inspector (spec 003 contract ui-stations): labels per group, found by, probability."""
        from ..export import judged
        from ..labels import groups, rule_value
        j = judged(self.review)
        o = j["objects"].get(str(r["cell"])) or {}
        blind, out = self._blind(), []
        for g in groups(self.study):
            if g["applies_to"] != "object":
                continue
            e = j["labels"].get(g["key"], {}).get(str(r["cell"])) or {}
            mine = (e.get("by") or {}).get(OWNER)
            rule = None if blind else rule_value(g, {"od_mean": r.get("od")})
            parts = ([tr("rule {v}", v=rule)] if rule else []) + ([tr("you {v}", v=mine["value"])] if mine else [])
            out.append((g["label"], ", ".join(parts) or "–"))
        found = o.get("found_by") or (["drawn"] if r["manual"] else [self.study.settings.cellpose.model])
        out.append((tr("Found by"), ", ".join(found)))
        if o.get("probability") is not None:
            out.append((tr("Probability"), f"{o['probability']:.2f}"))
        return out

    def toggle_trim(self) -> None:
        """T: count the trimmed contour of a nucleus with a knee, or the whole one again."""
        r = self._row(self.selected) if self.result else None
        if not r or not r.get("rim_marked"):
            self.statusBar().showMessage(tr("No knee at this nucleus."), 3000)
            return
        cid, new = r["cell"], "keep" if r["rim_trim"] else "trim"
        def f(rv):
            o = rv.objects.setdefault(str(cid), {"type": self.study.object_type,
                                                 "origin": "drawn" if r["manual"] else "model", "found_by": []})
            o["contour_choice"] = new
        self._edit(f)

    def _blind(self) -> bool:
        """Blind study: measures and rule values hidden until the image is finished."""
        return bool(self.study.blind and not self.review.reviewed)

    # ── image quality (spec 003, replaces “Sort out…”) ─────
    def edit_quality(self, sel: list[int], preset: str | None = None) -> None:
        from .quality import QualitySheet
        if not sel:
            return
        first = self.images[sel[0]]
        rv0 = self.review if sel[0] == self.idx else Review.load(first.folder, first.path)
        q = rv0.image_labels.get("quality") or {}
        name = first.path.stem if len(sel) == 1 else tr("{n} images", n=len(sel))
        dlg = QualitySheet(self, name, preset or QUALITY_OF.get(rv0.classification, ""), q.get("reason") or "",
                           q.get("note") or "")
        if dlg.exec():
            self.set_quality(sel, *dlg.result_value())

    def set_quality(self, sel: list[int], value: str, reason: str = "", note: str = "") -> None:
        """good / limited / unusable ('' = none) with reason and note, for the images in sel."""
        def f(rv):
            rv.classification = CLASSIFICATION_OF.get(value, "")
            rv.counted = None                           # quality decides whether it counts
            q = rv.image_labels.setdefault("quality", {"by": {}, "final": None})
            q["reason"], q["note"] = (reason or None), (note or None)
        for i in sel:
            if i == self.idx:
                self._edit(f)
            else:
                info = self.images[i]
                rv = Review.load(info.folder, info.path); f(rv); rv.save(info.folder, info.path)
                self._refresh_item(i)
        self._quality_banner()

    def _quality_banner(self) -> None:
        q = self.review.image_labels.get("quality") or {}
        val = QUALITY_OF.get(self.review.classification)
        if val == "unusable":
            reason = tr(q.get("reason") or "").lower()
            self.banner.setText(tr("Unusable: {r}. Change with Q.", r=reason) if reason
                                else tr("Unusable. Change with Q."))
        # greyed: it stays in the study, counts nowhere (a veil over the image, under the contours)
        veil = getattr(self, "_veil", None)
        if veil is not None and veil.scene() is self.view.scene():
            self.view.scene().removeItem(veil)
        self._veil = None
        if val == "unusable":
            c = QColor(T()["panel_bg"]); c.setAlphaF(0.6)
            self._veil = self.view.scene().addRect(self.view.scene().sceneRect(), Qt.NoPen, c)
            self._veil.setZValue(1.5)

    def _decide(self, val: str) -> None:
        """C / X / U on the selected nucleus (or pale candidate). The same key again takes
        a decision back. Round 1 then goes on to the next open nucleus."""
        if self.sel_prop >= 0 and self.review.proposals:
            i = self.sel_prop
            self._edit(lambda rv: pale.decide(rv, i, val, MANUAL_ID_BASE))
            if self.round != 2:
                self._update_review(); return
            nxt = pale.next_open(self.review.proposals, i)
            if nxt >= 0:
                self.select_proposal(nxt, center=True)
            else:                               # round 2 done: on to the whole image
                self.sel_prop = -1
                self.set_round(3)
            return
        r = self._row(self.selected)
        if not r:
            return
        cid = r["cell"]
        again = (dc.value(self.review, cid) == val if val == dc.UNSURE
                 else cid in (self.review.discarded if val == dc.NOT_NUCLEUS else self.review.confirmed))
        self._edit(lambda rv: dc.undo(rv, cid) if again else dc.decide(rv, cid, val))
        if not again and self.round == 1:
            done, total = self._round_counts()[1]
            if done >= total:                   # round 1 done: on to the pale nuclei (or round 3)
                self.set_round(2)
            else:
                self.next_nucleus()

    def approve(self) -> None:
        self._decide(pale.NUCLEUS)

    def reject(self) -> None:
        self._decide(dc.NOT_NUCLEUS)

    def mark_unsure(self) -> None:
        self._decide(dc.UNSURE)

    def delete_key(self) -> None:
        """Del: a contour drawn by hand goes; any other nucleus is rejected."""
        r = self._row(self.selected)
        if r and r["manual"] and self.sel_prop < 0:
            self.delete_manual()
        else:
            self.reject()

    def _open_cells(self, with_warning: bool = True) -> list[int]:
        return [r["cell"] for r in self.result.rows if r["status"] == STATUS_KEPT and not r.get("confirmed")
                and (with_warning or not r.get("i0_warning"))]

    def confirm_all_open(self) -> None:
        """Every open cell without an I₀ warning – those need a look, one by one."""
        open_ = self._open_cells(with_warning=False) if self.result else []
        if open_:
            self._edit(lambda rv: [dc.decide(rv, c, pale.NUCLEUS) for c in open_])

    def add_mark(self, x: float, y: float, r: float) -> None:
        """Tool Note next to the cells: a comment circle anywhere in the image, its card open to write."""
        if self.result is None:
            return
        mark = {"x": round(x, 1), "y": round(y, 1), "r": round(r, 1), "text": "", "thread": []}
        self._edit(lambda rv: rv.marks.append(mark))
        self._new_circle = len(self.review.marks) - 1
        self.edit_mark(self._new_circle)

    def edit_mark(self, k: int) -> None:
        """The number on a circle (any tool) or the circle (tool Note): its comments beside it."""
        from ..comments import whoami
        if 0 <= k < len(self.review.marks):
            self.card_c.show_for(k, self.review.marks[k], whoami()[1])

    def _me(self) -> tuple[str, str]:
        from ..comments import whoami
        name, uid = whoami()
        return (_recall("user_name") or name).strip() or name, uid

    def _comment_change(self, fn) -> None:
        k = self.card_c.k
        if 0 <= k < len(self.review.marks):
            self._edit(lambda rv: fn(rv.marks[k]))
            self.edit_mark(k)

    def _comment_send(self, text: str) -> None:
        from datetime import datetime
        from .. import comments as cm
        name, uid = self._me()
        self._new_circle = -1
        self._comment_change(lambda m: cm.add(m, text, name, uid, datetime.now().isoformat(timespec="seconds")))

    def _comment_edit(self, i: int, text: str) -> None:
        from datetime import datetime
        from .. import comments as cm
        uid = self._me()[1]
        self._comment_change(lambda m: cm.edit(m, i, text, uid, datetime.now().isoformat(timespec="seconds")))

    def _comment_delete(self, i: int) -> None:
        """No question: ⌘Z brings it back."""
        from .. import comments as cm
        self._comment_change(lambda m: cm.delete(m, i))
        self.banner.setText(tr("Comment deleted. ⌘Z brings it back."))

    def _circle_delete(self) -> None:
        k = self.card_c.k
        self.card_c.hide(); self.card_c.link.hide(); self.card_c.k = -1
        if 0 <= k < len(self.review.marks):
            self._edit(lambda rv: rv.marks.pop(k))
            self.banner.setText(tr("Circle deleted. ⌘Z brings it back."))

    def _comment_closed(self, k: int) -> None:
        from .. import comments as cm
        if k == self._new_circle and 0 <= k < len(self.review.marks) and not cm.thread(self.review.marks[k]):
            self.undo()                     # drawn, nothing written: as if never drawn
        self._new_circle = -1

    def _fill_comments(self) -> None:
        """Notes tab: the image's note, its comment circles, the cells' notes – a click jumps there."""
        from ..comments import all_text
        _clear_layout(self.notes_l)
        rv = self.review
        cell_notes = [(int(k), t) for k, t in rv.notes.items() if t.strip()]
        def section(title: str) -> None:
            self.notes_l.addWidget(QLabel(f"<b>{title}</b>", objectName="caption"))
        def entry(text: str, tip: str, on_click) -> None:
            b = QPushButton(text); b.setToolTip(tip); b.clicked.connect(on_click)
            b.setStyleSheet("text-align: left; padding: 6px 8px;")
            self.notes_l.addWidget(b)
        if rv.note:
            section("This image")
            entry(f"❝  {rv.note.splitlines()[0][:70]}", rv.note, lambda: self.edit_note(0))
        if rv.marks:
            section("Circles in the image")
            for k, m in enumerate(rv.marks):
                first = m.get("text", "").splitlines()[0][:60] if m.get("text") else ""
                entry(f"{k + 1}, {first}", all_text(m),
                      lambda _=False, m=m: self.view.zoom_to(m["x"], m["y"], 4 * m["r"] + 80))
        if cell_notes:
            section(f"{self.panel.noun}s" if self.panel.noun == "Cell" else "Nuclei")
            for cid, t in sorted(cell_notes):
                entry(f"#{cid}, {t.splitlines()[0][:60]}", t, lambda _=False, c=cid: self._jump_to(c))
        if not (rv.note or rv.marks or cell_notes):
            self.notes_l.addWidget(QLabel("No notes yet.", objectName="caption"))
        n = bool(rv.note) + len(rv.marks) + len(cell_notes)
        self.tabs["notes"].setText(f"Notes {n}" if n else "Notes")

    def _jump_to(self, cid: int) -> None:
        r = self._row(cid)
        if r:
            self.select_cell(cid)
            self.view.zoom_to(r["x"], r["y"], 300)
            self.show_tab("cell")

    def edit_note(self, cid: int) -> None:
        """N / tool 3: the remark of a cell, or of the whole image when no cell is hit."""
        if self.result is None:
            return
        r = self._row(cid) if cid else None
        title = f"Note, {self.panel.noun} #{cid}" if r else "Note, this image"
        old = self.review.notes.get(str(cid), "") if r else self.review.note
        text = edit_note(self, title, old)
        if text is None or text == old:
            return
        def fn(rv: Review):
            if not r:
                rv.note = text
            elif text:
                rv.notes[str(cid)] = text
            else:
                rv.notes.pop(str(cid), None)
        if r:
            self.selected = cid
        self._edit(fn)

    def _per_image(self) -> bool:
        return self.study is not None and self.study.settings.i0_scope == I0_PER_IMAGE

    def redraw_fields(self) -> None:
        r = self._row(self.selected)
        if not r and not self._per_image():
            return
        key = IMAGE_KEY if self._per_image() else str(r["cell"])
        def fn(rv: Review):
            rv.i0_fields.pop(key, None)
            rv.i0_auto.pop(key, None)
            rv.i0_seed[key] = int(rv.i0_seed.get(key, 0)) + 1
        self._edit(fn)

    def _i0_target(self) -> tuple[list, str] | None:
        """The I₀ fields being dragged: the image's, or the selected cell's (None: no cell selected)."""
        if self._per_image():
            return [list(p) for p in (self.result.image_fields or [])], IMAGE_KEY
        r = self._row(self.selected)
        if not r:
            QMessageBox.information(self, "I₀ field", "Select a cell first, then drag its fields.")
            return None
        cm = self.result.cells.get(r["cell"])
        return [list(p) for p in (cm.fields if cm else [])], str(r["cell"])

    def move_i0_field(self, k: int, x: float, y: float) -> None:
        """Select on a shown field: field k dragged to x, y."""
        t = self._i0_target()
        if t is None or not 0 <= k < len(t[0]):
            return
        fields, key = t
        fields[k] = [round(x, 1), round(y, 1)]
        self._edit(lambda rv: rv.i0_fields.__setitem__(key, fields))

    def add_manual(self, pts: list) -> None:
        """You drew it, so it is a nucleus: confirmed at once (round 3 keeps the pen)."""
        def fn(rv: Review):
            rv.manual.append([[round(x, 1), round(y, 1)] for x, y in pts])
            dc.decide(rv, MANUAL_ID_BASE + len(rv.manual) - 1, pale.NUCLEUS, by="drawn")
        self.selected, self.sel_prop = MANUAL_ID_BASE + len(self.review.manual), -1
        self._edit(fn)
        if self.round != 3:
            self.set_tool(TOOL_SELECT)

    def delete_manual(self) -> None:
        r = self._row(self.selected)
        if not (r and r["manual"]):
            return
        k = r["cell"] - MANUAL_ID_BASE
        cid = r["cell"]
        def fn(rv: Review):
            rv.manual.pop(k)
            # later drawn cells shift down one id
            rv.discarded = [d if d < cid else d - 1 for d in rv.discarded if d != cid]
            rv.confirmed = [d if d < cid else d - 1 for d in rv.confirmed if d != cid]
            for p in rv.proposals or []:            # a pale nucleus taken back was not one
                c = p.get("cell")
                if c == cid:
                    p["state"], p["cell"] = "rejected", None
                elif c and c > cid:
                    p["cell"] = c - 1
            for store in (rv.i0_fields, rv.i0_seed, rv.i0_auto, rv.decisions, rv.notes):
                moved = {}
                for key, v in store.items():
                    if not key.isdigit():               # "image": the per-image fields
                        moved[key] = v
                        continue
                    c = int(key)
                    if c == cid:
                        continue
                    moved[str(c - 1 if c > cid else c)] = v
                store.clear(); store.update(moved)
        self.selected = 0
        self._edit(fn)

    def toggle_reviewed(self) -> None:
        """The foot button on a finished image: take "reviewed" back."""
        if self.result is None:
            return
        if self.review.reviewed:
            self._edit(lambda rv: setattr(rv, "reviewed", False))
            self._update_study_button()
        else:
            self.enter_key()

    def enter_key(self) -> None:
        """Enter: rounds 1 and 2 go to the next round (open ones stay open); round 3 finishes
        the image and opens the next unfinished one. A finished image: just the next one."""
        if self.result is None:
            return
        if self.review.reviewed:
            self._next_unfinished(); return
        if self.round < 3:
            self.set_round(self.round + 1); return
        c = self._round_counts()
        left = (c[1][1] - c[1][0]) + ((c[2][1] - c[2][0]) if c[2] else 0)
        if left:
            box = QMessageBox(QMessageBox.Question, "Finish image",
                              f"{left} nuclei are still open. Open ones do not count, and training ignores them.",
                              parent=self)
            b_go = box.addButton("Go to the first open one", QMessageBox.AcceptRole)
            b_fin = box.addButton("Finish anyway", QMessageBox.DestructiveRole)
            box.addButton(QMessageBox.Cancel)
            box.exec()
            if box.clickedButton() == b_go:
                self.set_round(1 if c[1][0] < c[1][1] else 2); return
            if box.clickedButton() != b_fin:
                return
        self._edit(lambda rv: setattr(rv, "reviewed", True))
        self._update_study_button()
        self._next_unfinished()

    def _next_unfinished(self) -> None:
        """After finishing an image: on to the next open one (spec 003: automatically)."""
        self.next_open_image()

    def next_open_image(self) -> None:
        """⇧N: the next image neither finished nor hidden, first in this subject, then the next
        subject; crossing into another subject folds the finished one and says so above the image."""
        if not self.visible:
            return
        here = self.idx
        i, crossed = sb.next_open(self.visible, here, self._side, self._group)
        if i is None:
            self.status.setText(tr("All images are finished.")); return
        old = self._group.get(here, "")
        self.go_to(i)
        if crossed and old:
            done, n = sb.progress([k for k in self._group if self._group[k] == old], self._side)
            if n and done >= n and old in self._heads:
                self._heads[old].setExpanded(False)
            self.toast.show_text(tr("{old} finished. Continuing with {new}.", old=old, new=self._group.get(i, ""))
                                 if n and done >= n else tr("Continuing with {new}.", new=self._group.get(i, "")))
            self._toast_back = here

    def _back_from_toast(self) -> None:
        if getattr(self, "_toast_back", None) is not None and 0 <= self._toast_back < len(self.images):
            self.go_to(self._toast_back)

    def _update_strip(self) -> None:
        """The collapsed sidebar's ring and subject name follow the open image."""
        self._refresh_chain()
        if not hasattr(self, "badge"):
            return
        g = self._group.get(self.idx, "")
        done, n = sb.progress([k for k in self._group if self._group[k] == g], self._side) if g else (0, 0)
        self.badge.set(g, done, n)

    def _save_study(self) -> None:
        self.study.save()

    def _method_changed(self) -> None:
        m = self.method_combo.currentData()
        if self.cb_only_this.isChecked():
            self._edit(lambda rv: setattr(rv, "method", m))
        else:
            self.study.settings.method = m
            self._save_study()
            self._recompute()

    def _threshold_changed(self) -> None:
        t = round(self.thr_spin.value(), 4)
        if self.cb_only_this.isChecked():
            self._edit(lambda rv: setattr(rv, "threshold", t))
        else:
            self.study.settings.threshold = t
            self._save_study()
            self._recompute()

    def open_batch(self, preselect: list[str] | None = None) -> None:
        if self.study is None:
            return
        from .batch import BatchDialog
        dlg = BatchDialog(self, self.study, self.images, self.worker)
        if preselect is not None:
            dlg.preselect(preselect)
        dlg.finished.connect(lambda *_: self._build_tree())
        dlg.open()

    # ── tools / view ────────────────────────────────────────
    def set_tool(self, tool: str) -> None:
        self.rail.set_tool(tool)
        self.view.set_tool(tool)            # the right side of the split only selects and pans

    def set_view_mode(self, mode: str) -> None:
        self.view_mode = mode
        if mode != "contrast":
            self._plain_view = mode                  # K off goes back here, not always to the original
        self.rail.set_contrast(mode == "contrast")
        if self.img is not None:
            self._render_base()

    def _contrast_image(self) -> np.ndarray | None:
        """Display only, never measured. Prepared by File › Segmentation (~5 s an image); None = not yet."""
        info = self.images[self.idx]
        if getattr(self, "_contrast", (None,))[0] != info.path:
            self._contrast = (info.path, cached_contrast(info.folder, info.path))
        return self._contrast[1]

    def toggle_contrast(self) -> None:
        if self.view_mode == "contrast" and self.img is not None and self._contrast_image() is None:
            self._prepare_contrast()                 # showing the original as a stand-in: K means "compute it"
            return
        mode = getattr(self, "_plain_view", "rgb") if self.view_mode == "contrast" else "contrast"
        self.view_combo.setCurrentIndex(self.view_combo.findData(mode))
        if mode == "contrast":
            self._prepare_contrast()

    def _prepare_contrast(self) -> None:
        """Asked for by the user (K, the view menu): compute the enhanced view once, with a wait window,
        and keep it in the cache. Opening an image never computes it."""
        if self.img is None or self._contrast_image() is not None:
            return
        from PySide6.QtCore import QEventLoop
        from PySide6.QtWidgets import QProgressDialog
        from ..segment import save_contrast
        from .review_mode import Job
        info, img = self.images[self.idx], self.img
        dlg = QProgressDialog(tr("Preparing the enhanced view … about 5 s, once per image."), "", 0, 0, self)
        dlg.setWindowTitle(tr("Enhanced contrast")); dlg.setCancelButton(None)
        dlg.setWindowModality(Qt.WindowModal); dlg.setMinimumDuration(0); dlg.show()
        loop, err = QEventLoop(), []
        job = Job(lambda: save_contrast(info.folder, info.path, img), self)
        job.done.connect(lambda _r, e: (err.append(e), loop.quit()))
        job.start(); loop.exec(); job.wait()
        dlg.close()
        if err and err[0]:
            QMessageBox.warning(self, tr("Enhanced contrast"), err[0])
            return
        self._contrast = (None, None)
        if self.images[self.idx].path == info.path:
            self._render_base()

    def cycle_view(self) -> None:
        keys = [k for k, _ in VIEWS]
        self.view_combo.setCurrentIndex((keys.index(self.view_mode) + 1) % len(keys))

    # ── review mode: rounds ─────────────────────────────────
    def _queue(self) -> list[int]:
        """Round 1: the nuclei the models found, in reading order (drawn ones are decided already)."""
        rows = [{**r, "status": "kept"} for r in (self.result.rows if self.result else [])
                if not r["manual"] and not r.get("edge")]
        return rq.order(rows, "spatial")

    def _decided(self, cid: int) -> bool:
        """Unsure counts as decided: it does not come back (Finn, 2026-12-07)."""
        return (cid in self.review.confirmed or cid in self.review.discarded
                or dc.value(self.review, cid) == dc.UNSURE)

    def _props(self) -> list:
        """Pale candidates that take part (not cut off by the edge)."""
        return [p for p in (self.review.proposals or []) if not p.get("edge")]

    def _pale_round(self) -> bool:
        return pale_round(self.study.pipeline if self.study else None)

    def _round_counts(self) -> dict:
        ids = self._queue()
        props = self.review.proposals
        return {1: (sum(self._decided(c) for c in ids), len(ids)),
                2: None if props is None or not self._pale_round() else (sum(p["state"] != "" for p in self._props()), len(self._props())),
                3: None}

    def _auto_round(self) -> int:
        if self.review.reviewed or self.unsegmented:
            return 3 if self.review.reviewed else 1
        c = self._round_counts()
        if c[1][0] < c[1][1]:
            return 1
        if not self._pale_round():
            return 3
        return 2 if c[2] is None or c[2][0] < c[2][1] else 3

    def set_round(self, n: int) -> None:
        """1 on the original, 2 and 3 in the enhanced view; 3 with the pen."""
        if self.result is None:
            return
        if n == 2 and not self._pale_round():
            n = 3
        self.round = n
        self.view_combo.setCurrentIndex(self.view_combo.findData("rgb" if n == 1 else "contrast"))
        self.set_tool(TOOL_DRAW if n == 3 else TOOL_SELECT)
        if n == 2:
            if self.sel_prop < 0 and self.review.proposals:
                i = pale.next_open(self.review.proposals)
                if i >= 0:
                    self.select_proposal(i, center=True)
                    return
        elif n == 1:
            self.sel_prop = -1
            if self.selected not in self._queue() or self._decided(self.selected):
                self.next_nucleus()
                return
        else:
            self.sel_prop = -1
        self._update_review()

    def next_nucleus(self) -> None:
        """Space: the next open nucleus of the round."""
        if self.round == 2 and self.review.proposals:
            i = pale.next_open(self.review.proposals, self.sel_prop)
            if i >= 0 and i != self.sel_prop:
                self.select_proposal(i, center=True)
        elif self.round == 1:
            ids = self._queue()
            start = ids.index(self.selected) + 1 if self.selected in ids else 0
            nxt = next((c for c in ids[start:] + ids[:start] if not self._decided(c) and c != self.selected), None)
            if nxt is not None:
                self._goto_cell(nxt)
            else:
                self._update_review()

    def next_unsure(self) -> None:
        """Round 3: go through the nuclei marked unsure, one after the other."""
        rows = [r["cell"] for r in self.result.rows if r.get("unsure")] if self.result else []
        props = [i for i, p in enumerate(self.review.proposals or []) if p["state"] == dc.UNSURE and not p.get("edge")]
        items = [("c", c) for c in rows] + [("p", i) for i in props]
        if not items:
            return
        cur = ("p", self.sel_prop) if self.sel_prop >= 0 else ("c", self.selected)
        k = items.index(cur) + 1 if cur in items else 0
        kind, v = items[k % len(items)]
        if kind == "c":
            self._goto_cell(v)
        else:
            self.select_proposal(v, center=True)

    def back_nucleus(self) -> None:
        if self.round == 2 and self.review.proposals:
            props = self.review.proposals
            i = next((k for k in range(self.sel_prop - 1, -1, -1) if props[k]["state"] != "approved"), -1)
            if i >= 0:
                self.select_proposal(i, center=True)
        elif self.round == 1:
            ids = self._queue()
            if self.selected in ids and ids.index(self.selected) > 0:
                self._goto_cell(ids[ids.index(self.selected) - 1])

    def _centre(self, x: float, y: float) -> None:
        """A jump puts the nucleus in the middle; from the whole image it zooms in first."""
        if self.view.is_fit():
            self.view.zoom_to(x, y, 450)
        else:
            self.view.centerOn(x, y)

    def _goto_cell(self, cid: int) -> None:
        self.select_cell(cid)
        r = self._row(cid)
        if r:
            self._centre(r["x"], r["y"])

    def select_proposal(self, i: int, center: bool = False) -> None:
        self.sel_prop, self.selected = i, 0
        if self.result:
            self.view.restyle(self.result.rows, 0)
            self._draw_fields()
            self._update_detail()
        if center:
            d = self.review.proposals[i]
            self._centre(d["x"], d["y"])
        self._update_review()

    def _done_text(self) -> None:
        self.b_done.setText("↺ Undo Reviewed" if self.review.reviewed else
                            "Finish image (Enter)" if self.round == 3 else "Next round (Enter)")

    def _update_review(self) -> None:
        """Steps, pale candidates, nucleus card and pill after any change."""
        if self.result is None:
            return
        self._done_text()
        props = self.review.proposals or []
        self.steps.steps[2].setVisible(self._pale_round())
        self.steps.set(self.round, self._round_counts())
        self._fit_head()
        self.view.set_proposals(props if self.round >= 2 and self._pale_round() else [], self.sel_prop)
        on_prop = 0 <= self.sel_prop < len(props)
        show = not on_prop and (self.round != 3 or self._row(self.selected) is not None)
        self.panel.head.setVisible(show); self.panel.details.setVisible(show)
        shape = self.result.labels.shape
        contrast = self._contrast[1] if getattr(self, "_contrast", (None,))[0] == self.images[self.idx].path else None
        state = {pale.NUCLEUS: "approved", dc.NOT_NUCLEUS: "rejected", dc.UNSURE: "unsure"}
        self._sel_box = None                      # the current nucleus in image px, for the pill
        if on_prop:
            xs, ys = zip(*props[self.sel_prop]["poly"])
            self._sel_box = (min(xs), min(ys), max(xs), max(ys))
        elif self._row(self.selected):
            yy, xx = np.nonzero(self.result.labels == self.selected)
            if len(xx):
                self._sel_box = (xx.min(), yy.min(), xx.max() + 1, yy.max() + 1)
        if self.round == 3:
            rv = self.review
            drawn = sum(1 for d in rv.decisions.values() if d.get("by") == "drawn")
            unsure = (sum(bool(r.get("unsure")) for r in self.result.rows)
                      + sum(p["state"] == dc.UNSURE for p in self._props()))
            self.card.set_unsure(unsure)
            self.card.show_whole([(len(rv.confirmed), "Approved nuclei"), (sum(p["state"] == "approved" for p in props), "Of these pale"),
                                  (drawn, "Drawn by hand"), (len(rv.discarded) + sum(p["state"] == "rejected" for p in props), "Rejected")],
                                 "")
        elif self.round == 2:
            done, total = self._round_counts()[2] or (0, 0)
            if on_prop:
                d = props[self.sel_prop]
                src = ", ".join(SOURCES.get(k, k) for k in d.get("src", []))
                self.card.show_nucleus(f"Pale candidate {self.sel_prop + 1} of {len(props)}",
                                       f"{state.get(d['state'], d['state']) or 'open'}, checker {d.get('p', 0):.2f}",
                                       done, total, *zooms(self.img, polygon_mask(shape, d["poly"]), contrast))
                self.card.source.setToolTip(f"Found by {src}")
            elif self.review.proposals is None:
                self.card.show_message("Pale nuclei", "Not searched yet for this image: File › Segmentation … "
                                       "finds the pale candidates.")
            elif not props:
                self.card.show_message("Pale nuclei", "The models found no pale nucleus here. Go on with the whole image (G).")
            else:
                self.card.show_message("Pale nuclei", f"All {total} candidates decided. Go on with the whole image (G).", done, total)
        else:
            ids = self._queue()
            done, total = self._round_counts()[1]
            r = self._row(self.selected)
            if r:
                cid = r["cell"]
                title = (f"Nucleus {ids.index(cid) + 1} of {total}" if cid in ids else "Drawn nucleus")
                self.card.show_nucleus(title, state.get(dc.value(self.review, cid))
                                       or ("approved" if cid in self.review.confirmed else
                                           "rejected" if cid in self.review.discarded else "open"),
                                       done, total, *zooms(self.img, self.result.labels == cid, contrast))
            elif not ids:
                self.card.show_message("Stained nuclei", "No nucleus found here yet.")
            else:
                self.card.show_message("Stained nuclei", f"All {total} decided. Go on with the pale nuclei.", done, total)
        self._place_pill()

    def _mark_edge(self) -> None:
        if self.review.proposals and self.result is not None:
            pale.mark_edge(self.review.proposals, self.result.labels.shape, self.study.settings.edge_margin)

    def _place_pill(self) -> None:
        box = getattr(self, "_sel_box", None)
        if self.result is None or self.round == 3 or box is None:
            self.pill.hide(); return
        from PySide6.QtCore import QPointF, QRect
        a, b = self.view.mapFromScene(QPointF(box[0], box[1])), self.view.mapFromScene(QPointF(box[2], box[3]))
        self.pill.place(QRect(a, b))

    def _take_pale(self, info) -> None:
        """Round 2's candidates come from File › Segmentation; the review keeps them with their decisions."""
        if self.review.proposals is None:
            props = cached_pale(info.folder, info.path)
            if props is not None:
                self.review.proposals = props
                self.review.save(info.folder, info.path)

    # ── worker callbacks ────────────────────────────────────
    def _index_of(self, path: str) -> int:
        for i, info in enumerate(self.images):
            if str(info.path) == path:
                return i
        return -1

    def _cp_started(self, path: str) -> None:
        self.running.add(path)
        self._refresh_item(self._index_of(path))
        self._update_status()

    def _cp_finished(self, path: str) -> None:
        self.running.discard(path)
        self.failed.pop(path, None)
        i = self._index_of(path)
        if i >= 0:
            self._refresh_item(i)
            if i == self.idx:
                info = self.images[i]
                self._contrast = (None, None)                 # prepared now
                self._take_pale(info)
                self._recompute()
        self._update_status()

    def _cp_failed(self, path: str, msg: str) -> None:
        self.running.discard(path)
        self.failed[path] = msg
        self._refresh_item(self._index_of(path))
        self._update_status()

    # ── brightness & contrast (display only) ────────────────
    def _image_menu(self) -> None:
        if self.img is None:
            return
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction("☀︎  Brightness & contrast …", self.adjust_display)
        reset = m.addAction("Reset brightness", self.reset_display)
        reset.setEnabled(bool(self.review.display))
        m.exec(QCursor.pos())

    def adjust_display(self) -> None:
        if self.img is None:
            return
        from .brightness import BrightnessDialog
        cur = self.images[self.idx]
        same = [i for i in self.images if (i.proband, i.timepoint) == (cur.proband, cur.timepoint)]
        label = f"subject {cur.proband}, {cur.timepoint}"
        dlg = BrightnessDialog(self, cur, same, label, list(self.images))
        if dlg.exec() == QDialog.Accepted:
            self._after_display(dlg.applied)

    def reset_display(self) -> None:
        if self.img is None:
            return
        cur = self.images[self.idx]
        self.review.display = None
        self.review.save(cur.folder, cur.path)
        self._after_display({str(cur.path): None})

    def _after_display(self, applied: dict) -> None:
        """Files are written; the open image's review in memory takes the same
        value (else its next save would undo it), then view and list follow."""
        cur = self.images[self.idx]
        if str(cur.path) in applied:
            self.review.display = applied[str(cur.path)]
            self._render_base()
        for i, info in enumerate(self.images):
            if str(info.path) in applied:
                self._refresh_item(i)
        n = len(applied)
        self.banner.setText(f"Brightness changed for {n} image{'s' if n != 1 else ''} – display only, "
                            "measurements unchanged.")

    def open_settings(self, page: str = "general", field: str = "") -> None:
        if self.study is None or not self.settle_workflow():
            return
        from .studies import StudySettings
        dlg = StudySettings(self, self.study, start_page=page)
        if field:
            QTimer.singleShot(0, lambda: reveal(dlg, field))
        dlg.exec()
        self.apply_display_prefs()
        if getattr(dlg, "switch_requested", False):
            self.choose_study()
        elif dlg.saved is not None:
            self.open_study(dlg.saved)

    def open_setup(self, step: str = "", field: str = "") -> None:
        """⌘K and the old menu entry: the station that holds `step` (a step type or settings page)."""
        page_station = {"images": "images", "import": "images", "seg": "detect", "objective": "detect",
                        "i0": "measure", "analysis": "measure", "measure": "measure"}
        self.open_station(page_station.get(step, step if step in stn.KEYS else "detect"), field)

    def open_settings_popover(self) -> None:
        """Settings (2026-12-10): Program (the settings dialog) or Study (the workflow window)."""
        from .settings_popover import SettingsPopover
        pop = SettingsPopover(self, self.open_settings, self.open_workflow)
        pop.show_under(self.b_settings)
        self._settings_pop = pop

    def open_workflow(self):
        """The study's workflow in its own window; a second call brings it to the front."""
        if self.study is None:
            return None
        if self.workflow_win is None:
            from .workflow_window import WorkflowWindow
            self.workflow_win = WorkflowWindow(self)
        w = self.workflow_win
        w.setWindowTitle(tr("Workflow: {study}", study=self.study.name))
        self._refresh_chain()
        w.show(); w.raise_(); w.activateWindow()
        return w

    def open_station(self, key: str, field: str = "") -> None:
        """A station's detail view over the chain in the workflow window (spec 003 §8);
        saving opens the study again here."""
        w = self.open_workflow()
        if w is None:
            return
        from .station_window import StationView
        old = getattr(self, "_station", None)
        if old is not None:
            old.close(); old.deleteLater()
        v = self._station = w.station = StationView(w, self.study, key, self)
        w.place(); v.show(); v.raise_(); v.setFocus()
        v.step.connect(self.open_station)
        v.closed.connect(lambda: (setattr(self, "_station", None), setattr(w, "station", None)))
        v.saved_study.connect(lambda st, k=key: self._station_saved(st, k))
        if field:
            QTimer.singleShot(0, lambda: reveal(v, field))

    def _station_saved(self, w, key: str) -> None:
        self._station = None
        if self.workflow_win is not None:
            self.workflow_win.station = None
        keep = self.images[self.idx].path if self.idx >= 0 else None
        self.open_study(w)
        back = next((i for i, info in enumerate(self.images) if info.path == keep), None)
        if back is not None:
            self.go_to(back)
        self.banner.setText(tr("{station} saved.", station=tr(stn.LABELS[key])))

    def edit_steps(self) -> None:
        """The step editor of spec 002 (previews, single steps), for what the stations do not show."""
        from .pipeline_editor import PipelineEditor
        ed = PipelineEditor(self, self.study, self.images)
        ed.exec()
        if ed.saved_study is not None:
            self.open_study(ed.saved_study)

    # ── Workflow panel: the chain (spec 003 §8) ─────────────
    def _mount_workflow(self, sel: str | None = None) -> None:
        if self.workflow_win is not None and self.study is not None:
            self.workflow_win.setWindowTitle(tr("Workflow: {study}", study=self.study.name))
        self._refresh_chain()

    def _refresh_chain(self) -> None:
        if self.workflow_win is None or self.study is None:
            return
        n = len(self.images)
        seg = sum(has_cellpose_cache(i.folder, i.path, self.study.settings.cellpose) for i in self.images)
        done = sum(self._side.get(i) == sb.FINISHED for i in range(n)) if hasattr(self, "_side") else 0
        self.workflow_win.chain.refresh(self.study, {"detect": (seg, n), "review": (done, n)})

    def settle_workflow(self) -> bool:
        """The chain keeps no draft: each station window saves or cancels on its own."""
        return True

    def open_palette(self) -> None:
        from .palette import Palette
        recent = list(_recall("palette_recent") or [])
        dlg = Palette(self, self._palette_hits(), recent)
        dlg.field.setFocus()
        if dlg.exec() and dlg.chosen is not None:
            h = dlg.chosen
            _remember(palette_recent=[h.id] + [k for k in recent if k != h.id][:9])
            h.run()

    def _palette_hits(self) -> list:
        from .palette import Hit
        from ..comments import all_text
        hits: list = []
        seen = set()

        def walk(menu, where):
            for a in menu.actions():
                if a.menu() is not None:
                    walk(a.menu(), a.menu().title()); continue
                text = a.text().replace("&", "").strip()
                if a.isSeparator() or not text or not a.isEnabled() or text in seen:
                    continue
                keys = a.shortcut().toString(QKeySequence.NativeText)
                if text.endswith(")") and "  (" in text:          # "Brightness…  (B)": key in the text
                    text, keys = text[:-1].split("  (", 1)
                seen.add(text)
                hits.append(Hit("Commands", text, a.trigger, sub=tr(where), keys=keys))
        walk(self.menuBar(), "")
        if self.study is None:
            return hits
        for title, keys, fn in (
                ("Approve nucleus", "C", self.approve), ("Reject nucleus", "X", self.reject),
                ("Mark as unsure", "U", self.mark_unsure), ("Next nucleus", "S", self.next_nucleus),
                ("Next image", "→", lambda: self.go(+1)), ("Previous image", "←", lambda: self.go(-1)),
                ("Fit image to window", "F", lambda: self.view.fit()), ("Split view", "V", self.toggle_split),
                ("Note for this nucleus", "N", lambda: self.edit_note(self.selected)),
                ("Image reviewed", "Enter", self.toggle_reviewed), ("Undo", "⌘Z", self.undo),
                ("Choose Study…", "", self.choose_study), ("Settings…", "", self.open_settings)):
            if title not in seen:
                hits.append(Hit("Commands", title, fn, keys=keys))

        for i, info in enumerate(self.images):
            rel = info.path.parent.relative_to(info.folder) if info.path.is_relative_to(info.folder) else ""
            hits.append(Hit("Images", info.path.name, lambda i=i: self._palette_image(i),
                            sub=str(rel) if str(rel) != "." else "", words=[str(v) for v in info.meta.values()]))

        from .studies import MOVES_TO, SETTINGS_PAGES, STEP_PAGE
        step_of = {page: step for step, page in STEP_PAGE.items()}
        for key in stn.KEYS:                                  # the stations (spec 003 §8)
            hits.append(Hit("Settings", stn.LABELS[key], lambda k=key: self.open_station(k), sub=tr("Workflow")))
        for key, title, _sub in SETTINGS_PAGES:
            where = tr("Workflow") if key in MOVES_TO else tr("Settings")
            hits.append(Hit("Settings", title, lambda k=key: self._palette_setting(k, ""), sub=where))
        for key, label in self._settings_fields():
            page = tr(dict((k, t) for k, t, _ in SETTINGS_PAGES)[key])
            hits.append(Hit("Settings", label, lambda k=key, f=label: self._palette_setting(k, f), sub=page))
        self._palette_setting_step = step_of

        # shortcut: reads every review file on each ⌘K; cache by file time if studies grow past ~500 images
        for i, info in enumerate(self.images):
            rv = self.review if i == self.idx and self.review is not None else Review.load(info.folder, info.path)
            name = info.path.name
            first = lambda t: t.strip().splitlines()[0][:80] if t.strip() else ""
            if rv.note.strip():
                hits.append(Hit("Notes", first(rv.note), lambda i=i: self._palette_note(i), sub=name,
                                words=[rv.note]))
            for cid, t in rv.notes.items():
                if t.strip():
                    hits.append(Hit("Notes", first(t), lambda i=i, c=int(cid): self._palette_note(i, cid=c),
                                    sub=f"{name}, #{cid}", words=[t]))
            for k, m in enumerate(rv.marks):
                if m.get("text", "").strip():
                    hits.append(Hit("Notes", first(m["text"]), lambda i=i, m=m: self._palette_note(i, mark=m),
                                    sub=f"{name}, {tr('comment')} {k + 1}", words=[all_text(m)]))
        return hits

    def _settings_fields(self) -> list[tuple[str, str]]:
        """(page, label) of every field in the study settings, read once per study from a hidden dialog."""
        if self.study is None:
            return []
        if getattr(self, "_fields_for", None) is self.study:
            return self._fields
        from PySide6.QtWidgets import QCheckBox, QFormLayout, QGroupBox, QRadioButton
        from .studies import StudySettings
        dlg = StudySettings(self, self.study, embedded=True)
        out, seen = [], set()

        def is_field_label(w: QLabel) -> bool:       # a form row's label, not a value shown in a label
            lay = w.parentWidget().layout() if w.parentWidget() else None
            if w.buddy() is not None:
                return True
            if isinstance(lay, QFormLayout):
                return lay.getWidgetPosition(w)[1] == QFormLayout.LabelRole
            return False

        for key, idx in dlg._pages.items():
            for w in dlg.stack.widget(idx).findChildren(QWidget):
                if isinstance(w, QGroupBox):
                    text = w.title()
                elif isinstance(w, (QCheckBox, QRadioButton)) or isinstance(w, QLabel) and is_field_label(w):
                    text = w.text()
                else:
                    continue
                text = text.replace("&", "").strip()
                text = text.rstrip(":").strip()
                if 2 < len(text) <= 50 and text[0].isupper() and "\n" not in text and "<" not in text and (key, text) not in seen:
                    seen.add((key, text)); out.append((key, text))
        dlg.deleteLater()
        self._fields_for, self._fields = self.study, out
        return out

    def _palette_image(self, i: int) -> None:
        self.docks.raise_("image")
        self.go_to(i)

    def _palette_setting(self, page: str, field: str) -> None:
        from .studies import MOVES_TO, STEP_PAGE
        if page in MOVES_TO:
            self.open_setup(step={p: s for s, p in STEP_PAGE.items()}.get(page, ""), field=field)
        else:
            self.open_settings(page, field)

    def _palette_note(self, i: int, cid: int = 0, mark: dict | None = None) -> None:
        self._palette_image(i)
        self.docks.raise_("inspector")
        if cid and self._row(cid):
            self._jump_to(cid)
            return
        if mark is not None:
            self.view.zoom_to(mark["x"], mark["y"], max(300, 3 * mark.get("r", 0)))
        self.show_tab("notes")

    def show_help(self) -> None:
        from .help import HelpWindow
        if getattr(self, "_help", None) is None:
            self._help = HelpWindow(self)
        self._help.show(); self._help.raise_(); self._help.activateWindow()

    # ── export ──────────────────────────────────────────────
    def export(self) -> None:
        if not self.study:
            return
        dlg = ExportDialog(self, self.study, self.images)
        if dlg.exec() != QDialog.Accepted:
            return
        from ..export import export_study
        prog = QProgressDialog("Exporting …", None, 0, len(self.images), self)
        prog.setWindowModality(Qt.WindowModal); prog.setMinimumDuration(0)

        def step(i, n, name):
            prog.setValue(i); prog.setLabelText(f"Exporting {name} ({min(i + 1, n)}/{n})")
            QApplication.processEvents()
        try:
            info = export_study(self.study, dlg.only_reviewed.isChecked(), dlg.with_excluded.isChecked(),
                                step, self.images)
        except Exception as e:  # noqa: BLE001
            prog.close()
            QMessageBox.critical(self, "Export failed", f"{type(e).__name__}: {e}")
            return
        prog.setValue(len(self.images))
        notes = "\n".join(info["notes"][:15])
        QMessageBox.information(
            self, "Export done",
            f"{info['n_cells']} kept cells ({info['n_confirmed']} confirmed – only these enter summary.csv) "
            f"from {info['n_images']} images"
            + (f" ({info['skipped']} not reviewed, skipped)" if info["skipped"] else "")
            + f".\n\n{info['folder']}" + (f"\n\nNotes:\n{notes}" if notes else ""))

    # ── drag and drop: add images or folders to the study ───
    @staticmethod
    def _dropped(e) -> list[Path]:
        md = e.mimeData()
        return [Path(u.toLocalFile()) for u in md.urls() if u.isLocalFile()] if md.hasUrls() else []

    def dragEnterEvent(self, e):
        if self.study is not None and self._dropped(e):
            self.drop_hint.setGeometry(self.tree.rect().adjusted(8, 8, -8, -8)); self.drop_hint.show()
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self.drop_hint.hide()

    def dropEvent(self, e):
        self.drop_hint.hide()
        paths = self._dropped(e)
        if self.study is None or not paths:
            return
        e.acceptProposedAction()
        QTimer.singleShot(0, lambda: self._after_drop(paths))      # the drag ends before the dialog opens

    def _after_drop(self, paths: list[Path]) -> None:
        from .dropdialog import add_dropped
        if add_dropped(self, paths):
            keep = self.images[self.idx].path if self.idx >= 0 else None
            self.open_study(self.study)
            back = next((i for i, info in enumerate(self.images) if info.path == keep), None)
            if back is not None:
                self.go_to(back)

    def closeEvent(self, e):
        if not self.settle_workflow():
            e.ignore(); return
        _remember(layout=self.docks.save())
        if self.workflow_win is not None:
            self.workflow_win.close()
        self.worker.shutdown()
        super().closeEvent(e)


class ExportDialog(QDialog):
    """What goes into the export, plus what is still open (mockup screen 4)."""

    def __init__(self, parent, study: Study, images: list[ImageInfo]):
        super().__init__(parent)
        self.setWindowTitle("Export")
        self.resize(640, 360)
        l = QVBoxLayout(self); l.setSpacing(10)
        head = QLabel(f"<b>{study.name}</b> – to <code>outputs/nkreview_&lt;time&gt;/</code> in the study's first folder")
        head.setWordWrap(True); l.addWidget(head)
        l.addWidget(QLabel("• cells.csv – one row per cell (long format for R)\n"
                           "• summary.csv – subject × group × timepoint × marker\n"
                           "• settings.json – the study with every parameter\n"
                           "• overlays/ – PNG per image, nk_export.xlsx – both tables"))
        self.only_reviewed = QCheckBox("reviewed images only"); self.only_reviewed.setChecked(True)
        self.with_excluded = QCheckBox("include discarded and excluded cells (flagged)")
        l.addWidget(self.only_reviewed); l.addWidget(self.with_excluded)
        no_cp = sum(not has_cellpose_cache(i.folder, i.path, study.settings.cellpose) for i in images)
        not_rev = sum(not Review.load(i.folder, i.path).reviewed for i in images)
        warn = []
        if no_cp:
            warn.append(f"{no_cp} image(s) not segmented yet (would be measured with the OD threshold only)")
        if not_rev:
            warn.append(f"{not_rev} image(s) not reviewed yet")
        if warn:
            w = QLabel("Before exporting:  " + ", ".join(warn), objectName="banner"); w.setWordWrap(True)
            l.addWidget(w)
        l.addStretch(1)
        row = QHBoxLayout(); row.addStretch(1)
        b_c = QPushButton("Cancel"); b_c.clicked.connect(self.reject)
        b_ok = QPushButton("Export", objectName="export"); b_ok.clicked.connect(self.accept)
        row.addWidget(b_c); row.addWidget(b_ok)
        l.addLayout(row)


def make_app(argv=None) -> QApplication:
    from .splash import unhide_qt_plugins
    unhide_qt_plugins()
    app = QApplication.instance() or QApplication(argv or sys.argv)
    app.setStyle("Fusion")
    # English UI: decimal point in every number field, whatever the system language.
    from PySide6.QtCore import QLocale
    QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedStates))
    from PySide6.QtGui import QIcon
    icon = Path(__file__).resolve().parent.parent.parent / "assets" / "icon.png"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    apply_look(app, "system")   # follows macOS light/dark (HIG: no app-specific appearance switch)
    return app


def gc_on_gui_thread(app) -> None:
    """Python's cyclic GC runs in whichever thread happens to allocate. In the
    segmentation thread it destroyed a closed settings dialog – Qt widgets
    deleted off the GUI thread, SIGBUS (0.9.0, first InstanSeg import). So
    automatic collection is off and timers collect here instead."""
    gc.disable()
    young = QTimer(app); young.timeout.connect(lambda: gc.collect(1)); young.start(1000)
    full = QTimer(app); full.timeout.connect(gc.collect); full.start(30000)   # ~50 ms with torch loaded


def log_path() -> Path:
    return app_support_dir() / "odreview.log"


def log_to_file() -> None:
    """Started from ODReview.app there is no terminal: print and tracebacks go to odreview.log."""
    if sys.stderr is not None and sys.stderr.isatty():
        return                                            # run.command: keep them in the terminal
    path = log_path()
    if path.exists() and path.stat().st_size > 5_000_000:
        path.unlink()                                     # start over instead of growing forever
    f = open(path, "a", buffering=1, encoding="utf-8")
    f.write(f"\n── ODReview {__version__} started {datetime.datetime.now():%Y-%m-%d %H:%M:%S} ──\n")
    sys.stdout = sys.stderr = f


def show_errors(app) -> None:
    """An unexpected exception is logged and shown once – not one box per repeat."""
    import traceback
    shown: set = set()

    def hook(kind, value, tb):
        traceback.print_exception(kind, value, tb)        # → odreview.log or the terminal
        key = f"{kind.__name__}: {value}"
        if key in shown or app.thread() is not QThread.currentThread():   # a box only from the GUI thread
            return
        shown.add(key)
        QMessageBox.warning(QApplication.activeWindow(), "Something went wrong",
                            f"{key}\n\nThe app keeps running. Details are in\n{log_path()}")
    sys.excepthook = hook


def main(splash=None) -> int:
    """`splash`: the start picture __main__ showed before the slow imports."""
    log_to_file()
    app = make_app()
    show_errors(app)
    gc_on_gui_thread(app)
    if splash is not None:
        splash.step("window")
    win = MainWindow(splash=splash)
    win.show()
    return app.exec()
