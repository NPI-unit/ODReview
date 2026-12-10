"""Candidates of a reference study with their truth label, for fit_checker.py.

    ./.venv/bin/python -m nkreview.adapt.checker_data "ODReview reference" data.npz [skip.tif …]

Only the adapt part (constitution I: the test part is never trained on). A candidate
is a nucleus when it matches a reviewed one (IoU ≥ 0.5, as the benchmark counts).
"""

from __future__ import annotations

import sys
import numpy as np


def collect(study, skip: tuple[str, ...] = (), progress=print) -> dict:
    """`skip`: file names left out (e.g. an image whose review is not complete)."""
    from ..detection import checker
    from ..detection.evaluate import app_labels, drop, ignored, match, split_of, truth_labels
    from ..detection.detect import candidates
    from ..segment import image_pixel_size
    from ..state import load_image
    Xs, ys, names = [], [], []
    for info in study.images():
        if split_of(info) != "adapt" or info.path.name in skip:
            continue
        t = truth_labels(study, info)
        if t is None:
            continue
        c = candidates(load_image(info.path), image_pixel_size(info.path), dab_labels=app_labels(study.settings, info))
        margin = study.settings.edge_margin
        t = drop(t, margin)
        kept = drop(c.labels, margin, ignored(study, info, t.shape))        # edge, unsure, left open: not learned
        hit = set(match(t, c.labels).values())
        use = np.array([(kept == k + 1).any() for k in range(len(c.sources))], bool)
        y = np.array([k + 1 in hit for k in range(len(c.sources))], int)[use]
        Xs.append(c.features[use]); ys.append(y); names.append(info.path.name)
        progress(f"{info.path.name}: {len(y)} candidates, {y.sum()} nuclei")
    if not Xs:
        raise RuntimeError("No reviewed image in the adapt part.")
    return {"X": np.vstack(Xs), "y": np.concatenate(ys), "groups": np.repeat(np.arange(len(ys)), [len(y) for y in ys]),
            "features": np.array(checker.FEATURES), "images": np.array(names)}


def main() -> int:
    from ..study import list_studies
    study = next((s for s in list_studies() if s.name == sys.argv[1]), None)
    if study is None:
        print(f"No study named “{sys.argv[1]}”."); return 1
    np.savez(sys.argv[2], **collect(study, tuple(sys.argv[3:])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
