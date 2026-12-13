"""Review file schema 1 (ODReview 0.11) → schema 2 (spec 003, contract review-file-v2.md).

tests/fixtures/v1 holds real 0.11 review files. Each one is loaded, saved (now schema 2, the
original in backup-0.11/), and loaded again: everything the app reads must be the same.
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import copy
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nkreview.state import MANUAL_ID_BASE, OWNER, Review, cache_dir

FIX = Path(__file__).parent / "fixtures" / "v1"
LEGACY = ("confirmed", "discarded", "decisions", "manual", "classification")
KEEP = ("proposals", "notes", "note", "marks", "i0_fields", "i0_seed", "i0_auto", "i0_auto_key",
        "display", "method", "threshold", "roi", "reviewed", "workflow", "counted")


def seen(rv: Review) -> dict:
    """What the app reads from a review."""
    d = {k: copy.deepcopy(getattr(rv, k)) for k in LEGACY + KEEP}
    d["confirmed"], d["discarded"] = sorted(d["confirmed"]), sorted(d["discarded"])
    return d


def place(root: Path, data: dict, name="img_001") -> tuple[Path, Path]:
    img = root / f"{name}.tif"
    img.write_bytes(b"not really a tiff " + name.encode())
    p = Review.path(root, img); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return img, p


def test_real_files_round_trip():
    assert len(list(FIX.glob("*.json"))) >= 10
    for f in sorted(FIX.glob("*.json")):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            orig = f.read_bytes()
            img, p = place(root, orig)
            before = seen(Review.load(root, img))
            Review.load(root, img).save(root, img)
            d = json.loads(p.read_text("utf-8"))
            assert d["schema"] == 2 and not any(k in d for k in LEGACY), f.name
            assert d["image_id"]["name"] == img.name and len(d["image_id"]["sha256"]) == 64
            bak = cache_dir(root) / "backup-0.11" / p.name
            assert bak.read_bytes() == orig, "the original is kept as it was"
            after = seen(Review.load(root, img))
            assert after == before, (f.name, {k for k in before if before[k] != after[k]})
            first = p.read_text("utf-8")
            Review.load(root, img).save(root, img)
            assert p.read_text("utf-8") == first, "loading and saving again changes nothing"
            assert bak.read_bytes() == orig, "the backup is never overwritten"


def test_mapping_classes_quality_drawn():
    v1 = {"confirmed": [3, MANUAL_ID_BASE], "discarded": [5],
          "decisions": {"3": {"value": "positive", "by": "", "at": "2026-12-01T10:00:00",
                              "changed_from": {"value": "unsure", "by": "", "at": "2026-12-01T09:00:00",
                                               "changed_from": None}},
                        "5": {"value": "not_nucleus", "by": "", "at": "2026-12-01T10:01:00", "changed_from": None},
                        "8": {"value": "unsure", "by": "", "at": "2026-12-01T10:02:00", "changed_from": None},
                        str(MANUAL_ID_BASE): {"value": "nucleus", "by": "drawn", "at": "x", "changed_from": None}},
          "manual": [[[1, 1], [9, 1], [9, 9]]], "classification": "exclude",
          "proposals": [{"poly": [[0, 0], [2, 0], [2, 2]], "src": "nuclei", "p": 0.4, "state": "rejected"}]}
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        img, p = place(root, v1)
        before = seen(Review.load(root, img))
        Review.load(root, img).save(root, img)
        d = json.loads(p.read_text("utf-8"))
        ex = d["labels"]["exists"]
        assert ex["3"]["by"][OWNER]["value"] == "nucleus" and ex["3"]["final"]["value"] == "nucleus"
        assert ex["5"]["by"][OWNER]["value"] == "not" and ex["8"]["by"][OWNER]["value"] == "unsure"
        assert d["labels"]["class"]["3"]["by"][OWNER]["value"] == "positive"
        assert d["objects"][str(MANUAL_ID_BASE)]["origin"] == "drawn"
        assert d["objects"][str(MANUAL_ID_BASE)]["contour"] == [[1, 1], [9, 1], [9, 9]]
        assert d["image_labels"]["quality"]["final"]["value"] == "unusable"
        assert d["proposals"][0]["state"] == "rejected", "rejected candidates stay (raw data, spec 9a)"
        assert seen(Review.load(root, img)) == before


def test_other_reviewers_and_raw_values_survive():
    """A second reviewer's judgements and the continuous values (probability, rim) are kept
    when the owner edits and saves (spec 9a: thresholds apply when reading only)."""
    v2 = {"schema": 2, "image_id": {"name": "img_001.tif", "sha256": "0" * 64},
          "objects": {"7": {"type": "nucleus", "origin": "model", "found_by": ["nuclei_ft"],
                            "probability": 0.12, "hidden": True, "rim": {"slope_pct_per_um": 41.0, "width_um": 1.0}}},
          "labels": {"exists": {"7": {"by": {"R-7F3K": {"value": "not", "at": "a", "changed_from": None}},
                                      "final": None}}},
          "image_labels": {}}
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        img, p = place(root, v2)
        rv = Review.load(root, img)
        assert 7 not in rv.confirmed and 7 not in rv.discarded, "another reviewer's view is not the owner's"
        from nkreview.review import decisions as dc
        dc.decide(rv, 7, "nucleus")
        rv.save(root, img)
        d = json.loads(p.read_text("utf-8"))
        by = d["labels"]["exists"]["7"]["by"]
        assert by["R-7F3K"]["value"] == "not" and by[OWNER]["value"] == "nucleus"
        assert d["labels"]["exists"]["7"]["final"] is None, "two reviewers disagree: no final yet"
        o = d["objects"]["7"]
        assert o["probability"] == 0.12 and o["hidden"] is True and o["rim"]["width_um"] == 1.0
        assert not (cache_dir(root) / "backup-0.11").exists(), "schema 2 files need no backup"



def test_trim_choice_and_quality_reason_survive():
    v1 = {"confirmed": [MANUAL_ID_BASE], "manual": [[[1, 1], [9, 1], [9, 9]]],
          "decisions": {str(MANUAL_ID_BASE): {"value": "nucleus", "by": "drawn", "at": "x", "changed_from": None}}}
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        img, p = place(root, v1)
        rv = Review.load(root, img)
        rv.save(root, img)
        rv = Review.load(root, img)
        rv.objects[str(MANUAL_ID_BASE)]["contour_choice"] = "trim"
        rv.objects.setdefault("4", {"type": "nucleus", "origin": "model", "found_by": []})["contour_choice"] = "keep"
        rv.classification = "exclude"
        rv.image_labels["quality"] = {"by": {}, "final": None, "reason": "Blurred", "note": "out of focus"}
        rv.save(root, img)
        d = json.loads(p.read_text("utf-8"))
        assert d["objects"][str(MANUAL_ID_BASE)]["contour_choice"] == "trim"
        assert d["objects"][str(MANUAL_ID_BASE)]["contour"] == [[1, 1], [9, 1], [9, 9]]
        assert d["objects"]["4"]["contour_choice"] == "keep"
        q = d["image_labels"]["quality"]
        assert q["final"]["value"] == "unusable" and q["reason"] == "Blurred" and q["note"] == "out of focus"
        assert Review.load(root, img).classification == "exclude"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
