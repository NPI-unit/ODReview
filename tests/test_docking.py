"""Panels of the main window (spec 002): arrangement saved, reset and restored, with and without QtAds.

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_docking.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel, QMainWindow

from nkreview.qt import docking

APP = QApplication.instance() or QApplication(sys.argv)


def _window(use_ads: bool):
    win = QMainWindow()
    d = docking.Docks(win, use_ads=use_ads)
    for key, where in (("image", docking.CENTER), ("workflow", docking.CENTER),
                       ("images", docking.LEFT), ("inspector", docking.RIGHT)):
        d.add(key, key.title(), QLabel(key), where)
    d.finish({docking.LEFT: 200, docking.CENTER: 600, docking.RIGHT: 300})
    win.resize(1100, 700); win.show(); APP.processEvents()
    return win, d


def test_ads_float_reset_restore():
    if docking.ads is None:
        print("skip  QtAds not installed"); return
    win, d = _window(True)
    assert d.backend == "ads"
    d.panels["image"].setFloating(); APP.processEvents()
    assert d.panels["image"].isFloating()
    saved = d.save()
    assert saved.startswith("ads:")
    d.reset(); APP.processEvents()
    assert not d.panels["image"].isFloating()
    assert d.restore(saved) and d.panels["image"].isFloating()
    assert not d.restore("qt:AAAA"), "a layout of the other backend is ignored"
    assert not d.restore(None)
    win.close()


def test_closing_a_panel_window_docks_it_back():
    if docking.ads is None:
        print("skip  QtAds not installed"); return
    win, d = _window(True)
    for key in ("image", "inspector"):
        p = d.panels[key]
        p.setFloating(); APP.processEvents()
        p.floatingDockContainer().close(); APP.processEvents()
        assert not p.isFloating() and not p.isClosed(), f"{key} must come back, not vanish"
    assert d.panels["image"].dockAreaWidget() is d.panels["workflow"].dockAreaWidget(), "Image back as a tab"
    d.panels["images"].toggleView(False); APP.processEvents()
    assert d.panels["images"].isClosed(), "hiding from the View menu still hides"
    win.close()


def test_floating_off_brings_panels_home():
    for use_ads in ((True, False) if docking.ads is not None else (False,)):
        win, d = _window(use_ads)
        p = d.panels["inspector"]
        p.setFloating() if use_ads else p.setFloating(True)
        APP.processEvents()
        d.set_floating(False); APP.processEvents()
        assert not p.isFloating(), "a panel outside comes back"
        if use_ads:
            import PySide6QtAds as ads
            assert not p.features() & ads.CDockWidget.DockWidgetFloatable
            assert p.features() & ads.CDockWidget.DockWidgetMovable, "moving inside the window stays"
        else:
            from PySide6.QtWidgets import QDockWidget
            assert p.features() == QDockWidget.DockWidgetMovable
        d.set_floating(True)
        assert p.features() & (ads.CDockWidget.DockWidgetFloatable if use_ads else QDockWidget.DockWidgetFloatable)
        win.close()


def test_fallback_without_ads():
    win, d = _window(False)
    assert d.backend == "qt"
    assert d.tabs.count() == 2, "Image and Workflow are tabs in the middle"
    d.panels["inspector"].setFloating(True); APP.processEvents()
    saved = d.save()
    d.reset(); APP.processEvents()
    assert not d.panels["inspector"].isFloating()
    assert d.restore(saved)
    win.close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
