"""Tool rail and image header (decided 2026-12-10).

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_review_ui.py
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QWidget

from nkreview.qt.review_mode import RAIL, StepBar, ToolRail, fit_head

app = QApplication.instance() or QApplication([])


def _rail():
    return ToolRail({k: (lambda: None) for _cap, items in RAIL for k, *_ in items} | {"undo": lambda: None})


def test_rail_has_no_i0_tool_and_drops_all_labels_when_short():
    r = _rail()
    assert "i0" not in r.buttons
    r.resize(80, 2000); r.show(); app.processEvents()
    assert all(b.toolButtonStyle() == Qt.ToolButtonTextUnderIcon for b in r.buttons.values())
    r.resize(80, 420); app.processEvents()
    assert all(b.toolButtonStyle() == Qt.ToolButtonIconOnly for b in r.buttons.values())   # all, never some
    assert r.buttons["approve"].toolTip() == "Approve (C)"
    r.resize(80, 2000); app.processEvents()
    assert all(b.toolButtonStyle() == Qt.ToolButtonTextUnderIcon for b in r.buttons.values())


def test_header_elides_the_name_first_then_shortens_the_rounds():
    head = QWidget(); lay = QHBoxLayout(head)
    name = QLabel(); steps = StepBar(lambda n: None); right = QLabel("Original ▾")
    lay.addWidget(name, 1); lay.addWidget(steps); lay.addWidget(right)
    steps.set(1, {1: (0, 0), 2: (16, 16)})
    full = "2026-11-12-C2C12-Ki67-P2ME02R2-20x_013.tif"
    fit_head(name, full, steps, 1400)
    assert name.text() == full and not steps.compact
    fit_head(name, full, steps, 650)
    assert name.text() != full and "…" in name.text() and not steps.compact
    fit_head(name, full, steps, 380)
    assert steps.compact and steps.steps[2].text() == "✓ 16/16" and "Pale" in steps.steps[2].toolTip()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
