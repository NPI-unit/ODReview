"""The inspector: one column for one nucleus (spec docs/superpowers/specs/2026-12-11-inspektor-design.md).

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_inspector.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel

app = QApplication.instance() or QApplication([])

from nkreview.qt.cellpanel import CellPanel  # noqa: E402
from nkreview.study import Study  # noqa: E402

KI67 = {"key": "ki67", "label": "Ki-67", "applies_to": "object",
        "classes": [{"key": "pos", "label": "Positive", "hotkey": "1"}, {"key": "neg", "label": "Negative", "hotkey": "2"}]}
ROW = {"cell": 4, "status": "kept", "od": 0.412, "i0": 231.0, "i0_ok": True, "manual": False,
       "i0_field1": 230.0, "i0_field2": 232.0, "area_px": 312}


def settings():
    return Study.from_dict({"name": "I", "target": "kern", "folders": []}).settings


def shown(p, w):
    return w.isVisibleTo(p)


def test_od_study_shows_od_i0_map_profile():
    p = CellPanel(); p.configure(["area", "od_mean", "radial_rim"], [KI67])
    p.show_cell(ROW, {"area_um2": 48.2}, s=settings())
    assert p.big.text() == "0.412"
    assert shown(p, p.i0_axis) and shown(p, p.map) and shown(p, p.prof)


def test_shape_study_shows_first_measure_big_rest_listed():
    p = CellPanel(); p.configure(["area", "diameter_eq"], [])
    p.show_cell(ROW, {"area_um2": 48.2, "diameter_eq_um": 7.8}, s=settings())
    assert p.big.text() == "48.2"
    assert not shown(p, p.i0_axis) and not shown(p, p.map) and not shown(p, p.prof)
    assert p.rest_rows == 1


def test_nothing_selected_shows_one_line():
    p = CellPanel(); p.configure(["od_mean"], [KI67])
    p.show_cell(None, {})
    visible = [w for w in p.findChildren(QLabel) if shown(p, w) and w.text()]
    assert [w.text() for w in visible] == ["No nucleus selected"]


def test_label_click_emits_and_second_click_clears():
    p = CellPanel(); p.configure(["od_mean"], [KI67]); p.show_cell(ROW, {}, s=settings())
    got = []; p.picked.connect(lambda g, c: got.append((g, c)))
    b = p.segments["ki67"]["pos"]
    b.click(); b.click()
    assert got == [("ki67", "pos"), ("ki67", "")]


def test_rule_proposal_is_marked_not_chosen():
    """Finn 2026-12-13: a proposal is shown (dashed), only a click decides."""
    p = CellPanel(); p.configure(["od_mean"], [KI67])
    p.show_cell(ROW, {}, s=settings(), chosen={}, proposed={"ki67": "neg"})
    assert not p.segments["ki67"]["neg"].isChecked() and p.segments["ki67"]["neg"].property("proposed")
    assert not p.segments["ki67"]["pos"].property("proposed")


def test_blind_hides_values_keeps_labels():
    p = CellPanel(); p.configure(["od_mean", "radial_rim"], [KI67])
    p.show_cell(ROW, {}, s=settings(), blind=True)
    assert p.big.text() == "–"
    assert not shown(p, p.i0_axis) and not shown(p, p.map) and not shown(p, p.prof)
    assert shown(p, p.segments["ki67"]["pos"])


def test_no_object_groups_no_label_section():
    p = CellPanel(); p.configure(["od_mean"], []); p.show_cell(ROW, {}, s=settings())
    assert p.segments == {} and not shown(p, p.labels_box)


def test_no_help_text():
    p = CellPanel(); p.configure(["od_mean", "radial_rim"], [KI67])
    p.show_cell(ROW, {}, s=settings(), knee={"width": 0.8, "od": 0.412, "od_trim": 0.447, "trim": False, "radius": 4})
    long = [w.text() for w in p.findChildren(QLabel) if shown(p, w) and len(w.text()) > 40]
    assert long == [], long


def test_no_hint_for_a_field_on_a_body():
    p = CellPanel(); p.configure(["od_mean"], [])
    p.show_cell({**ROW, "i0_on_body": True}, {}, s=settings())
    assert not shown(p, p.i0_warn)


def test_profile_with_a_knee_paints():
    """Crash 2026-12-11: a local T (top margin) hid the theme function T() in paintEvent."""
    p = CellPanel(); p.configure(["od_mean"], [])
    p.prof.set_data([0.3, 0.3, 0.2, 0.1, 0.05], seam=0.3); p.prof.resize(200, 140)
    p.prof.grab()


# ── in the main window ──────────────────────────────────────
def _settle(sec=1.0):
    import time
    end = time.time() + sec
    while time.time() < end:
        app.processEvents(); time.sleep(0.02)


def _window(label_groups, pos_threshold=0.0):
    import numpy as np
    from PIL import Image
    from nkreview import segment
    from nkreview.detection import models
    from nkreview.qt.app import MainWindow
    folder = Path(tempfile.mkdtemp()).resolve()
    lab = np.zeros((120, 120), np.int32); lab[20:34, 20:34] = 1
    img = np.full((120, 120, 3), 200, np.uint8); img[lab == 1] = 110
    Image.fromarray(img).save(folder / "a.tif")
    s = Study.from_dict({"name": "Insp", "target": "kern", "folders": [str(folder)],
                         "models": [{"name": "nuclei_ft", "enabled": True, "params": {}}],
                         "label_groups": label_groups})
    s.settings.pos_threshold = pos_threshold
    s.save()
    keep = models.run
    models.run = lambda e, im, px, sv: lab.copy()
    try:
        segment.segment_image(folder, folder / "a.tif", img, s.settings.cellpose, s.models, s.rounds, True)
    finally:
        models.run = keep
    w = MainWindow(s); w.resize(1300, 850); w.show(); _settle(2)
    w.select_cell(1); _settle(0.3)
    return w, folder


def test_main_window_has_no_inspector_tabs():
    w, _ = _window([KI67])
    assert not hasattr(w, "tabs") and not hasattr(w, "table")
    w.close()


def test_label_set_from_panel_is_saved():
    from nkreview.objects import object_label
    from nkreview.state import Review
    w, folder = _window([KI67])
    w.panel.picked.emit("ki67", "pos"); _settle(0.5)
    w.save_review() if hasattr(w, "save_review") else None
    w.close(); _settle(0.3)
    rv = Review.load(folder, folder / "a.tif")
    assert object_label(rv.labels, "ki67", 1) == "pos"


def test_derived_class_scheme_shows_no_labels():
    w, _ = _window([], pos_threshold=0.2)
    assert w.panel.segments == {}
    w.close()


def test_cmd_1_sets_label_plain_1_selects_tool():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from nkreview.objects import object_label
    w, _ = _window([KI67])
    w.view.setFocus(); QTest.keyClick(w, Qt.Key_1); _settle(0.2)
    assert object_label(w.review.labels, "ki67", 1) is None
    QTest.keyClick(w, Qt.Key_1, Qt.ControlModifier); _settle(0.3)
    assert object_label(w.review.labels, "ki67", 1) == "pos"
    w.close()


def test_letter_hotkey_never_takes_a_window_key():
    g = {"key": "q", "label": "Q", "applies_to": "object",
         "classes": [{"key": "a", "label": "A", "hotkey": "c"}, {"key": "b", "label": "B", "hotkey": "6"}]}
    w, _ = _window([g])
    seqs = [sc.key().toString() for sc in w._label_shortcuts]
    assert seqs == ["Ctrl+C", "6"], seqs
    w.close()


def test_hidden_inspector_leaves_a_strip_with_one_button():
    from PySide6.QtWidgets import QToolButton
    w, _ = _window([])
    a = w.docks.toggle_action("inspector")
    a.trigger(); _settle(0.3)                                   # hide
    assert w.insp_strip.isVisible()
    buttons = [b for b in w.insp_strip.findChildren(QToolButton) if b.isVisibleTo(w.insp_strip)]
    assert buttons == [w.b_show_insp], buttons
    w.b_show_insp.click(); _settle(0.3)
    assert a.isChecked() and not w.insp_strip.isVisible()
    w.close()


def test_no_toolbar_button_inspector_hides_from_its_own_head():
    w, _ = _window([])
    assert not hasattr(w, "b_right")
    w.b_hide_insp.click(); _settle(0.3)
    assert not w.docks.toggle_action("inspector").isChecked() and w.insp_strip.isVisible()
    w.close()


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
