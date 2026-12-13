"""Label groups and rules (spec 003, data-model.md LabelGroup)."""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nkreview import labels
from nkreview.classes import classify_od, template
from nkreview.study import Study


def test_rule_matches_old_classes():
    ki = template("ki67_4")
    g = labels.from_schema(ki)
    for od in (None, -0.1, 0.0, 0.1, 0.15, 0.2, 0.31, 2.0):
        assert labels.rule_value(g, {"od_mean": od}) == classify_od(od, ki)
    assert labels.rule_value(g, {"od_mean": 0.25}) == "moderate"
    assert labels.rule_value({"key": "x", "classes": []}, {"od_mean": 1}) is None


def test_old_study_gets_groups():
    s = Study.from_dict({"name": "x", "settings": {"pos_threshold": 0.12}})
    gs = labels.groups(s)
    assert [g["key"] for g in gs] == ["class", "quality"]
    assert gs[0]["rule"]["bounds"][1] == {"class": "positive", "min": 0.12}
    assert gs[1]["excludes"] == "unusable"


def test_validate():
    g = labels.from_schema(template("pos_neg"))
    assert labels.validate(g, ["od_mean"]) == []
    assert labels.validate(g, ["area"]), "rule on a measure that is switched off"
    bad = {**g, "rule": {"measure": "od_mean", "bounds": [{"class": "negative", "min": 0.3},
                                                          {"class": "positive", "min": 0.1}]}}
    assert labels.validate(bad, ["od_mean"])


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
