"""Detection building blocks, without models.

    ./.venv/bin/python tests/test_detection.py        (pytest works too)
"""

from __future__ import annotations

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nkreview.detection.contrast import contrast_rgb, local_contrast  # noqa: E402


def _pale_scene(seed=0):
    """Uneven background with noise, one pale nucleus (−4 grey) and one dark one (−60)."""
    rng = np.random.default_rng(seed)
    h, w = 300, 400
    yy, xx = np.mgrid[:h, :w]
    g = 200 + 15 * xx / w + rng.normal(0, 2, (h, w))
    g[(yy - 150) ** 2 + (xx - 120) ** 2 <= 17 ** 2] -= 4
    g[(yy - 150) ** 2 + (xx - 300) ** 2 <= 17 ** 2] -= 60
    return np.repeat(g[..., None], 3, -1).clip(0, 255).astype(np.uint8), yy, xx


def test_pale_nucleus_stands_out_after_local_contrast():
    img, yy, xx = _pale_scene()
    z = local_contrast(img)
    inside = z[(yy - 150) ** 2 + (xx - 120) ** 2 <= 12 ** 2]
    ring = z[((yy - 150) ** 2 + (xx - 120) ** 2 > 30 ** 2) & ((yy - 150) ** 2 + (xx - 120) ** 2 < 45 ** 2)]
    raw = img[..., 0].astype(float)
    raw_in = raw[(yy - 150) ** 2 + (xx - 120) ** 2 <= 12 ** 2]
    raw_ring = raw[((yy - 150) ** 2 + (xx - 120) ** 2 > 30 ** 2) & ((yy - 150) ** 2 + (xx - 120) ** 2 < 45 ** 2)]
    sep = (np.median(ring) - np.median(inside)) / ring.std()
    sep_raw = (np.median(raw_ring) - np.median(raw_in)) / raw_ring.std()
    assert sep > 2 * sep_raw and sep > 1.5


def test_contrast_rgb_is_display_ready_and_leaves_input_alone():
    img, _, _ = _pale_scene()
    before = img.copy()
    out = contrast_rgb(img)
    assert out.shape == img.shape and out.dtype == np.uint8
    assert np.array_equal(img, before)
    assert out[150, 300, 0] < 30 and out[20, 20, 0] > 100      # dark nucleus dark, background light



def _disc(shape, cy, cx, r):
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    return (yy - cy) ** 2 + (xx - cx) ** 2 <= r * r


def test_merge_votes_adds_and_drops_fragments():
    from nkreview.detection.merge import merge
    sh = (100, 200)
    a = np.zeros(sh, np.int32); a[_disc(sh, 50, 50, 15)] = 1
    b = np.zeros(sh, np.int32); b[_disc(sh, 52, 50, 14)] = 1      # same nucleus
    b[_disc(sh, 50, 150, 15)] = 2                                   # a new one
    b[(np.abs(np.mgrid[:100, :200][0] - 50) < 3) & (np.abs(np.mgrid[:100, :200][1] - 45) < 3)] = 3  # fragment of #1
    lab, src = merge({"dab": a, "nuclei": b})
    assert src == [{"dab", "nuclei"}, {"nuclei"}] and lab.max() == 2
    assert (lab[_disc(sh, 50, 50, 15)] == 1).all()                 # the first model's contour wins


def test_checker_trees_and_keep_rule():
    from nkreview.detection import checker
    from nkreview.detection.detect import Candidates, keep
    # one stump: feature 'votes' <= 1.5 -> -2, else +2
    v = checker.FEATURES.index("votes")
    model = {"features": list(checker.FEATURES), "baseline": 0.0, "threshold": 0.5,
             "trees": [{"feature": [v, 0, 0], "threshold": [1.5, 0, 0], "left": [1, 0, 0], "right": [2, 0, 0],
                        "leaf": [0, 1, 1], "value": [0.0, -2.0, 2.0]}]}
    model["_trees"] = [{k: np.asarray(x) for k, x in t.items()} for t in model["trees"]]
    X = np.zeros((3, len(checker.FEATURES))); X[:, v] = (1, 2, 1)
    assert np.allclose(checker.predict(model, X), 1 / (1 + np.exp([2, -2, 2])))
    lab = np.array([[1, 2, 3]], np.int32)
    out, p = keep(Candidates(lab, [{"nuclei"}, {"nuclei", "instanseg"}, {"dab"}], X), model)
    assert out.tolist() == [[0, 1, 2]] and len(p) == 2             # 1 dropped, 3 kept: today's always stays


def _scene_for_hash():
    rng = np.random.default_rng(3)
    img = rng.normal(200, 4, (120, 150, 3)).clip(0, 255).astype(np.uint8)
    img[40:70, 50:90] -= 70
    return img


def test_contrast_rgb_output_is_unchanged():
    import hashlib
    from nkreview.detection.contrast import contrast_rgb
    img = _scene_for_hash()      # hashes taken before contrast_wide / the clip parameter existed
    assert hashlib.md5(contrast_rgb(img).tobytes()).hexdigest() == "19111887bc9724a1dc6961df1c277c59"
    assert hashlib.md5(contrast_rgb(img, False).tobytes()).hexdigest() == "becd8722fa7461123f906c6bad337124"


def test_contrast_wide_shape_dtype_dark_stays_dark():
    from nkreview.detection import contrast
    img = _scene_for_hash()
    clip = contrast.CLIP
    w = contrast.contrast_wide(img)
    assert contrast.CLIP == clip and w.shape == img.shape[:2] and w.dtype == np.uint8
    assert w[45:65, 55:85].mean() < w[:30].mean() - 50


def test_propose_rejects_unknown_model_and_ft_needs_its_file():
    from nkreview.detection import proposers
    from nkreview.pipeline.nodes.steps import MODELS, Propose
    assert set(proposers.NAMES) < set(MODELS) and MODELS.index("nuclei_ft") == MODELS.index("dab") + 1
    ctx = {"source": None, "image_original": np.zeros((9, 9, 3), np.uint8), "settings": None}
    try:
        Propose().run(ctx, {"model": "nope"}); raise AssertionError("accepted")
    except ValueError as e:
        assert "nope" in str(e)
    old = proposers.FT_MODEL
    proposers.FT_MODEL = "models/none/" + old.rsplit("/", 1)[1]
    try:
        proposers.nuclei_ft(ctx["image_original"]); raise AssertionError("no error")
    except RuntimeError as e:
        assert "missing" in str(e)
    finally:
        proposers.FT_MODEL = old


def test_two_stage_template_is_valid():
    from nkreview.pipeline import template
    template("two_stage").validate()


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print("ok   ", name)
            except Exception as e:          # noqa: BLE001
                failed += 1; print("FAIL ", name, f"{type(e).__name__}: {e}")
    sys.exit(1 if failed else 0)
