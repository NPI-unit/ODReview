"""Judgements carried over to a new segmentation (plan task 4)."""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from nkreview import objects as ob
from nkreview.objects import MANUAL_ID_BASE

N = 120


def disc(y, x, r=7):
    yy, xx = np.ogrid[:N, :N]
    return (yy - y) ** 2 + (xx - x) ** 2 <= r * r


def judged(*pairs, other=None):
    """Schema-2 file with the owner's judgements (and one by another reviewer)."""
    exists = {}
    for oid, val in pairs:
        by = {ob.OWNER: {"value": val}}
        if other:
            by["R-OTHR"] = {"value": other}
        e = {"by": by}
        e["final"] = ob.final_of(e)
        exists[str(oid)] = e
    return {"schema": 2, "objects": {}, "labels": {ob.EXISTS: exists}, "image_labels": {}, "notes": {}}


def old_new():
    old = np.zeros((N, N), np.int32)
    old[disc(30, 30)] = 1; old[disc(30, 90)] = 2; old[disc(90, 30)] = 3
    new = np.zeros((N, N), np.int32)
    new[disc(31, 30)] = 2          # old 1, renumbered
    new[disc(90, 90)] = 1          # new object
    return old, new


def test_matched_objects_keep_their_judgement_for_every_reviewer():
    old, new = old_new()
    d = judged((1, ob.NUCLEUS), other=ob.NUCLEUS)
    d["notes"] = {"1": "look again"}
    n = ob.carry_over(d, old, new)
    assert n["kept"] == 1 and n["open"] == 1
    e = d["labels"][ob.EXISTS]["2"]
    assert set(e["by"]) == {ob.OWNER, "R-OTHR"} and e["final"]["value"] == ob.NUCLEUS
    assert "1" not in d["labels"][ob.EXISTS] and d["notes"] == {"2": "look again"}


def test_a_confirmed_nucleus_without_match_becomes_drawn():
    old, new = old_new()
    d = judged((3, ob.NUCLEUS))
    n = ob.carry_over(d, old, new)
    assert n["drawn"] == 1
    k = str(MANUAL_ID_BASE)
    assert d["objects"][k]["origin"] == "drawn" and len(d["objects"][k]["contour"]) >= 4
    assert d["labels"][ob.EXISTS][k]["final"]["value"] == ob.NUCLEUS
    assert ob.view(d)["manual"] and MANUAL_ID_BASE in ob.view(d)["confirmed"]


def test_a_rejected_nucleus_without_match_is_dropped():
    old, new = old_new()
    d = judged((2, ob.NOT))
    assert ob.carry_over(d, old, new)["dropped"] == 1
    assert d["labels"].get(ob.EXISTS, {}) == {}


def test_drawn_nuclei_are_untouched():
    old, new = old_new()
    d = judged((3, ob.NUCLEUS))
    poly = [[5, 5], [15, 5], [15, 15], [5, 15]]
    d["objects"][str(MANUAL_ID_BASE)] = {"type": "nucleus", "origin": "drawn", "found_by": [], "contour": poly}
    d["labels"][ob.EXISTS][str(MANUAL_ID_BASE)] = judged((MANUAL_ID_BASE, ob.NUCLEUS))["labels"][ob.EXISTS][str(MANUAL_ID_BASE)]
    ob.carry_over(d, old, new)
    assert d["objects"][str(MANUAL_ID_BASE)]["contour"] == poly          # the one drawn before
    assert d["objects"][str(MANUAL_ID_BASE + 1)]["origin"] == "drawn"    # the one carried over


def test_old_proposal_states_follow_the_new_proposals():
    old, new = old_new()
    sq = lambda x, y: [[x - 6, y - 6], [x + 6, y - 6], [x + 6, y + 6], [x - 6, y + 6]]
    d = judged()
    d["proposals"] = [{"poly": sq(60, 60), "state": "rejected"}, {"poly": sq(100, 10), "state": "approved"}]
    props = [{"poly": sq(61, 60), "state": ""}, {"poly": sq(100, 11), "state": ""}, {"poly": sq(10, 100), "state": ""}]
    ob.carry_over(d, old, new, props)
    assert [p["state"] for p in d["proposals"]] == ["rejected", ""]       # approved one is a drawn nucleus already


def test_a_nucleus_kept_as_drawn_does_not_come_back_as_proposal():
    old, new = old_new()
    d = judged((3, ob.NUCLEUS))
    sq = [[23, 83], [37, 83], [37, 97], [23, 97]]          # around old object 3 (x 30, y 90)
    ob.carry_over(d, old, new, [{"poly": sq, "state": ""}])
    assert d["proposals"] == []


def test_review_file_is_backed_up_before_it_changes():
    from nkreview import state
    old, new = old_new()
    with tempfile.TemporaryDirectory() as t:
        folder = Path(t); image = folder / "a.tif"; image.write_bytes(b"x")
        p = state.Review.path(folder, image)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(judged((1, ob.NUCLEUS))), "utf-8")
        n = state.carry_over_review(folder, image, old, new, [])
        assert n["kept"] == 1
        baks = list((p.parent / state.RESEG_BACKUP_DIR).glob("*_review.json"))
        assert len(baks) == 1 and "1" in json.loads(baks[0].read_text())["labels"][ob.EXISTS]
        assert "2" in json.loads(p.read_text())["labels"][ob.EXISTS]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
