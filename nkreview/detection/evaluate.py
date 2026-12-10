"""Comparing detected nuclei with the reviewed truth of a reference study
(constitution I). Used by tools/benchmark.py and for training the checker."""

from __future__ import annotations

import numpy as np

from ..segment import cached_cellpose, polygon_mask
from ..state import MANUAL_ID_BASE, Review, load_image
from .contrast import flatten

IOU = 0.5
PALE_GREY = 15.0


def split_of(info) -> str:
    return "adapt" if "adapt" in (p.lower() for p in info.path.relative_to(info.folder).parts[:-1]) else "test"


def app_labels(settings, info, img: np.ndarray | None = None) -> np.ndarray:
    """What the app shows today: its segmentation (cached, or run when `img` is given and
    there is no cache), area limits applied."""
    from ..analysis import area_limits
    from ..segment import params_for_image, run_cellpose
    cp = cached_cellpose(info.folder, info.path, settings.cellpose)
    if cp is None and img is not None:
        cp = run_cellpose(img, params_for_image(info.path, settings.cellpose), settings.stain_vectors)
    if cp is None:
        raise RuntimeError(f"{info.path.name}: not segmented yet (File → Segmentation…)")
    lab = cp.copy()
    lo, hi = area_limits(settings, info.path)
    if lo > 0 or hi > 0:
        sizes = np.bincount(lab.ravel()); drop = (sizes < lo) | ((hi > 0) & (sizes > hi)); drop[0] = False
        lab[drop[lab]] = 0
    return lab


def truth_labels(study, info) -> np.ndarray | None:
    """Label image of the reviewed truth (None: image not reviewed)."""
    rv = Review.load(info.folder, info.path)
    if not rv.reviewed:
        return None
    cp = cached_cellpose(info.folder, info.path, study.settings.cellpose)
    shape = cp.shape if cp is not None else load_image(info.path).shape[:2]
    out = np.zeros(shape, np.int32)
    k = 0
    discarded = set(rv.discarded)
    for cid in rv.confirmed:
        if cid < MANUAL_ID_BASE and cp is not None and cid not in discarded and (cp == cid).any():
            k += 1; out[cp == cid] = k
    for i, poly in enumerate(rv.manual):
        if MANUAL_ID_BASE + i not in discarded:
            k += 1; out[polygon_mask(shape, poly)] = k
    return out


def ignored(study, info, shape) -> np.ndarray:
    """Where neither side is scored: nuclei marked unsure, and ones left open in a finished
    image (Finish anyway). The image edge is handled in drop()."""
    rv = Review.load(info.folder, info.path)
    cp = cached_cellpose(info.folder, info.path, study.settings.cellpose)
    out = np.zeros(shape, bool)
    decided = set(rv.confirmed) | set(rv.discarded)
    if cp is not None:
        ids = np.unique(cp[cp > 0])
        open_ = [c for c in ids if int(c) not in decided]      # unsure is not decided either
        out |= np.isin(cp, open_)
    for p in rv.proposals or []:
        if p["state"] in ("", "unsure"):
            out |= polygon_mask(shape, p["poly"])
    return out


def drop(labels: np.ndarray, margin: int, ignore: np.ndarray | None = None) -> np.ndarray:
    """Objects within `margin` px of the edge, or mostly in `ignore`, removed (constitution I:
    what the reviewer deliberately left out is neither a hit nor a miss)."""
    from scipy import ndimage as ndi
    out = labels.copy()
    H, W = labels.shape
    n = int(labels.max())
    if not n:
        return out
    share = (ndi.mean(ignore.astype(float), labels, np.arange(1, n + 1)) if ignore is not None
             else np.zeros(n))
    for k, sl in enumerate(ndi.find_objects(labels), start=1):
        if sl is None:
            continue
        edge = margin > 0 and (sl[0].start < margin or sl[1].start < margin or H - sl[0].stop < margin
                               or W - sl[1].stop < margin)
        if edge or share[k - 1] > 0.5:
            out[sl][labels[sl] == k] = 0
    return out


def match(truth: np.ndarray, pred: np.ndarray) -> dict[int, int]:
    """truth id -> pred id, one to one, IoU ≥ 0.5 (then each pair is unique anyway)."""
    both = (truth > 0) & (pred > 0)
    if not both.any():
        return {}
    n_p = int(pred.max()) + 1
    pair, inter = np.unique(truth[both].astype(np.int64) * n_p + pred[both], return_counts=True)
    at, ap = np.bincount(truth.ravel()), np.bincount(pred.ravel())
    out = {}
    for code, n in zip(pair, inter):
        t, p = divmod(int(code), n_p)
        if n / (at[t] + ap[p] - n) >= IOU:
            out[t] = p
    return out


def pale_ids(img: np.ndarray, truth: np.ndarray) -> set[int]:
    f = flatten(img)
    n = np.bincount(truth.ravel())
    s = np.bincount(truth.ravel(), weights=f.ravel())
    return {t for t in range(1, len(n)) if n[t] and s[t] / n[t] > -PALE_GREY}
