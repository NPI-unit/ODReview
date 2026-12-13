"""Review queue and decisions, without Qt.

    ./.venv/bin/python tests/test_review.py        (pytest works too)
"""

from __future__ import annotations

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nkreview.review import decisions as dc  # noqa: E402
from nkreview.review import queue as q  # noqa: E402
from nkreview.state import Review  # noqa: E402

ROWS = [{"cell": c, "status": "kept", "x": x, "y": y} for c, x, y in
        ((1, 500, 10), (2, 100, 20), (3, 100, 200), (4, 500, 210))] + [
       {"cell": 5, "status": "discarded", "x": 0, "y": 0}]


def test_spatial_order_snakes_and_skips_discarded():
    assert q.order(ROWS) == [2, 1, 4, 3]
    r = q.order(ROWS, "random", "a.tif")
    assert sorted(r) == [1, 2, 3, 4] and r == q.order(ROWS, "random", "a.tif")


def test_decide_undo_and_counts():
    rv = Review()
    dc.decide(rv, 2, "pos", by="FD")
    dc.decide(rv, 1, dc.NOT_NUCLEUS)
    dc.decide(rv, 4, dc.UNSURE)
    assert rv.confirmed == [2] and rv.discarded == [1]
    dc.decide(rv, 2, "neg")
    assert rv.decisions["2"]["changed_from"]["value"] == "pos" and rv.confirmed == [2]
    assert dc.counts(rv, ["pos", "neg"]) == {"pos": 0, "neg": 1}
    dc.undo(rv, 2)
    assert dc.value(rv, 2) == "pos"
    dc.undo(rv, 2)
    assert dc.value(rv, 2) is None and rv.confirmed == []
    ids = q.order(ROWS)
    assert q.next_open(ids, rv) == 2 and q.next_open(ids, rv, after=2) == 4     # unsure stays open
    assert q.progress(ids, rv) == (1, 4)


def test_decisions_survive_the_review_file():
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d); image = folder / "a.tif"; image.touch()
        (folder / ".nk_cache").mkdir()
        rv = Review(); dc.decide(rv, 3, "pos"); rv.save(folder, image)
        back = Review.load(folder, image)
        assert dc.value(back, 3) == "pos" and back.confirmed == [3]


def test_pale_proposals_become_drawn_cells():
    from nkreview.review import pale
    sq = lambda x: [[x, 0], [x + 10, 0], [x + 10, 10], [x, 10]]
    rv = Review(manual=[sq(0)], proposals=[{"poly": sq(20), "state": ""}, {"poly": sq(40), "state": ""}])
    assert pale.next_open(rv.proposals) == 0
    cid = pale.decide(rv, 0, pale.NUCLEUS, 10000)
    assert cid == 10001 and rv.manual[1] == sq(20) and rv.confirmed == [10001]
    assert pale.decide(rv, 1, dc.NOT_NUCLEUS, 10000) is None and rv.proposals[1]["state"] == "rejected"
    assert pale.next_open(rv.proposals) == -1


def test_unsure_and_edge_do_not_come_back():
    from nkreview.review import pale
    sq = lambda x: [[x, 20], [x + 10, 20], [x + 10, 30], [x, 30]]
    props = [{"poly": sq(1), "state": ""}, {"poly": sq(50), "state": "unsure"}, {"poly": sq(80), "state": ""}]
    pale.mark_edge(props, (100, 100), 5)
    assert [p["edge"] for p in props] == [True, False, False]
    assert pale.next_open(props) == 2 and pale.next_open(props, 2) == 2


def test_scoring_leaves_out_edge_and_ignored():
    import numpy as np
    from nkreview.detection.evaluate import drop
    lab = np.zeros((50, 50), np.int32)
    lab[0:5, 10:15] = 1; lab[20:25, 20:25] = 2; lab[30:35, 30:35] = 3
    ign = np.zeros_like(lab, bool); ign[30:35, 30:35] = True
    out = drop(lab, 5, ign)
    assert set(np.unique(out)) == {0, 2}


def test_move_image_takes_review_and_segmentation_along():
    from nkreview.state import move_image
    with tempfile.TemporaryDirectory() as d:
        root, out = Path(d) / "ref", Path(d) / "ref-aussortiert"
        img = root / "adapt" / "a.tif"; img.parent.mkdir(parents=True); img.write_bytes(b"x")
        rv = Review(reviewed=True); rv.save(root, img)
        for suf in ("_cellpose.npz", "_contrast.jpg", "_pale.json"):
            (root / ".nk_cache" / f"adapt__a{suf}").write_bytes(b"m")
        move_image(root, img, root, root / "test" / "a.tif")
        moved = root / "test" / "a.tif"
        assert moved.exists() and not img.exists()
        assert Review.load(root, moved).reviewed
        for suf in ("_cellpose.npz", "_contrast.jpg", "_pale.json"):
            assert (root / ".nk_cache" / f"test__a{suf}").exists(), suf
        move_image(root, moved, out, out / "test" / "a.tif")
        assert Review.load(out, out / "test" / "a.tif").reviewed and not moved.exists()
        (root / "test").mkdir(exist_ok=True); (root / "test" / "a.tif").write_bytes(b"y")
        try:
            move_image(root, root / "test" / "a.tif", out, out / "test" / "a.tif"); raise AssertionError("overwrote")
        except FileExistsError:
            pass


def test_workflow_fingerprint_and_outdated():
    import copy
    from nkreview.pipeline import Pipeline, template
    from nkreview.pipeline.registry import NODE_TYPES
    a = template("two_stage"); fp = a.fingerprint()
    b = copy.deepcopy(a)
    for n in b.nodes:
        n.pos = [1, 2]
        if n.type == "export":
            n.params = {"x": 1}                     # export does not change results
    assert b.fingerprint() == fp and Pipeline.from_dict(a.to_dict()).fingerprint() == fp
    c = copy.deepcopy(a); c.nodes[3].params = {"model": "other"}
    assert c.fingerprint() != fp
    d = copy.deepcopy(a); d.edges.pop(4)
    assert d.fingerprint() != fp
    e = copy.deepcopy(a); next(n for n in e.nodes if n.type == "measure").enabled = False
    assert e.fingerprint() != fp
    NODE_TYPES["measure"].version += 1
    try:
        assert a.fingerprint() != fp
    finally:
        NODE_TYPES["measure"].version -= 1


def test_review_workflow_field_old_files_load():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t); img = root / "a.tif"; img.write_bytes(b"")
        p = Review.path(root, img); p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('{"discarded": [3], "reviewed": true}', "utf-8")
        rv = Review.load(root, img)
        assert rv.workflow == "" and rv.discarded == [3] and rv.reviewed
        rv.workflow = "abc"; rv.save(root, img)
        assert Review.load(root, img).workflow == "abc"
        assert Review.load(root, img).discarded == [3]


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok   ", name)
            except Exception as e:          # noqa: BLE001
                failed += 1; print("FAIL ", name, f"{type(e).__name__}: {e}")
    sys.exit(1 if failed else 0)
