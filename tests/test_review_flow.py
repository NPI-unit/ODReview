"""Review without a round header (decided 2026-12-11): the whole image at once, stained nuclei
first then the pale ones (dashed from the start), Enter asks for missed nuclei before finishing.

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_review_flow.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication

from nkreview import segment
from nkreview.detection import models
from nkreview.study import Study

app = QApplication.instance() or QApplication([])
FT = {"name": "nuclei_ft", "enabled": True, "params": {}}


def _settle(s=1.0):
    end = time.time() + s
    while time.time() < end:
        app.processEvents(); time.sleep(0.02)


def _window():
    """One dark nucleus (round 1) and one pale one (round 2)."""
    from nkreview.qt.app import MainWindow
    folder = Path(tempfile.mkdtemp()).resolve()
    lab = np.zeros((120, 120), np.int32); lab[20:34, 20:34] = 1; lab[70:84, 70:84] = 2
    img = np.full((120, 120, 3), 200, np.uint8); img[lab == 1] = 110; img[lab == 2] = 194
    Image.fromarray(img).save(folder / "a.tif")
    s = Study.from_dict({"name": "Flow", "target": "kern", "folders": [str(folder)], "models": [FT],
                         "rounds": {"n": 3, "agree_min": 2, "pale_grey": 15.0}})
    s.save()
    keep = models.run
    models.run = lambda e, im, px, sv: lab.copy()
    try:
        segment.segment_image(folder, folder / "a.tif", img, s.settings.cellpose, s.models, s.rounds, True)
        segment.save_contrast(folder, folder / "a.tif", img)
    finally:
        models.run = keep
    w = MainWindow(s); w.resize(1300, 850); w.show(); _settle(2)
    return w


def test_no_round_header_and_pale_candidates_show_from_the_start():
    w = _window()
    assert not hasattr(w, "steps"), "the round header is gone"
    assert w.round == 1
    assert len(w.view._prop_items) == 1, "the pale candidate is drawn dashed already in round 1"
    assert w.b_done.text() == "Finish image, 2 open"
    w.close()


def test_enter_asks_for_missed_nuclei_before_finishing():
    w = _window()
    w.enter_key(); _settle(0.3)
    assert w.round == 3 and not w.review.reviewed, "first Enter: the whole image with the pen"
    w.close()


def test_whole_image_card_has_no_help_text_and_no_tiles():
    from PySide6.QtWidgets import QLabel
    w = _window()
    w.enter_key(); _settle(0.3)
    texts = [l.text() for l in w.card.findChildren(QLabel) if l.isVisibleTo(w.card) and l.text()]
    assert texts == [], texts
    w.close()


def test_whole_image_card_is_short():
    w = _window()
    w.enter_key(); _settle(0.3)
    assert not w.card.isVisibleTo(w), "no unsure nuclei: nothing to show"
    w.close()


def test_a_drawn_nucleus_has_no_title():
    """Finn 2026-12-11: no "Drawn nucleus" heading over a nucleus drawn by hand."""
    from nkreview.qt import app as A
    assert "Drawn nucleus" not in open(A.__file__, encoding="utf-8").read()

def test_card_has_no_zoomed_nucleus_images():
    w = _window(); w.select_cell(1); _settle(0.2)
    from PySide6.QtWidgets import QLabel
    assert not w.card.findChildren(QLabel, "zoom")
    from PySide6.QtWidgets import QPushButton
    assert not any(b.isVisibleTo(w.card) for b in w.card.findChildren(QPushButton)), "no back / next"
    w.close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
