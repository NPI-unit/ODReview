"""Cache and worker on the study's model list (plan task 3)."""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from nkreview import segment
from nkreview.detection import models
from nkreview.segment import CellposeParams

FT = {"name": "nuclei_ft", "enabled": True, "params": {}}
IS = {"name": "instanseg", "enabled": True, "params": {}}
ROUNDS = {"n": 3, "agree_min": 2, "pale_grey": 15.0}


def two_discs(n=120):
    yy, xx = np.ogrid[:n, :n]
    lab = np.zeros((n, n), np.int32)
    lab[(yy - 30) ** 2 + (xx - 30) ** 2 <= 64] = 1
    lab[(yy - 90) ** 2 + (xx - 90) ** 2 <= 64] = 2
    return lab


def with_fake_models(by_name):
    keep = models.run
    models.run = lambda e, img, px, sv: by_name[e["name"]].copy()
    return keep


def test_legacy_list_has_no_key_and_a_saved_list_has_one():
    assert segment.models_key([{"name": "nuclei_ft", "version": "", "enabled": True}], ROUNDS) == ""
    k1 = segment.models_key([FT], ROUNDS)
    assert k1 and k1 == segment.models_key([FT, {**IS, "enabled": False}], ROUNDS)   # unticked = not in the key
    assert k1 != segment.models_key([FT, IS], ROUNDS)
    assert k1 != segment.models_key([FT], {**ROUNDS, "pale_grey": 10.0})


def test_with_ft_alone_round_one_equals_its_labels():
    lab = two_discs()
    img = np.full((120, 120, 3), 200, np.uint8); img[lab > 0] = 150
    keep = with_fake_models({"nuclei_ft": lab})
    try:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d); image = folder / "a.tif"; image.write_bytes(b"x")
            p = CellposeParams(models_key=segment.models_key([FT], ROUNDS))
            out = segment.segment_image(folder, image, img, p, [FT], ROUNDS, pale=True)
            assert np.array_equal(out > 0, lab > 0)
            assert segment.cached_pale(folder, image) == []
            assert segment.cached_found_by(folder, image) == [["nuclei_ft"], ["nuclei_ft"]]
            assert segment.has_cellpose_cache(folder, image, p)
    finally:
        models.run = keep


def test_two_models_put_the_lonely_object_into_round_two_as_proposal():
    lab = two_discs()
    keep = with_fake_models({"nuclei_ft": (lab == 1).astype(np.int32), "instanseg": lab})
    try:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d); image = folder / "a.tif"; image.write_bytes(b"x")
            p = CellposeParams(models_key=segment.models_key([FT, IS], ROUNDS))
            out = segment.segment_image(folder, image, np.full((120, 120, 3), 200, np.uint8), p, [FT, IS], ROUNDS,
                                        pale=True)
            assert out.max() == 1
            pale = segment.cached_pale(folder, image)
            assert len(pale) == 1 and pale[0]["src"] == ["instanseg"] and pale[0]["state"] == ""
            assert abs(pale[0]["x"] - 90) < 1.5 and len(pale[0]["poly"]) >= 4
            # without the pale round nothing waits for round 2
            out = segment.segment_image(folder, image, np.full((120, 120, 3), 200, np.uint8), p, [FT, IS], ROUNDS,
                                        pale=False, force=True)
            assert out.max() == 2 and segment.cached_pale(folder, image) == []
    finally:
        models.run = keep


def test_an_image_keeps_the_list_it_was_made_with():
    lab = two_discs()
    keep = with_fake_models({"nuclei_ft": lab, "instanseg": lab})
    try:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d); image = folder / "a.tif"; image.write_bytes(b"x")
            p1 = CellposeParams(models_key=segment.models_key([FT], ROUNDS))
            segment.segment_image(folder, image, np.full((120, 120, 3), 200, np.uint8), p1, [FT], ROUNDS, pale=True)
            p2 = replace(p1, models_key=segment.models_key([FT, IS], ROUNDS))
            assert not segment.is_stale(folder, image, p1) and segment.is_stale(folder, image, p2)
            assert segment.is_stale(folder, image, CellposeParams())          # legacy study ≠ ranked cache
            assert not segment.is_prepared(folder, image, p2, True)          # waits for the new list
            old = segment.cached_cellpose(folder, image, p1)
            assert np.array_equal(segment.cached_cellpose(folder, image, p2), old)   # still readable
    finally:
        models.run = keep


