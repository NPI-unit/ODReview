"""T060 (spec 003 §5, research R8): training data only from final results; 20 % of the
subjects held back, by subject, never trained on.

Run: .venv/bin/python tests/test_checker_data.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np
from PIL import Image

from nkreview.adapt.checker_data import final_truth, held_out
from nkreview.study import Study


def test_held_out_is_a_fifth_of_the_subjects_stable_and_never_empty():
    subs = [f"P{i:02d}" for i in range(20)]
    out = held_out(subs)
    assert 2 <= len(out) <= 7 and out <= set(subs)
    assert held_out(subs) == out                              # same every time
    assert held_out(subs + ["P99"]) - {"P99"} == out          # a new subject does not reshuffle
    assert len(held_out(["only"])) == 0                       # one subject: nothing to hold back
    assert len(held_out(["a", "b"])) == 1                     # at least one when there are two


def _image_with_review(labels):
    folder = Path(tempfile.mkdtemp()).resolve()
    img = np.full((60, 60, 3), 200, np.uint8); Image.fromarray(img).save(folder / "a.tif")
    s = Study.from_dict({"name": "T", "target": "kern", "folders": [str(folder)]})
    from nkreview import segment
    lab = np.zeros((60, 60), np.int32); lab[5:15, 5:15] = 1; lab[20:30, 20:30] = 2; lab[40:50, 40:50] = 3
    npz, meta = segment._cp_paths(folder, folder / "a.tif"); npz.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(npz, masks=lab.astype(np.uint16))
    from dataclasses import asdict
    meta.write_text(json.dumps(asdict(segment.params_for_image(folder / "a.tif", s.settings.cellpose))), "utf-8")
    from nkreview.state import Review
    rv = Review(); rv.reviewed = True; rv.labels = {"exists": labels}
    rv.save(folder, folder / "a.tif") if hasattr(rv, "save") else None
    return s, s.images()[0], lab


def test_only_final_results_count():
    agree = {"by": {"R-A": {"value": "nucleus"}, "R-B": {"value": "nucleus"}}, "final": {"value": "nucleus"}}
    dispute = {"by": {"R-A": {"value": "nucleus"}, "R-B": {"value": "not"}}, "final": None}
    rejected = {"by": {"R-A": {"value": "not"}}, "final": {"value": "not"}}
    s, info, lab = _image_with_review({"1": agree, "2": dispute, "3": rejected})
    got = final_truth(s, info)
    assert got is not None
    truth, ignore = got
    assert truth[lab == 1].all() and not truth[lab == 3].any()      # agreed nucleus yes, rejected no
    assert not truth[lab == 2].any() and ignore[lab == 2].all()     # disputed: neither side
    assert not ignore[lab == 3].any()                               # a final "not" is a real negative


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok   ", n)
