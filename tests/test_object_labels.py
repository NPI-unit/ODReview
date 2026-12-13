"""Label judgements per object in the review file (inspector, spec 2026-12-11).

Run: .venv/bin/python tests/test_object_labels.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()

from nkreview.objects import object_label, set_object_label


def test_set_and_read_a_label():
    labels = {}
    set_object_label(labels, "ki67", 7, "pos")
    assert object_label(labels, "ki67", 7) == "pos"
    assert object_label(labels, "ki67", 8) is None


def test_other_reviewers_stay():
    labels = {"ki67": {"7": {"by": {"R-OTHR": {"value": "neg"}}, "final": None}}}
    set_object_label(labels, "ki67", 7, "pos")
    assert labels["ki67"]["7"]["by"]["R-OTHR"]["value"] == "neg"
    assert object_label(labels, "ki67", 7) == "pos"


def test_none_clears_and_survives_save_roundtrip():
    from PIL import Image
    from nkreview.state import Review
    folder = Path(tempfile.mkdtemp()); img = folder / "a.png"
    Image.new("RGB", (4, 4)).save(img)
    rv = Review(); set_object_label(rv.labels, "ki67", 3, "pos"); rv.save(folder, img)
    rv = Review.load(folder, img)
    assert object_label(rv.labels, "ki67", 3) == "pos"
    set_object_label(rv.labels, "ki67", 3, None)
    assert "ki67" not in rv.labels


def test_a_pick_in_the_class_group_survives_saving():
    from PIL import Image
    from nkreview.state import Review
    folder = Path(tempfile.mkdtemp()); img = folder / "b.png"
    Image.new("RGB", (4, 4)).save(img)
    rv = Review(); rv.confirmed = [5]; rv.decisions = {"5": {"value": "nucleus", "by": "", "at": "t"}}
    set_object_label(rv.labels, "class", 5, "pos"); set_object_label(rv.labels, "class", 6, "neg")
    rv.save(folder, img); rv = Review.load(folder, img)
    assert object_label(rv.labels, "class", 5) == "pos"
    assert object_label(rv.labels, "class", 6) == "neg"


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
