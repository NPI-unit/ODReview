"""Candidate nuclei from several models, all on the enhanced image (contrast.py).
The models only propose; merge.py joins them, checker.py sorts out the wrong ones.

Cellpose 3 'nuclei' is not in Cellpose 4 (the app's), so it runs in its own process
from the engine's cellpose3 folder (as in ErysReview): the two cannot share an import.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

NUCLEUS_UM = 10.0     # Ø the nuclei model is asked for; 34 px at 0.293 µm/px tested best (R1)


def cellpose3_dir() -> Path | None:
    from ..paths import app_support_dir
    for d in (app_support_dir() / "cellpose3",
              Path.home() / "Library" / "Application Support" / "Erys" / "cellpose3"):
        if (d / "cellpose").is_dir():
            return d
    return None


_CP3 = r"""
import sys, numpy as np
from cellpose import models, core
x = np.load(sys.argv[1])
m = models.CellposeModel(gpu=core.use_gpu(), model_type="nuclei")
np.save(sys.argv[2], np.asarray(m.eval(x, channels=[0, 0], diameter=float(sys.argv[3]))[0], np.int32))
"""


def nuclei_cp3(display: np.ndarray, pixel_size: float) -> np.ndarray:
    """Cellpose 3 'nuclei' on the inverted enhanced image (nuclei bright, as it was trained)."""
    d = cellpose3_dir()
    if d is None:
        raise RuntimeError("Cellpose 3 is not installed (engine folder 'cellpose3' missing).")
    with tempfile.TemporaryDirectory() as t:
        src, dst = Path(t) / "in.npy", Path(t) / "out.npy"
        np.save(src, 255 - display[..., 0])
        env = {**os.environ, "PYTHONPATH": str(d)}
        r = subprocess.run([sys.executable, "-c", _CP3, str(src), str(dst), str(NUCLEUS_UM / pixel_size)],
                           env=env, cwd=t, capture_output=True, text=True)   # cwd: no stray cv2.py etc.
        if r.returncode != 0:
            raise RuntimeError(f"Cellpose 3 failed: {r.stderr.strip().splitlines()[-1:]}")
        return np.load(dst)


FT_MODEL = "models/cellpose3_finetuned/nuclei_cwide_20261208"   # under app_support_dir(); recipe: <file>.json

_CP3_FT = r"""
import sys, json, numpy as np
from cellpose import models, core
x = np.load(sys.argv[1]); r = json.load(open(sys.argv[3]))["eval"]
m = models.CellposeModel(gpu=core.use_gpu(), pretrained_model=sys.argv[4])
np.save(sys.argv[2], np.asarray(m.eval(x, channels=[0, 0], diameter=r["diameter"],
        cellprob_threshold=r["cellprob_threshold"], flow_threshold=r["flow_threshold"])[0], np.int32))
"""


def nuclei_ft(original: np.ndarray) -> np.ndarray:
    """Fine-tuned Cellpose 3 nuclei on the inverted wide contrast of the original (own input,
    so the study's display image is ignored). Not in NAMES: the checker only counts it as a vote."""
    from ..paths import app_support_dir
    from .contrast import contrast_wide
    model = app_support_dir() / FT_MODEL
    recipe = model.with_name(model.name + ".json")
    if not model.is_file() or not recipe.is_file():
        raise RuntimeError(f"Fine-tuned nuclei model missing: {model} (and {recipe.name}).")
    d = cellpose3_dir()
    if d is None:
        raise RuntimeError("Cellpose 3 is not installed (engine folder 'cellpose3' missing).")
    with tempfile.TemporaryDirectory() as t:
        src, dst = Path(t) / "in.npy", Path(t) / "out.npy"
        np.save(src, 255 - contrast_wide(original))
        env = {**os.environ, "PYTHONPATH": str(d)}
        r = subprocess.run([sys.executable, "-c", _CP3_FT, str(src), str(dst), str(recipe), str(model)],
                           env=env, cwd=t, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"Cellpose 3 (fine-tuned) failed: {r.stderr.strip().splitlines()[-1:]}")
        return np.load(dst)


def instanseg(display: np.ndarray, pixel_size: float) -> np.ndarray:
    """InstanSeg brightfield nuclei on the enhanced image (nuclei dark)."""
    from ..segment import CellposeParams, run_instanseg
    return run_instanseg(display, CellposeParams(model="instanseg", pixel_size=pixel_size))


def instanseg_original(display: np.ndarray, pixel_size: float, original: np.ndarray | None = None) -> np.ndarray:
    """InstanSeg on the original RGB: misses pale nuclei, but draws dark and elongated ones best."""
    from ..segment import CellposeParams, run_instanseg
    return run_instanseg(original, CellposeParams(model="instanseg", pixel_size=pixel_size))


def dab(original: np.ndarray, params, stain_vectors=None) -> np.ndarray:
    """The app's own segmentation (study settings, usually InstanSeg on the DAB channel):
    good for stained nuclei, blind to unstained ones."""
    from ..segment import run_cellpose
    return run_cellpose(original, params, stain_vectors)


# Order = trust: the first one's contour wins where models agree (merge.py).
NAMES = ("dab", "instanseg_rgb", "nuclei", "instanseg")


def propose(original: np.ndarray, display: np.ndarray, pixel_size: float, dab_params=None,
            stain_vectors=None, dab_labels: np.ndarray | None = None) -> dict[str, np.ndarray]:
    """All proposers in trust order. 'dab' needs the study's segmentation params, or its
    cached result as `dab_labels`; without either it is left out."""
    out = {}
    if dab_labels is not None:
        out["dab"] = dab_labels
    elif dab_params is not None:
        out["dab"] = dab(original, dab_params, stain_vectors)
    out["instanseg_rgb"] = instanseg_original(display, pixel_size, original)
    out["nuclei"] = nuclei_cp3(display, pixel_size)
    out["instanseg"] = instanseg(display, pixel_size)
    return out
