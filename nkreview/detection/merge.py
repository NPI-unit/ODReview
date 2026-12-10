"""Join the proposals of several models into one label image (research R1).

Models in order of trust: an object of a later model that matches an earlier one
only adds its vote; one on free ground is added; a fragment of an existing object
(mostly inside it without matching it) is dropped."""

from __future__ import annotations

import numpy as np

SAME_IOU = 0.3        # this much overlap = the same nucleus
INSIDE = 0.5          # this much of an object inside an existing one = a fragment of it


def merge(proposals: dict[str, np.ndarray]) -> tuple[np.ndarray, list[set[str]]]:
    """(labels 1..n, sources[k] = models that proposed object k+1)."""
    out = None
    sources: list[set[str]] = []
    for name, lab in proposals.items():
        lab = np.asarray(lab, np.int32)
        if out is None:
            out = np.zeros(lab.shape, np.int32)
        n_new = int(lab.max()) + 1
        both = (lab > 0) & (out > 0)
        pair, inter = np.unique(lab[both].astype(np.int64) * (len(sources) + 1) + out[both], return_counts=True)
        a_new, a_old = np.bincount(lab.ravel(), minlength=n_new), np.bincount(out.ravel(), minlength=len(sources) + 1)
        best: dict[int, tuple[int, int]] = {}          # new id -> (overlap, old id) with the largest overlap
        for code, n in zip(pair, inter):
            i, j = divmod(int(code), len(sources) + 1)
            if n > best.get(i, (0, 0))[0]:
                best[i] = (int(n), j)
        for i in range(1, n_new):
            if a_new[i] == 0:
                continue
            n, j = best.get(i, (0, 0))
            if j and n / (a_new[i] + a_old[j] - n) >= SAME_IOU:
                sources[j - 1].add(name)
            elif n / a_new[i] < INSIDE:
                free = (lab == i) & (out == 0)
                if free.any():
                    sources.append({name})
                    out[free] = len(sources)
    return (out if out is not None else np.zeros((0, 0), np.int32)), sources
