"""Demo window: the same ODReview screen in different Qt looks, switchable live.

Run:  .venv/bin/python docs/mockups/qt_look_demo.py
Only PySide6 (no extra packages). Not part of the app.

Switches (control strip at the top of the window):
  Style   Fusion + style.py (today)  |  macOS native
  Layout  Classic (splitter, today)  |  Pro (unified toolbar, docks, status bar)
  Theme   Light | Dark
  ⌘K      command palette (Pro layout)
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QAction, QColor, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QDialog, QDockWidget, QDoubleSpinBox, QFormLayout,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QProgressBar, QPushButton, QSizePolicy, QSlider, QSplitter, QTabWidget, QToolBar,
    QToolButton, QVBoxLayout, QWidget,
)

from nkreview.qt import style
from nkreview.qt.icons import icon
from nkreview.theme import palette

IMAGES = [("FE01R3_001", "26 open"), ("FE01R3_002", ""), ("FE01R3_003", ""),
          ("Control positive 2_026", "19 open"), ("1g6j-1_028", "⟲"), ("v7e5-2_029", ""),
          ("FE02R3-20x_010", ""), ("FE02R3-20x_011", "")]
STATE = {"style": "fusion", "layout": "pro", "theme": "light"}


def tok() -> dict:
    return style.tokens(palette(STATE["theme"]))


# ---------------------------------------------------------------- content widgets

class Tissue(QWidget):
    """Stand-in for the microscope image: pale tissue with brown nuclei and outlines."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(420, 320)
        rnd = random.Random(4)
        self.nuc = [(rnd.random(), rnd.random(), rnd.uniform(18, 30), rnd.random() < 0.25) for _ in range(38)]

    def paintEvent(self, _):
        T = tok()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#ECE5DC"))
        w, h = self.width(), self.height()
        for x, y, r, pale in self.nuc:
            c = QPointF(x * w, y * h)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#BFA08C" if pale else "#7A5442"))
            p.drawEllipse(c, r, r * 0.82)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(T["accent_warn"] if pale else T["accent_primary"]), 2))
            p.drawEllipse(c, r + 4, r * 0.82 + 4)


class Histogram(QWidget):
    HS = [4, 8, 14, 22, 34, 48, 60, 70, 74, 68, 58, 46, 36, 30, 26, 24, 20, 16, 12, 9, 6, 4, 3, 2]

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(90)

    def paintEvent(self, _):
        T = tok()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n, w, h = len(self.HS), self.width(), self.height() - 4
        bw = w / n
        for i, v in enumerate(self.HS):
            p.setPen(Qt.NoPen)
            col = QColor(T["accent_warn"] if i >= 14 else T["accent_primary"])
            col.setAlphaF(0.75)
            p.setBrush(col)
            bh = v / max(self.HS) * h
            p.drawRoundedRect(QRectF(i * bw + 1, h - bh, bw - 2, bh), 2, 2)
        p.setPen(QPen(QColor(T["accent_warn"]), 1.5, Qt.DashLine))
        p.drawLine(QPointF(w * 14 / n, 0), QPointF(w * 14 / n, h))


class Section(QWidget):
    """Collapsible inspector section (what superqt's QCollapsible does, by hand)."""

    def __init__(self, title: str, body: QWidget, open_: bool = True):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.btn = QToolButton(text=title, checkable=True, checked=open_)
        self.btn.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn.setStyleSheet("QToolButton { border: none; font-weight: 600; padding: 4px 0; background: transparent; }")
        self.body = body
        self.btn.toggled.connect(self._set)
        lay.addWidget(self.btn)
        lay.addWidget(body)
        self._set(open_)

    def _set(self, on: bool):
        self.btn.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.body.setVisible(on)


def image_list() -> QListWidget:
    lw = QListWidget()
    lw.setFrameShape(QFrame.NoFrame)
    for name, tag in IMAGES:
        it = QListWidgetItem(f"{name}    {tag}" if tag else name)
        it.setSizeHint(QSize(0, 28))
        lw.addItem(it)
    lw.setCurrentRow(1)
    return lw


