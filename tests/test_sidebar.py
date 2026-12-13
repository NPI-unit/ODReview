"""Image sidebar logic (spec 003, US1)."""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nkreview.sidebar_model import local_view, FINISHED, HIDDEN, OPEN, STARTED, header, next_open, progress, short_name


def test_header_combines_levels():
    assert header(["P2ME02R2", "day 1"]) == "P2ME02R2, day 1"
    assert header(["P2ME02R2", ""]) == "P2ME02R2"
    assert header([]) == ""                       # no grouping: flat list


def test_short_name():
    assert short_name("Ki67_P2ME02R2-20x_001", ["P2ME02R2"]) == "20x_001"
    assert short_name("P2ME02R2", ["P2ME02R2"]) == "P2ME02R2", "never empty"
    assert short_name("img_7", ["other"]) == "img_7"


def test_next_open_stays_in_group_then_moves_on():
    order = [0, 1, 2, 3, 4, 5]
    group = {0: "A", 1: "A", 2: "A", 3: "B", 4: "B", 5: "B"}
    st = {0: OPEN, 1: STARTED, 2: FINISHED, 3: OPEN, 4: HIDDEN, 5: OPEN}
    assert next_open(order, 1, st, group) == (0, False), "an earlier open image of the same subject first"
    st[0] = FINISHED
    assert next_open(order, 1, st, group) == (3, True), "then the next subject"
    assert next_open(order, 3, st, group) == (5, False), "hidden images are skipped"
    st.update({1: FINISHED, 3: FINISHED, 5: FINISHED})
    assert next_open(order, 5, st, group) == (None, False)


def test_next_open_flat_list_and_unknown_current():
    st = {0: FINISHED, 1: OPEN}
    assert next_open([0, 1], -1, st, {}) == (1, False)


def test_local_view_seeds_from_the_study_once_then_keeps_its_own():
    v = local_view(None, ["subject", "day", "marker"], ["marker"], "open")
    assert v == {"group_by": ["subject", "day"], "filter": "open", "visible": True, "collapsed": False}
    v = local_view(None, ["a", "b", "c"], [], "all")
    assert v["group_by"] == ["a", "b"], "two levels at most"
    mine = {"group_by": ["day"], "filter": "conflicts", "visible": False, "collapsed": True}
    assert local_view(mine, ["subject", "day"], [], "all") == mine, "the Mac's own choice wins"
    assert local_view({"group_by": ["gone", "day"]}, ["subject", "day"], [], "all")["group_by"] == ["day"], \
        "a level the study no longer has is dropped"
    assert local_view({"group_by": []}, ["subject"], [], "all")["group_by"] == [], "no grouping stays flat"


def test_progress_ignores_hidden():
    assert progress([0, 1, 2], {0: FINISHED, 1: HIDDEN, 2: OPEN}) == (1, 2)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
