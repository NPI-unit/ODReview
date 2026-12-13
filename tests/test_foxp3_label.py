"""Tregs via FoxP3 (Finn, 2026-12-13): a label group can propose positive / negative from the FoxP3
OD of the colour separation; the proposal looks different from a decision and only a decision counts.

Run: .venv/bin/python tests/test_foxp3_label.py
"""
import helpers  # noqa: F401  (first: temp HOME, offscreen)

from helpers import app

from nkreview import labels as lb

GROUP = {"key": "foxp3", "label": "FoxP3", "applies_to": "object",
         "classes": [{"key": "neg", "label": "Negative", "hotkey": "6"}, {"key": "pos", "label": "Positive", "hotkey": "5"}],
         "rule": {"measure": "od_foxp3", "bounds": [{"class": "neg"}, {"class": "pos", "min": 0.15}]}}


def test_foxp3_od_is_a_valid_rule_measure():
    assert lb.validate(GROUP, enabled=["od_mean"]) == []


def test_rule_reads_foxp3_od_from_the_row():
    vals = lb.rule_inputs({"od": 0.3, "od_foxp3": 0.21}, {})
    assert lb.rule_value(GROUP, vals) == "pos"
    assert lb.rule_value(GROUP, lb.rule_inputs({"od": 0.3, "od_foxp3": 0.05}, {})) == "neg"


def test_proposal_looks_different_from_a_decision():
    app()
    from nkreview.qt.cellpanel import CellPanel
    from nkreview.study import Study
    p = CellPanel(); p.configure(["od_mean"], [GROUP])
    s = Study.from_dict({"name": "T", "target": "kern", "folders": []}).settings
    row = {"cell": 1, "od": 0.3, "od_foxp3": 0.21, "status": "kept", "i0": 215.0, "i0_ok": True, "area_px": 100}
    p.show_cell(row, {}, s=s, chosen={"foxp3": None}, proposed={"foxp3": "pos"})
    b = p.segments["foxp3"]["pos"]
    assert not b.isChecked() and b.property("proposed") is True
    assert "Proposed" in p.proposal_note["foxp3"].text() and "0.21" in p.proposal_note["foxp3"].text()
    p.show_cell(row, {}, s=s, chosen={"foxp3": "pos"}, proposed={"foxp3": "pos"})
    assert b.isChecked() and not b.property("proposed") and not p.proposal_note["foxp3"].isVisibleTo(p)


def test_clicking_the_proposal_confirms_it():
    app()
    from nkreview.qt.cellpanel import CellPanel
    from nkreview.study import Study
    p = CellPanel(); p.configure(["od_mean"], [GROUP])
    s = Study.from_dict({"name": "T", "target": "kern", "folders": []}).settings
    got = []
    p.picked.connect(lambda g, c: got.append((g, c)))
    p.show_cell({"cell": 1, "od": 0.3, "od_foxp3": 0.21, "status": "kept", "i0": 215.0, "i0_ok": True, "area_px": 100},
                {}, s=s, chosen={"foxp3": None}, proposed={"foxp3": "pos"})
    p.segments["foxp3"]["pos"].click()
    assert got == [("foxp3", "pos")]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
