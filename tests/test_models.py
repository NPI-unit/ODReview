"""Model registry and catalogue (Segmentation station, plan task 1)."""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from nkreview import segment
from nkreview.detection import models, proposers


def test_catalogue_lists_settings_per_model():
    assert models.CATALOGUE["nuclei_ft"].settings == ()
    assert models.CATALOGUE["cyto3"].settings == ("input", "diameter", "flow", "cellprob")
    assert models.CATALOGUE["cpsam"].settings == ("input", "flow", "cellprob")   # no diameter


def test_cp3_models_need_the_cellpose3_copy():
    keep = proposers.cellpose3_dir
    proposers.cellpose3_dir = lambda: None
    try:
        assert models.available("cyto3") == "needs Cellpose 3"
        try:
            models.run({"name": "cyto3", "params": {}}, np.zeros((8, 8, 3), np.uint8), 0.3, None)
            raise AssertionError("ran without Cellpose 3")
        except models.ModelUnavailable:
            pass
    finally:
        proposers.cellpose3_dir = keep


def test_own_model_with_a_missing_file_is_unavailable():
    with tempfile.TemporaryDirectory() as t:
        e = models.own_model(Path(t) / "gone.pt")
        assert e["name"] == "file:gone" and models.available(e) == "File not found"


def test_cp4_model_runs_through_run_cellpose_with_its_params():
    seen = {}
    keep = segment.run_cellpose

    def fake(img, p, sv=None):
        seen["p"] = p
        return np.ones(img.shape[:2], np.int32)

    segment.run_cellpose = fake
    try:
        out = models.run({"name": "cpsam", "params": {"input": "dab", "flow": 0.6, "cellprob": -1.0}},
                         np.zeros((8, 8, 3), np.uint8), 0.3, None)
    finally:
        segment.run_cellpose = keep
    assert out.shape == (8, 8)
    p = seen["p"]
    assert (p.model, p.input, p.flow_threshold, p.cellprob_threshold) == ("cpsam", "dab", 0.6, -1.0)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
