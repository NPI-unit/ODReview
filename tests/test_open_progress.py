"""Opening a study shows how far it is (Finn, 2026-12-11): the folder scan runs off the GUI thread,
counts the images it finds and can be cancelled; the old study stays when cancelled.

Run: .venv/bin/python tests/test_open_progress.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PIL import Image
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

from nkreview.state import list_images  # noqa: E402
from nkreview.study import Study  # noqa: E402


def _settle(s):
    end = time.monotonic() + s
    while time.monotonic() < end:
        app.processEvents(); time.sleep(0.01)


def _folder(n):
    f = Path(tempfile.mkdtemp()).resolve()
    for k in range(n):
        Image.fromarray(np.full((40, 40, 3), 200, np.uint8)).save(f / f"img_{k:03d}.tif")
    return f


def _study(name, folder):
    s = Study.from_dict({"name": name, "target": "kern", "folders": [str(folder)]}); s.save()
    return s


def test_list_images_reports_each_image_and_can_stop():
    f = _folder(5)
    seen = []
    assert len(list_images(f, found=lambda p: seen.append(p.name))) == 5 and len(seen) == 5
    got = list_images(f, found=lambda p: True)        # True = stop
    assert len(got) <= 1


def test_slow_open_shows_progress_then_hides_it():
    from nkreview.qt.app import MainWindow
    w = MainWindow(_study("Small", _folder(1))); w.resize(1000, 700); w.show(); _settle(1)
    big = _study("Big", _folder(3))
    keep = Study.images
    seen = {}

    def slow(self, found=None):
        out = keep(self, found=found)
        time.sleep(1.0)
        return out
    Study.images = slow
    try:
        QTimer.singleShot(700, lambda: seen.update(shown=w.opening.isVisible(), text=w.opening.status.text()))
        w.open_study(big)
    finally:
        Study.images = keep
    assert seen.get("shown"), seen
    assert "3" in seen["text"], seen
    assert not w.opening.isVisible() and w.study.name == "Big" and len(w.images) == 3
    w.close()


def test_cancel_keeps_the_old_study():
    from nkreview.qt.app import MainWindow
    w = MainWindow(_study("Old", _folder(1))); w.resize(1000, 700); w.show(); _settle(1)
    big = _study("Huge", _folder(2))
    keep = Study.images

    def endless(self, found=None):
        while not (found and found(Path("x.tif"))):
            time.sleep(0.05)
        return []
    Study.images = endless
    try:
        QTimer.singleShot(800, lambda: w.opening.b_cancel.click())
        w.open_study(big)
    finally:
        Study.images = keep
    assert w.study.name == "Old" and not w.opening.isVisible()
    w.close()


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
