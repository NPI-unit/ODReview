"""Sidebar settings on this Mac (spec 003 T016): Settings › Sidebar writes app.json, never the study,
and the main window follows at once.

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_sidebar_local.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import json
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

from nkreview.study import Study

app = QApplication.instance() or QApplication([])


def _settle(s=0.5):
    end = time.time() + s
    while time.time() < end:
        app.processEvents(); time.sleep(0.02)


def _study():
    folder = Path(tempfile.mkdtemp()).resolve()
    for n in ("P1_day1_a", "P1_day2_b", "P2_day1_c"):
        Image.fromarray(np.full((40, 40, 3), 200, np.uint8)).save(folder / f"{n}.tif")
    s = Study.from_dict({"name": "Local sidebar", "target": "kern", "folders": [str(folder)]})
    s.save()
    return s


def test_settings_page_saves_on_this_mac_and_the_main_window_follows():
    from nkreview.paths import app_support_dir
    from nkreview.qt.app import MainWindow, sidebar_local
    from nkreview.qt.studies import StudySettings
    s = _study()
    before = Path(s.path).read_text("utf-8")
    w = MainWindow(s); w.resize(1200, 800); w.show(); _settle()
    dlg = StudySettings(w, s, start_page="sidebar"); dlg.show(); _settle(0.2)
    dlg.sb_lv1.setCurrentIndex(dlg.sb_lv1.findData("")); dlg.sb_lv2.setCurrentIndex(dlg.sb_lv2.findData(""))
    dlg.sb_show.setCurrentIndex(dlg.sb_show.findData("open"))
    _settle(0.2)
    v = sidebar_local(s)
    assert v["group_by"] == [] and v["filter"] == "open"
    assert w.filter_mode == "open"
    assert w.tree.topLevelItemCount() == 3, "no grouping: a flat list of the three images"
    stored = json.loads((app_support_dir() / "app.json").read_text("utf-8"))["sidebar"][s.file]
    assert stored["filter"] == "open"
    assert Path(s.path).read_text("utf-8") == before, "the study file is untouched"
    dlg.sb_collapsed.setChecked(True); _settle(0.2)
    assert not w.docks.toggle_action("images").isChecked() and w.side_strip.isVisible(), "collapsed: the strip"
    dlg.sb_visible.setChecked(False); _settle(0.2)
    assert not w.side_strip.isVisible(), "not shown: no list and no strip"
    dlg.done(0); w.close()      # done: a test study without roles shows form changes on any page


def test_reopening_keeps_this_macs_choice():
    from nkreview.qt.app import MainWindow, set_sidebar_local
    s = _study()
    set_sidebar_local(s, group_by=[], filter="all", visible=True, collapsed=True)
    w = MainWindow(s); w.resize(1200, 800); w.show(); _settle()
    assert not w.docks.toggle_action("images").isChecked(), "starts collapsed"
    w.close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
