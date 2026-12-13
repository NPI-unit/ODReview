"""Main window panels (2026-12-10): Images | Image | Inspector side by side, no tabs.

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_docking.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMainWindow, QTabBar, QWidget

from nkreview.qt import docking

app = QApplication.instance() or QApplication([])


def _panels():
    win = QMainWindow(); win.resize(1200, 700)
    d = docking.Panels(win)
    for key, where in (("image", docking.CENTER), ("images", docking.LEFT), ("inspector", docking.RIGHT)):
        d.add(key, key.title(), QWidget(), where)
    d.finish({docking.LEFT: 200, docking.CENTER: 600, docking.RIGHT: 300})
    win.show(); app.processEvents()
    return win, d


def test_three_panels_side_by_side_without_tabs():
    win, d = _panels()
    xs = [d.panels[k].mapTo(win, d.panels[k].rect().topLeft()).x() for k in ("images", "image", "inspector")]
    assert xs == sorted(xs) and len(set(xs)) == 3
    assert not [t for t in win.findChildren(QTabBar) if t.isVisible()]


def test_sides_hide_and_come_back_and_layout_is_kept():
    win, d = _panels()
    a = d.toggle_action("inspector")
    a.trigger(); app.processEvents()
    assert not d.panels["inspector"].isVisible() and d.toggle_action("image") is None
    saved = d.save()
    win2, d2 = _panels()
    assert d2.restore(saved) and not d2.panels["inspector"].isVisible()
    d2.raise_("inspector"); app.processEvents()
    assert d2.panels["inspector"].isVisible()
    assert not d2.restore("some old ADS layout text")          # an old layout is ignored, not an error


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
