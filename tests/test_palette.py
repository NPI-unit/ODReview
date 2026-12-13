"""⌘K search (spec 002, step 2): matching, ranking, recent first.

Run: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_palette.py
"""

from __future__ import annotations

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nkreview.qt.palette import Hit, rank, score


def _hits():
    nop = lambda: None
    return [Hit("Commands", "Next image", nop), Hit("Commands", "Reset Layout", nop),
            Hit("Images", "C2C12_013.tif", nop, sub="20x"),
            Hit("Settings", "Segmentation", nop),
            Hit("Notes", "check the halo", nop, sub="a.tif, #3", words=["check the halo, maybe debris"])]


def test_score_prefers_whole_and_word_start():
    assert score("next", "Next image") > score("ext", "Next image") > 0
    assert score("nxt img", "Next image") is not None, "missing letters are forgiven"
    assert score("zzz", "Next image") is None


def test_german_and_note_text_match():
    titles = [h.title for h in rank(_hits(), "anordnung", [])]
    assert titles == ["Reset Layout"], titles
    assert [h.title for h in rank(_hits(), "debris", [])] == ["check the halo"]


def test_recent_first_and_groups_in_order():
    hits = _hits()
    recent = [hits[3].id, hits[0].id]
    assert [h.title for h in rank(hits, "", recent)] == ["Segmentation", "Next image"]
    order = [h.group for h in rank(hits, "e", [])]
    assert order == sorted(order, key=["Commands", "Images", "Settings", "Notes"].index)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
