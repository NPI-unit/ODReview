"""Green-channel OD (Finn, 2026-12-11): NK cells carry a red/blue refraction seam; the green channel
does not. A study can measure its grey OD from green, and the view menu then says "Green OD".

Run: .venv/bin/python tests/test_green_od.py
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
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

from nkreview.measure import gray_image  # noqa: E402
from nkreview.state import GRAY_GREEN  # noqa: E402
from nkreview.study import Study  # noqa: E402


def _settle(s):
    end = time.monotonic() + s
    while time.monotonic() < end:
        app.processEvents(); time.sleep(0.01)


def test_green_mode_takes_the_green_channel():
    img = np.zeros((2, 2, 3), np.uint8); img[..., 0], img[..., 1], img[..., 2] = 10, 200, 90
    assert (gray_image(img, GRAY_GREEN) == 200).all()


def test_green_mode_survives_save_and_load():
    s = Study.from_dict({"name": "G", "target": "kern", "folders": []}); s.settings.gray_mode = GRAY_GREEN; s.save()
    assert Study.load(s.path).settings.gray_mode == GRAY_GREEN


def test_view_menu_says_green_od_for_a_green_study():
    from nkreview.qt.app import MainWindow
    f = Path(tempfile.mkdtemp()); Image.fromarray(np.full((40, 40, 3), 200, np.uint8)).save(f / "a.tif")
    s = Study.from_dict({"name": "NK", "target": "kern", "folders": [str(f)]}); s.settings.gray_mode = GRAY_GREEN; s.save()
    w = MainWindow(s); w.show(); _settle(1.5)
    texts = [w.view_combo.itemText(i) for i in range(w.view_combo.count())]
    assert "Green OD" in texts and "Grey OD" not in texts, texts
    w.close()


def test_settings_combo_offers_green():
    from nkreview.qt.studies import StudySettings
    s = Study.from_dict({"name": "E", "target": "kern", "folders": []}); s.settings.gray_mode = GRAY_GREEN
    ed = StudySettings(None, s)
    assert ed.m_gray.currentData() == GRAY_GREEN


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
