"""Image folders belong to this Mac (spec 003 T039, research R12): each reviewer points the study
at their own copy; the study file's folders are only the first guess.

Run: .venv/bin/python tests/test_local_folders.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nkreview.paths import app_support_dir
from nkreview.study import Study


def test_this_macs_folders_win_over_the_study_file():
    s = Study.from_dict({"name": "Folders", "target": "kern", "folders": ["/mine/images"]})
    s.save()
    d = json.loads(s.path.read_text("utf-8")); d["folders"] = ["/owner/elsewhere"]
    s.path.write_text(json.dumps(d), "utf-8")                 # the file came from another Mac
    assert Study.load(s.path).folders == ["/mine/images"]


def test_without_a_local_entry_the_file_is_the_first_guess():
    s = Study.from_dict({"name": "Fresh", "target": "kern", "folders": ["/owner/images"]})
    s.file = "fresh_from_owner.json"
    s.path.write_text(json.dumps(s.to_dict()), "utf-8")       # never saved on this Mac
    assert Study.load(s.path).folders == ["/owner/images"]
    app = json.loads((app_support_dir() / "app.json").read_text("utf-8"))
    assert "fresh_from_owner.json" not in app.get("image_dirs", {})


def test_settings_window_has_four_panes_and_reopens_on_the_last():
    from PySide6.QtWidgets import QApplication
    from nkreview.qt.studies import StudySettings
    app = QApplication.instance() or QApplication([])
    s = Study.from_dict({"name": "Panes", "target": "kern", "folders": []}); s.save()
    d = StudySettings(None, s)
    assert [b.text() for b in d._nav_btn.values()] == ["General", "Sidebar", "Images", "Study"]
    d.show_page("folders"); d.done(0)
    d = StudySettings(None, s)
    assert d._nav_btn["folders"].isChecked() and d.windowTitle() == "Images"
    d.show_page("display")                                  # an old page name still lands somewhere
    assert d._nav_btn["app"].isChecked()
    d.done(0); app.processEvents()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
