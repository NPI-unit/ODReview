"""Image view: trackpad pinch zooms around the fingers.

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_view.py
"""

from __future__ import annotations

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QNativeGestureEvent, QPointingDevice
from PySide6.QtWidgets import QApplication

from nkreview.qt.view import ImageView

APP = QApplication.instance() or QApplication(sys.argv)


def _pinch(view, value: float, at: QPointF) -> None:
    g = QNativeGestureEvent(Qt.ZoomNativeGesture, QPointingDevice.primaryPointingDevice(), 2, at, at,
                            view.viewport().mapToGlobal(at.toPoint()).toPointF(), value, QPointF(), 0)
    QApplication.sendEvent(view.viewport(), g)


def test_pinch_zooms_in_and_out_around_the_fingers():
    v = ImageView(); v.resize(400, 300); v.show()
    v.set_pixmap(np.zeros((600, 800, 3), np.uint8), fit=True); APP.processEvents()
    fit = v._view[2]
    at = QPointF(100, 80)
    before = v.mapToScene(at.toPoint())
    _pinch(v, 0.5, at)                              # fingers apart
    assert v._view[2] < fit, "spreading zooms in"
    after = v.mapToScene(at.toPoint())
    assert abs(after.x() - before.x()) < 2 and abs(after.y() - before.y()) < 2, "the point under the fingers stays"
    s = v._view[2]
    _pinch(v, -0.3, at)                             # fingers together
    assert v._view[2] > s, "pinching zooms out"
    for _ in range(20):
        _pinch(v, -0.5, at)
    assert v._view[2] == fit, "never further out than the whole image"
    v.close()



def _scroll(view, dx: int, dy: int, phase, mods=Qt.NoModifier) -> None:
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QWheelEvent
    at = QPointF(200, 150)
    e = QWheelEvent(at, view.viewport().mapToGlobal(at.toPoint()).toPointF(), QPoint(dx, dy), QPoint(dx * 3, dy * 3),
                    Qt.NoButton, mods, phase, False)
    QApplication.sendEvent(view.viewport(), e)


def test_two_fingers_move_the_picture_mouse_wheel_zooms():
    v = ImageView(); v.resize(400, 300); v.show()
    v.set_pixmap(np.zeros((600, 800, 3), np.uint8), fit=True); APP.processEvents()
    v.zoom_to(400, 300, 100)
    cx, cy, s = v._view
    _scroll(v, -20, -10, Qt.ScrollUpdate)            # trackpad: fingers move left and up
    assert v._view[2] == s and v._view[0] > cx and v._view[1] > cy, "the picture moves, no zoom"
    _scroll(v, 0, 120, Qt.NoScrollPhase)              # mouse wheel notch
    assert v._view[2] < s, "the mouse wheel still zooms"
    s2 = v._view[2]
    _scroll(v, 0, 40, Qt.ScrollUpdate, Qt.ControlModifier)
    assert v._view[2] < s2, "⌘ + two fingers zooms"
    v.close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
