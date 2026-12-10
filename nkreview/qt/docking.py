"""The main window's four panels (spec 002): Image, Workflow, Images, Inspector.

Uses the Qt Advanced Docking System (PySide6-QtAds) when it is installed: every panel can be
dragged out into its own window (only if the user allows it, app.json 'allow_float') and dropped back as a tab. Without it, Images and Inspector are
QDockWidgets and Image/Workflow sit as fixed tabs in the middle (same panels, less freedom).
The arrangement is one for the whole app (saved as text in app.json by the caller).
"""

from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDockWidget, QMainWindow, QTabWidget, QWidget

try:
    import PySide6QtAds as ads
except Exception:  # noqa: BLE001 – missing or built for another PySide6: fall back
    ads = None

LAYOUT_VERSION = 1            # bump when the panel set changes; older saved layouts are then ignored
CENTER, LEFT, RIGHT = "center", "left", "right"


class Docks:
    """Adds the panels and keeps their arrangement. `backend` is "ads" or "qt"."""

    def __init__(self, win: QMainWindow, use_ads: bool = True):
        self.win = win
        self.backend = "ads" if (use_ads and ads is not None) else "qt"
        self.panels: dict[str, QWidget] = {}            # key -> dock widget
        self.where: dict[str, str] = {}
        self._default = b""
        if self.backend == "ads":
            D = ads.CDockManager
            for flag in (D.OpaqueSplitterResize, D.AlwaysShowTabs, D.DockAreaHasUndockButton,
                         D.DoubleClickUndocksWidget, D.FloatingContainerHasWidgetTitle, D.DisableStylesheet,
                         D.DockAreaHideDisabledButtons):
                D.setConfigFlag(flag, True)
            for flag in (D.DockAreaHasTabsMenuButton, D.ActiveTabHasCloseButton, D.DockAreaHasCloseButton,
                         D.FocusHighlighting):
                D.setConfigFlag(flag, False)
            self.dm = D(win)                       # becomes the window's central widget
            self.dm.setStyleSheet("")
            self._areas: dict[str, object] = {}
        else:
            self.tabs = QTabWidget(documentMode=True, objectName="centerTabs")
            win.setCentralWidget(self.tabs)
            win.setDockOptions(QMainWindow.AnimatedDocks | QMainWindow.AllowTabbedDocks)

    # ── building ────────────────────────────────────────────
    def add(self, key: str, title: str, widget: QWidget, where: str) -> None:
        self.where[key] = where
        if self.backend == "ads":
            dw = ads.CDockWidget(title)
            dw.setObjectName(key)                 # the saved layout finds panels by this name
            dw.setWidget(widget, ads.CDockWidget.ForceNoScrollArea)    # panels scroll inside themselves
            dw.setFeature(ads.CDockWidget.DockWidgetClosable, True)
            # Closing a panel's own window puts the panel back where it belongs, it never vanishes.
            # (Tab and area close buttons are off, so only that window's close button asks this;
            # hiding from the View menu goes through toggleView and still hides.)
            dw.setFeature(ads.CDockWidget.CustomCloseHandling, True)
            dw.closeRequested.connect(lambda k=key: self._dock_home(k))
            area = self._areas.get(where)
            if area is not None:
                self.dm.addDockWidgetTabToArea(dw, area)
            else:
                side = {CENTER: ads.CenterDockWidgetArea, LEFT: ads.LeftDockWidgetArea,
                        RIGHT: ads.RightDockWidgetArea}[where]
                self._areas[where] = self.dm.addDockWidget(side, dw)
            self.panels[key] = dw
        elif where == CENTER:
            widget.setObjectName(key)
            self.tabs.addTab(widget, title)
            self.panels[key] = widget
        else:
            dw = QDockWidget(title, self.win)
            dw.setObjectName(key)
            dw.setWidget(widget)
            # No close button: a floating dock comes back by double-clicking its title.
            dw.setFeatures(QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable)
            self.win.addDockWidget(Qt.LeftDockWidgetArea if where == LEFT else Qt.RightDockWidgetArea, dw)
            self.panels[key] = dw

    def finish(self, sizes: dict[str, int]) -> None:
        """After the last add(): side widths in px, then remember this as the default arrangement."""
        if self.backend == "ads":
            spl = self._areas[CENTER].parentSplitter()
            order = [LEFT, CENTER, RIGHT]
            total = sum(sizes.values()) or 1
            spl.setSizes([sizes.get(k, total) for k in order])
            self._areas[CENTER].setCurrentDockWidget(self.panels[self._first(CENTER)])
        else:
            docks = [self.panels[k] for k in self.panels if self.where[k] != CENTER]
            self.win.resizeDocks(docks, [sizes.get(self.where[k], 300) for k in self.panels if self.where[k] != CENTER],
                                 Qt.Horizontal)
        self._default = self._state()

    def set_floating(self, allowed: bool) -> None:
        """Whether a panel may leave the main window as its own window. Off: panels still move and
        tab inside the window; any panel already outside comes back."""
        for key, p in self.panels.items():
            if self.backend == "ads":
                p.setFeature(ads.CDockWidget.DockWidgetFloatable, allowed)
                if not allowed and p.isFloating():
                    self._dock_home(key)
            elif isinstance(p, QDockWidget):
                p.setFeatures(QDockWidget.DockWidgetMovable | (QDockWidget.DockWidgetFloatable if allowed
                                                                else QDockWidget.NoDockWidgetFeatures))
                if not allowed and p.isFloating():
                    p.setFloating(False)

    def _first(self, where: str) -> str:
        return next(k for k, w in self.where.items() if w == where)

    # ── use ─────────────────────────────────────────────────
    def toggle_action(self, key: str):
        """A checkable action that shows or hides the panel (View menu)."""
        p = self.panels[key]
        if self.backend == "ads" or isinstance(p, QDockWidget):
            return p.toggleViewAction()
        return None

    def raise_(self, key: str) -> None:
        p = self.panels[key]
        if self.backend == "ads":
            p.toggleView(True)
            p.setAsCurrentTab()
            p.raise_()
        elif isinstance(p, QDockWidget):
            p.show(); p.raise_()
        else:
            self.tabs.setCurrentWidget(p)

    def is_shown(self, key: str) -> bool:
        p = self.panels[key]
        if self.backend == "ads":
            return not p.isClosed() and p.isCurrentTab()
        return p.isVisible()

    # ── arrangement ─────────────────────────────────────────
    def _state(self) -> bytes:
        if self.backend == "ads":
            return bytes(self.dm.saveState(LAYOUT_VERSION))
        return bytes(self.win.saveState(LAYOUT_VERSION))

    def save(self) -> str:
        """The arrangement as text, with the backend in front (a QtAds layout means nothing to Qt)."""
        return f"{self.backend}:{QByteArray(self._state()).toBase64().data().decode()}"

    def restore(self, text: str | None) -> bool:
        if not text or not text.startswith(self.backend + ":"):
            return False
        data = QByteArray.fromBase64(text.split(":", 1)[1].encode())
        ok = bool(self.dm.restoreState(data, LAYOUT_VERSION) if self.backend == "ads"
                  else self.win.restoreState(data, LAYOUT_VERSION))
        if ok:
            self._pull_back_lost()
        return ok

    def reset(self) -> None:
        data = QByteArray(self._default)
        if self.backend == "ads":
            for key, p in self.panels.items():     # a closed panel is not in the default state's view
                p.toggleView(True)
            self.dm.restoreState(data, LAYOUT_VERSION)
        else:
            self.win.restoreState(data, LAYOUT_VERSION)
            for p in self.panels.values():
                if isinstance(p, QDockWidget):
                    p.setFloating(False); p.show()

    def _pull_back_lost(self) -> None:
        """A panel that floated on a screen that is gone comes back into the main window."""
        screens = [s.availableGeometry() for s in QGuiApplication.screens()]
        for key, p in self.panels.items():
            if self.backend == "ads":
                if not p.isFloating():
                    continue
                win = p.floatingDockContainer()
                geo = win.frameGeometry() if win is not None else None
            elif isinstance(p, QDockWidget) and p.isFloating():
                geo = p.frameGeometry()
            else:
                continue
            if geo is not None and not any(s.intersects(geo) for s in screens):
                self._dock_home(key)

    def _dock_home(self, key: str) -> None:
        p, where = self.panels[key], self.where[key]
        if self.backend == "qt":
            p.setFloating(False)
            return
        home = next((self.panels[k].dockAreaWidget() for k, w in self.where.items()
                     if w == where and k != key and not self.panels[k].isFloating()), None)
        if home is not None:
            self.dm.addDockWidgetTabToArea(p, home)
        else:
            side = {CENTER: ads.CenterDockWidgetArea, LEFT: ads.LeftDockWidgetArea,
                    RIGHT: ads.RightDockWidgetArea}[where]
            self.dm.addDockWidget(side, p)
