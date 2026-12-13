"""Workflow panel draft (spec 002, step 3): what counts as a change.

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_workflow_panel.py
"""

from __future__ import annotations

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import copy
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from nkreview.qt.pipeline_editor import count_changes


def _snap():
    return {"study": {"name": "A", "settings": {"edge_margin": 10, "cellpose": {"diameter": 30}}},
            "pipeline": {"nodes": [{"id": "a", "type": "import", "params": {}, "enabled": True, "pos": [0, 0]},
                                   {"id": "b", "type": "measure", "params": {}, "enabled": True, "pos": [300, 0]}],
                         "edges": [["a", "b"]]}}


def test_nothing_changed_and_moving_a_step_is_no_change():
    a, b = _snap(), _snap()
    assert count_changes(a, b) == 0
    b["pipeline"]["nodes"][1]["pos"] = [500, 80]
    assert count_changes(a, b) == 0


def test_each_kind_of_change_counts_once():
    a = _snap()
    b = copy.deepcopy(a)
    b["study"]["name"] = "B"                                   # 1 study field
    b["study"]["settings"]["edge_margin"] = 20                 # 1 setting
    b["study"]["settings"]["cellpose"]["diameter"] = 25        # 1 segmentation value
    b["pipeline"]["nodes"][1]["enabled"] = False               # 1 step changed
    b["pipeline"]["nodes"].append({"id": "c", "type": "export", "params": {}, "enabled": True, "pos": None})
    b["pipeline"]["edges"].append(["b", "c"])                  # 1 step added, 1 for the wires
    assert count_changes(a, b) == 6


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