def test_study_keeps_the_key_in_its_cellpose_params_and_migrates_rounds():
    from nkreview.study import Study
    s = Study.from_dict({"name": "x", "rounds": {"n": 3, "agree_min": 1}})
    assert s.rounds == {"n": 3, "agree_min": 2, "pale_grey": 15.0}
    assert s.settings.cellpose.models_key == ""                   # one legacy entry
    s2 = Study.from_dict({"name": "x", "models": [FT, IS], "rounds": ROUNDS})
    assert s2.settings.cellpose.models_key == segment.models_key([FT, IS], ROUNDS)
    assert Study.from_dict({"name": "x"}).rounds["agree_min"] == 2


def test_worker_takes_the_ranked_path_when_the_study_has_a_key():
    from nkreview.qt import worker as wk
    lab = two_discs()
    keep = with_fake_models({"nuclei_ft": lab})
    old_load = wk.load_image
    wk.load_image = lambda path: np.full((120, 120, 3), 200, np.uint8)
    try:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d); image = folder / "a.tif"; image.write_bytes(b"x")
            p = CellposeParams(models_key=segment.models_key([FT], ROUNDS))
            w = wk.CellposeWorker.__new__(wk.CellposeWorker)
            w.stain_vectors, w.models, w.rounds = None, [FT], ROUNDS
            w._prepare(folder, image, p, False, True)
            assert segment.is_prepared(folder, image, p, True)
            assert len(segment.cached_pale(folder, image)) == 2          # flat discs are pale
    finally:
        models.run = keep; wk.load_image = old_load


def test_resegmenting_a_judged_image_carries_its_judgements_over():
    import json
    from nkreview import objects as ob
    from nkreview.qt import worker as wk
    from nkreview.state import Review
    lab = two_discs()
    keep = with_fake_models({"nuclei_ft": lab, "instanseg": lab})
    old_load = wk.load_image
    img = np.full((120, 120, 3), 200, np.uint8); img[lab > 0] = 140
    wk.load_image = lambda path: img
    try:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d); image = folder / "a.tif"; image.write_bytes(b"x")
            w = wk.CellposeWorker.__new__(wk.CellposeWorker)
            w.stain_vectors, w.models, w.rounds = None, [FT], ROUNDS
            p1 = CellposeParams(models_key=segment.models_key([FT], ROUNDS))
            w._prepare(folder, image, p1, False, True)
            rv = Review.load(folder, image); rv.confirmed = [2]; rv.save(folder, image)
            w.models = [IS, FT]                                  # InstanSeg first: ids may change
            p2 = CellposeParams(models_key=segment.models_key(w.models, ROUNDS))
            w._prepare(folder, image, p2, False, True)
            assert not segment.is_stale(folder, image, p2)
            f = json.loads(Review.path(folder, image).read_text())
            assert [k for k, e in f["labels"][ob.EXISTS].items() if e["final"]["value"] == ob.NUCLEUS] == ["2"]
            assert list((Review.path(folder, image).parent / "backup-resegmented").glob("*_review.json"))
    finally:
        models.run = keep; wk.load_image = old_load


def test_judgements_survive_a_changed_setting_and_are_backed_up_first():
    import json
    from dataclasses import replace as rep
    from nkreview import objects as ob
    from nkreview.qt import worker as wk
    from nkreview.state import Review
    lab = two_discs()
    keep = with_fake_models({"nuclei_ft": lab, "instanseg": lab[::-1].copy()})
    old_load = wk.load_image
    img = np.full((120, 120, 3), 200, np.uint8); img[lab > 0] = 140
    wk.load_image = lambda path: img
    try:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d); image = folder / "a.tif"; image.write_bytes(b"x")
            w = wk.CellposeWorker.__new__(wk.CellposeWorker)
            w.stain_vectors, w.models, w.rounds = None, [FT], ROUNDS
            p1 = CellposeParams(models_key=segment.models_key([FT], ROUNDS))
            w._prepare(folder, image, p1, False, True)
            rv = Review.load(folder, image); rv.confirmed = [1]; rv.save(folder, image)
            w.models = [IS]                                     # mirrored labels: id 1 now sits elsewhere
            p2 = rep(p1, diameter=55.0, models_key=segment.models_key([IS], ROUNDS))
            w._prepare(folder, image, p2, False, True)
            f = json.loads(Review.path(folder, image).read_text())
            drawn = [k for k, o in f["objects"].items() if o.get("origin") == "drawn"]
            assert drawn == [str(ob.MANUAL_ID_BASE)], "the confirmed nucleus kept its own contour"
            assert list((Review.path(folder, image).parent / "backup-resegmented").glob("*_review.json"))
    finally:
        models.run = keep; wk.load_image = old_load


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
