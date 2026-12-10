"""Start picture (taken over from ErysReview): shown right after the double-click,
before the slow imports, closed once the window and the last study are there.
Imports only Qt and light modules, so it appears at once. Drawn as one pixmap:
the event loop is blocked while the app loads, so nothing in it could animate."""

from __future__ import annotations

import sys
import time
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QSplashScreen

T0 = time.monotonic()            # ≈ start of the process; for the start times in the log
W, H = 300, 190
STEPS = {"loading": "Loading the program …", "study": "Opening the study …", "window": "Opening the window …"}


def unhide_qt_plugins() -> int:
    """macOS flags files inside dot-folders (.venv) as hidden, and Qt's plugin
    loader skips hidden files → no 'cocoa' platform plugin. Clear the flag on
    PySide6's own plugins. (Same fix as in ErysReview.)"""
    if sys.platform != "darwin":
        return 0
    import os
    import stat
    import PySide6
    n = 0
    for f in (Path(PySide6.__file__).parent / "Qt" / "plugins").rglob("*"):
        try:
            st = os.lstat(f)
            if st.st_flags & stat.UF_HIDDEN:
                os.chflags(f, st.st_flags & ~stat.UF_HIDDEN, follow_symlinks=False)
                n += 1
        except OSError:
            pass
    return n


class Splash(QSplashScreen):
    def __init__(self, P: dict, version: str):
        self.P, self.version = P, version
        super().__init__(self._pixmap("loading"))

    def _pixmap(self, step: str) -> QPixmap:
        from ..i18n import tr
        P = self.P
        screen = QGuiApplication.primaryScreen()
        dpr = screen.devicePixelRatio() if screen else 1.0
        pm = QPixmap(int(W * dpr), int(H * dpr)); pm.setDevicePixelRatio(dpr)
        pm.fill(QColor(P["panel_bg"]))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setPen(QPen(QColor(P["border"]), 1)); p.drawRect(QRectF(0.5, 0.5, W - 1, H - 1))
        icon = QPixmap(str(Path(__file__).resolve().parents[2] / "assets" / "icon_256.png"))
        if not icon.isNull():
            p.drawPixmap(QRectF((W - 56) / 2, 30, 56, 56), icon, QRectF(icon.rect()))
        f = QFont(); f.setPixelSize(20); f.setWeight(QFont.DemiBold); p.setFont(f)
        p.setPen(QColor(P["fg"])); p.drawText(QRectF(0, 92, W, 28), Qt.AlignCenter, "ODReview")
        f.setPixelSize(12); f.setWeight(QFont.Normal); p.setFont(f)
        p.setPen(QColor(P["fg_secondary"]))
        p.drawText(QRectF(0, 120, W, 18), Qt.AlignCenter, tr("Version {v}", v=self.version))
        p.drawText(QRectF(0, 150, W, 18), Qt.AlignCenter, tr(STEPS[step]))
        p.end()
        return pm

    def step(self, key: str) -> None:
        self.setPixmap(self._pixmap(key))
        self.repaint()                                # paint now, before the GUI thread is busy again
        QApplication.processEvents()


def show() -> Splash:
    """Create the QApplication and show the start picture in the system's light or dark look."""
    from .. import __version__
    from ..theme import THEME_SYSTEM, palette, set_system_scheme
    from .style import system_scheme
    unhide_qt_plugins()                               # before the QApplication exists
    app = QApplication.instance() or QApplication(sys.argv)
    set_system_scheme(system_scheme())
    s = Splash(palette(THEME_SYSTEM), __version__)
    s.show(); s.repaint()
    app.processEvents()
    return s
