"""The study's models in rank order → one result, split into rounds (research R4, R6).

Several models: round 1 = found by at least `agree_min` of them, round 2 = the rest.
One model: round 2 = pale objects (less than `pale_grey` grey values darker than the local
background, the definition of evaluate.pale_ids), round 1 = the others. No Qt, no files."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .contrast import flatten
from .merge import merge

AGREE_MIN = 2
PALE_GREY = 15.0


@dataclass
class Ranked:
    labels: np.ndarray            # 1..n
    found_by: list                # found_by[k]: sorted model names of object k+1
    round_of: list                # round_of[k]: 1 or 2


def rank(proposals: dict[str, np.ndarray], img: np.ndarray, rounds: dict) -> Ranked:
    """`proposals` in rank order (the first model's contour wins where they agree)."""
    if not proposals:
        return Ranked(np.zeros(img.shape[:2], np.int32), [], [])
    labels, sources = merge(proposals)
    found_by = [sorted(s) for s in sources]
    if len(proposals) >= 2:
        need = int(rounds.get("agree_min") or AGREE_MIN)
        round_of = [1 if len(f) >= need else 2 for f in found_by]
    else:
        f = flatten(img)
        n = np.bincount(labels.ravel(), minlength=len(found_by) + 1)
        s = np.bincount(labels.ravel(), weights=f.ravel(), minlength=len(found_by) + 1)
        limit = float(rounds.get("pale_grey", PALE_GREY))
        round_of = [1 if n[k] and s[k] / n[k] <= -limit else 2 for k in range(1, len(found_by) + 1)]
    return Ranked(labels, found_by, round_of)


def split(r: Ranked) -> tuple[np.ndarray, list[int]]:
    """(round 1 as labels 1..m in the original order, indices k of the round-2 objects)."""
    lut = np.zeros(len(r.round_of) + 1, np.int32)
    m = 0
    for k, rd in enumerate(r.round_of):
        if rd == 1:
            m += 1
            lut[k + 1] = m
    return lut[r.labels], [k for k, rd in enumerate(r.round_of) if rd == 2]
