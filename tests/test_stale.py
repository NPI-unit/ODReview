"""Older segmentation after a new model list: nothing starts by itself, a hint says what waits,
judged images are left alone unless chosen (plan task 5).

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_stale.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp()          # studies are written to the app folder under HOME

import numpy as np
from PIL import Image
from PySide6.QtWidgets import QApplication

from nkreview import segment
from nkreview.detection import models
from nkreview.state import Review
from nkreview.study import Study

app = QApplication.instance() or QApplication([])
FT = {"name": "nuclei_ft", "enabled": True, "params": {}}
IS = {"name": "instanseg", "enabled": True, "params": {}}


def _settle(s=1.0):
    end = time.time() + s
    while time.time() < end:
        app.processEvents(); time.sleep(0.02)


def _setup():
    """Two images segmented with [ft]; b judged; then the study's list becomes [ft, InstanSeg]."""
    folder = Path(tempfile.mkdtemp()).resolve()
    lab = np.zeros((80, 80), np.int32); lab[20:30, 20:30] = 1
    for n in ("a", "b"):
        Image.fromarray(np.full((80, 80, 3), 200, np.uint8)).save(folder / f"{n}.tif")
    s = Study.from_dict({"name": "Stale test", "target": "kern", "folders": [str(folder)],
                         "models": [FT], "rounds": {"n": 3, "agree_min": 2, "pale_grey": 15.0}})
    keep = models.run
    models.run = lambda e, img, px, sv: lab.copy()
    try:
        for n in ("a", "b"):
            img = np.full((80, 80, 3), 200, np.uint8); img[lab > 0] = 120
            segment.segment_image(folder, folder / f"{n}.tif", img, s.settings.cellpose, s.models, s.rounds, True)
            segment.save_contrast(folder, folder / f"{n}.tif", img)
    finally:
        models.run = keep
    rv = Review.load(folder, folder / "b.tif"); rv.confirmed = [1]; rv.save(folder, folder / "b.tif")
    s.models = [FT, IS]; s.sync_models_key(); s.save()
    return s, folder


def test_new_model_list_starts_nothing_and_the_hint_names_what_waits():
    from nkreview.qt.app import MainWindow
    s, folder = _setup()
    w = MainWindow(s); w.resize(1300, 850); w.show(); _settle()
    assert w.worker.pending() == 0
    assert w.stale_bar.isVisible() and "1 image" in w.stale_bar.text()
    assert w._stale_waiting() == [str(folder / "a.tif")]
    assert w._filter_state(1)[2], "the judged image shows as older"
    w.close()


def test_start_opens_segmentation_with_the_waiting_images_only():
    from nkreview.qt.app import MainWindow
    from nkreview.qt.batch import BatchDialog
    s, folder = _setup()
    w = MainWindow(s); w.resize(1300, 850); w.show(); _settle()
    w.stale_bar.linkActivated.emit("start"); app.processEvents()
    dlg = next(d for d in w.findChildren(BatchDialog) if d.isVisible())
    assert dlg.chosen() == {str(folder / "a.tif")}
    dlg._select("default")
    assert str(folder / "b.tif") not in dlg.chosen(), "judged: only when chosen by hand"
    dlg.reject(); w.close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
