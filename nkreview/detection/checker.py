"""Second stage: how likely each merged candidate is a nucleus (research R1).

Features are computed here, in the app and for training alike. The model is a
file of gradient-boosted trees (same layout as ErysReview's exclusion model),
trained outside the app (nkreview/adapt/fit_checker.py) and predicted with numpy."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

from .proposers import NAMES

FEATURES = ("area_um2", "solidity", "eccentricity", "inside", "ring", "contrast", "inside_sd",
            "darkness", "edge", "votes") + tuple(f"by_{k}" for k in NAMES)


def features(labels: np.ndarray, sources: list[set[str]], display: np.ndarray, flat: np.ndarray,
             pixel_size: float) -> np.ndarray:
    """One row per object 1..n. `display`: the enhanced grey image (uint8, nuclei dark);
    `flat`: grey value minus the local background (contrast.flatten)."""
    from skimage.measure import regionprops
    n = len(sources)
    X = np.zeros((n, len(FEATURES)), np.float64)
    if n == 0:
        return X
    d = display.astype(np.float64)
    ring_lab = ndi.grey_dilation(labels, size=9) * (labels == 0)          # 4 px rim outside each object
    idx = np.arange(1, n + 1)
    cnt = np.maximum(ndi.sum(np.ones_like(d), labels, idx), 1)
    inside = ndi.mean(d, labels, idx)
    inside_sd = np.sqrt(np.maximum(ndi.mean(d * d, labels, idx) - inside ** 2, 0))
    ring = np.array(ndi.mean(d, ring_lab, idx))
    ring = np.where(np.isnan(ring), inside, ring)
    gy, gx = np.gradient(ndi.gaussian_filter(d, 1))
    edge_lab = labels * (ndi.grey_erosion(labels, size=3) != labels)
    edge = np.nan_to_num(np.array(ndi.mean(np.hypot(gy, gx), edge_lab, idx)))
    dark = ndi.mean(flat, labels, idx)
    props = {r.label: r for r in regionprops(labels)}
    for k in range(n):
        r = props.get(k + 1)
        X[k, :3] = (cnt[k] * pixel_size ** 2, r.solidity if r else 0, r.eccentricity if r else 0)
        X[k, 3:9] = (inside[k], ring[k], ring[k] - inside[k], inside_sd[k], dark[k], edge[k])
        X[k, 9] = len(sources[k])
        for j, name in enumerate(NAMES):
            X[k, 10 + j] = name in sources[k]
    return X


def load(path: Path) -> dict:
    m = json.loads(Path(path).read_text("utf-8"))
    if tuple(m["features"]) != FEATURES:
        raise ValueError("Checker model was trained on other features; train it again.")
    m["_trees"] = [{k: np.asarray(v) for k, v in t.items()} for t in m["trees"]]
    return m


def predict(model: dict, X: np.ndarray) -> np.ndarray:
    """Probability per row that it is a nucleus."""
    rows = np.arange(len(X))
    raw = np.full(len(X), float(model["baseline"]))
    for t in model["_trees"]:
        i = np.zeros(len(X), dtype=np.int64)
        for _ in range(len(t["value"])):
            leaf = t["leaf"][i].astype(bool)
            if leaf.all():
                break
            left = X[rows, t["feature"][i]] <= t["threshold"][i]
            i = np.where(leaf, i, np.where(left, t["left"][i], t["right"][i]))
        raw += t["value"][i]
    return 1.0 / (1.0 + np.exp(-raw))
