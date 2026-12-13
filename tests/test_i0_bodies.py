"""I₀ fields keep off cell bodies seen only in enhanced contrast (Finn, 2026-12-11): new fields avoid
pale candidates and dark spots of the contrast image; stored or hand-set fields stay and only get a hint.

Run: .venv/bin/python tests/test_i0_bodies.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np
from PIL import Image

from nkreview.analysis import analyze
from nkreview.state import I0_PER_IMAGE, Review
from nkreview.study import Study


def _setup():
    folder = Path(tempfile.mkdtemp()).resolve()
    img = np.full((200, 200, 3), 225, np.uint8)
    lab = np.zeros((200, 200), np.int32); lab[90:110, 90:110] = 1; img[lab == 1] = 120
    Image.fromarray(img).save(folder / "a.tif")
    s = Study.from_dict({"name": "B", "target": "kern", "folders": [str(folder)]}).settings
    s.i0_scope = I0_PER_IMAGE; s.i0_min, s.i0_max = 200.0, 240.0
    # a pale body covering almost the whole free background, leaving the top-left corner
    poly = [[60, 0], [199, 0], [199, 199], [0, 199], [0, 60], [60, 60]]
    return folder, img, lab, s, poly


def _inside(poly, x, y):
    from nkreview.segment import polygon_mask
    return bool(polygon_mask((200, 200), poly)[int(y), int(x)])


def test_new_fields_keep_off_pale_candidates():
    folder, img, lab, s, poly = _setup()
    rv = Review(); rv.proposals = [{"poly": poly, "src": [], "p": 0.5, "state": ""}]
    res = analyze(folder, folder / "a.tif", img, s, rv, cp=lab.copy())
    assert res.image_fields, "fields found"
    assert not any(_inside(poly, x, y) for x, y in res.image_fields), res.image_fields


def test_stored_field_on_a_body_stays():
    folder, img, lab, s, poly = _setup()
    rv = Review(); rv.proposals = [{"poly": poly, "src": [], "p": 0.5, "state": ""}]
    rv.i0_fields = {"image": [[150, 150], [170, 30], [30, 170]]}
    res = analyze(folder, folder / "a.tif", img, s, rv, cp=lab.copy())
    assert res.image_fields == [[150, 150], [170, 30], [30, 170]]
    assert "i0_on_body" not in res.rows[0]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
