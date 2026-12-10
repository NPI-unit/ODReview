"""The two stages together (research R1): enhance, propose, merge, check."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import checker
from .contrast import contrast_rgb, flatten
from .merge import merge
from .proposers import propose


@dataclass
class Candidates:
    labels: np.ndarray          # merged candidates 1..n
    sources: list               # models per candidate
    features: np.ndarray        # checker.FEATURES per candidate


def candidates(original: np.ndarray, pixel_size: float, display: np.ndarray | None = None,
               dab_params=None, stain_vectors=None, dab_labels: np.ndarray | None = None) -> Candidates:
    if display is None:
        display = contrast_rgb(original)
    lab, src = merge(propose(original, display, pixel_size, dab_params, stain_vectors, dab_labels))
    X = checker.features(lab, src, display[..., 0], flatten(original), pixel_size)
    return Candidates(lab, src, X)


def keep(c: Candidates, model: dict | None) -> tuple[np.ndarray, np.ndarray]:
    """(labels of the kept candidates renumbered 1..k, their probabilities). No model: all kept.
    What today's segmentation ('dab') proposed is always kept: the checker only judges what
    the new models add, so detection never finds less than before (constitution I).
    shortcut: drop this rule once the checker is trained on several image series."""
    p = checker.predict(model, c.features) if model else np.ones(len(c.sources))
    ok = (p >= (model["threshold"] if model else 0.0)) | np.array(["dab" in s for s in c.sources], bool)
    lut = np.zeros(len(ok) + 1, np.int32)
    lut[1:][ok] = np.arange(1, ok.sum() + 1)
    return lut[c.labels], p[ok]