def inspector() -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(12, 10, 12, 10)
    size = QWidget()
    f = QFormLayout(size)
    f.setContentsMargins(14, 0, 0, 0)
    for lab, v in (("Min Ø (µm)", 4.0), ("Max Ø (µm)", 14.5)):
        sb = QDoubleSpinBox(value=v, decimals=1, maximum=50)
        f.addRow(lab, sb)
    sl = QSlider(Qt.Horizontal, value=40)
    f.addRow("Cellprob", sl)
    lay.addWidget(Section("Nucleus size", size))
    lay.addWidget(Section("OD of confirmed nuclei", Histogram()))
    cls = QWidget()
    fc = QFormLayout(cls)
    fc.setContentsMargins(14, 0, 0, 0)
    cb = QComboBox()
    cb.addItems(["pos / neg", "Ki67 0 to 3+"])
    fc.addRow("Schema", cb)
    lay.addWidget(Section("Classes", cls, open_=False))
    lay.addWidget(Section("I₀ fields", QLabel("Ring per cell"), open_=False))
    lay.addStretch(1)
    return w


# ---------------------------------------------------------------- palette ⌘K

class Palette(QDialog):
    def __init__(self, win: QMainWindow):
        super().__init__(win, Qt.Popup | Qt.FramelessWindowHint)
        self.setFixedWidth(460)
        lay = QVBoxLayout(self)
        self.edit = QLineEdit(placeholderText="Search or run a command")
        self.list = QListWidget()
        self.list.setFrameShape(QFrame.NoFrame)
        lay.addWidget(self.edit)
        lay.addWidget(self.list)
        self.actions = [a for a in win.findChildren(QAction) if a.text() and not a.isSeparator()]
        self.edit.textChanged.connect(self.fill)
        self.edit.returnPressed.connect(self.run)
        self.list.itemActivated.connect(lambda _: self.run())
        self.fill("")
        g = win.geometry()
        self.move(g.x() + (g.width() - 460) // 2, g.y() + 90)

    def fill(self, text: str):
        self.list.clear()
        for a in self.actions:
            if text.lower() in a.text().lower().replace("&", ""):
                sc = a.shortcut().toString(QKeySequence.NativeText)
                it = QListWidgetItem(a.text().replace("&", "") + (f"      {sc}" if sc else ""))
                it.setData(Qt.UserRole, a)
                self.list.addItem(it)
        self.list.setCurrentRow(0)
        self.list.setFixedHeight(min(8, max(1, self.list.count())) * 30 + 6)

    def run(self):
        it = self.list.currentItem()
        self.close()
        if it:
            it.data(Qt.UserRole).trigger()


# ---------------------------------------------------------------- window

class Demo(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ODReview look demo")
        self.resize(1360, 820)
        pro = STATE["layout"] == "pro"
        T = tok()

        m = self.menuBar()
        for title, items in (("File", [("Open study…", "Ctrl+O"), ("Export cells to Excel", "Ctrl+E"),
                                       ("Export study as package", "Ctrl+Shift+E")]),
                             ("View", [("Toggle sidebar", "Ctrl+1"), ("Contrast view", "K"), ("Fit image", "Ctrl+0")]),
                             ("Image", [("Confirm image", "Return"), ("Next image", "Ctrl+]")])):
            menu = m.addMenu(title)
            for t, sc in items:
                a = menu.addAction(t)
                a.setShortcut(sc)
                a.triggered.connect(lambda _=False, t=t: self.statusBar().showMessage(f"{t}", 2500))

        self.addToolBar(self.switcher())
        self.addToolBarBreak()
        tb = QToolBar("Tools")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if pro else Qt.ToolButtonIconOnly)
        grp = QButtonGroup(self)
        for i, (name, ic) in enumerate((("Select", "select"), ("Draw", "draw"), ("I₀ field", "field"))):
            b = QToolButton(text=name, checkable=True, checked=i == 0)
            b.setIcon(icon(ic, T["fg"]))
            b.setToolButtonStyle(tb.toolButtonStyle())
            grp.addButton(b)
            tb.addWidget(b)
        tb.addSeparator()
        tb.addAction(icon("contrast", T["fg"]), "Contrast")
        tb.addAction(icon("fit", T["fg"]), "Fit")
        sp = QWidget()
        sp.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(sp)
        if pro:
            find = QPushButton(icon("search", T["fg_muted"]), "  Search or run a command      ⌘K")
            find.setMinimumWidth(280)
            find.clicked.connect(lambda: Palette(self).show())
            tb.addWidget(find)
        ok = QPushButton("Confirm image")
        ok.setProperty("class", "primary")
        ok.setDefault(True)
        tb.addWidget(ok)
        self.addToolBar(tb)
        self.setUnifiedTitleAndToolBarOnMac(pro)

        if pro:
            self.build_pro()
            QShortcut(QKeySequence("Ctrl+K"), self, activated=lambda: Palette(self).show())
            sb = self.statusBar()
            sb.addWidget(QLabel("131 nuclei, 104 confirmed"))
            sb.addWidget(QLabel("27 open"))
            bar = QProgressBar(maximum=100, value=62, textVisible=False)
            bar.setFixedWidth(140)
            sb.addPermanentWidget(bar)
            sb.addPermanentWidget(QLabel("Zoom 100 %"))
        else:
            self.build_classic()

    def switcher(self) -> QToolBar:
        bar = QToolBar("Look")
        bar.setMovable(False)
        for label, key, opts in (("Style", "style", (("Fusion + style.py", "fusion"), ("Fusion plain", "plain"), ("macOS native", "macos"))),
                                 ("Layout", "layout", (("Classic", "classic"), ("Pro", "pro"))),
                                 ("Theme", "theme", (("Light", "light"), ("Dark", "dark")))):
            bar.addWidget(QLabel(f"  {label} "))
            grp = QButtonGroup(bar)
            for text, val in opts:
                b = QToolButton(text=text, checkable=True, checked=STATE[key] == val)
                b.clicked.connect(lambda _=False, k=key, v=val: switch(k, v))
                grp.addButton(b)
                bar.addWidget(b)
            bar.addSeparator()
        return bar

    def build_classic(self):
        split = QSplitter()
        split.addWidget(image_list())
        split.addWidget(Tissue())
        split.addWidget(inspector())
        split.setSizes([240, 820, 300])
        self.setCentralWidget(split)

    def build_pro(self):
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.addTab(Tissue(), "Image")
        tabs.addTab(QLabel("Pipeline editor", alignment=Qt.AlignCenter), "Pipeline")
        tabs.addTab(QLabel("Cells table", alignment=Qt.AlignCenter), "Cells table")
        self.setCentralWidget(tabs)
        self.setDockOptions(QMainWindow.AnimatedDocks | QMainWindow.AllowTabbedDocks)
        for title, w, area in (("Images", image_list(), Qt.LeftDockWidgetArea),
                               ("Inspector", inspector(), Qt.RightDockWidgetArea)):
            d = QDockWidget(title, self)
            w.setObjectName("dockBody")
            d.setWidget(w)
            d.setFeatures(QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable | QDockWidget.DockWidgetClosable)
            self.addDockWidget(area, d)
        self.resizeDocks(self.findChildren(QDockWidget), [240, 320], Qt.Horizontal)


WIN: list[Demo] = []


def switch(key: str, val: str):
    STATE[key] = val
    apply()


def apply():
    app = QApplication.instance()
    hints = app.styleHints()
    hints.setColorScheme(Qt.ColorScheme.Dark if STATE["theme"] == "dark" else Qt.ColorScheme.Light)
    if STATE["style"] == "fusion":
        app.setStyle("Fusion")
        style.apply_look(app, STATE["theme"])
        if STATE["layout"] == "pro":
            T = tok()
            app.setStyleSheet(app.styleSheet() + f"""
QDockWidget {{ color: {T['fg_secondary']}; font-size: 11px; font-weight: 600; }}
QDockWidget::title {{ background: {T['status_bg']}; padding: 7px 10px; border-bottom: 1px solid {T['border']}; }}
#dockBody {{ background: {T['panel_bg']}; color: {T['fg']}; }}
#dockBody QLabel, #dockBody QToolButton {{ color: {T['fg']}; }}
QListWidget#dockBody {{ padding: 6px; border: none; }}
QListWidget#dockBody::item {{ padding: 0 8px; border-radius: 6px; }}
QTabWidget::pane {{ border: none; }}
QListWidget#dockBody::item:selected {{ background: {T['accent_soft']}; color: {T['accent_primary']}; }}
QTabBar::tab {{ padding: 6px 14px; }}
""")
    elif STATE["style"] == "plain":
        app.setStyle("Fusion")
        app.setPalette(app.style().standardPalette())
        app.setStyleSheet("")
    else:
        app.setStyle("macOS")
        app.setPalette(app.style().standardPalette())
        app.setStyleSheet("")
    old = WIN.pop() if WIN else None
    w = Demo()
    if old:
        w.setGeometry(old.geometry())
    w.show()
    WIN.append(w)
    if old:
        old.close()
        old.deleteLater()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("ODReview look demo")
    apply()
    sys.exit(app.exec())
