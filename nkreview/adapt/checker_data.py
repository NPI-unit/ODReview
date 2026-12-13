"""Candidates of a reference study with their truth label, for fit_checker.py.

    ./.venv/bin/python -m nkreview.adapt.checker_data "ODReview reference" data.npz [skip.tif …]

Only the adapt part (constitution I: the test part is never trained on). A candidate
is a nucleus when it matches a reviewed one (IoU ≥ 0.5, as the benchmark counts).
"""

from __future__ import annotations

import sys
import numpy as np


HOLD_BACK = 0.2          # research R8: a fifth of the subjects is never trained on


def held_out(subjects) -> set[str]:
    """The subjects held back for comparing old and new checker. Chosen by a hash of the name, so
    the choice is the same every time and a new subject does not reshuffle the old ones; at least
    one when there are two or more, none when there is one."""
    import hashlib
    subs = sorted(set(subjects))
    if len(subs) < 2:
        return set()
    rank = {x: int(hashlib.sha1(x.encode("utf-8")).hexdigest(), 16) % 1000 / 1000 for x in subs}
    out = {x for x in subs if rank[x] < HOLD_BACK}
    return out or {min(subs, key=rank.get)}


def final_truth(study, info):
    """(truth labels, ignore mask) from final results only (spec 003 §5): a nucleus where the final
    judgement says nucleus, a negative where it says not; disputed, unsure and undecided objects
    are neither (ignore). None: the image is not reviewed or has no judgements yet."""
    from ..objects import EXISTS, MANUAL_ID_BASE, NUCLEUS, NOT
    from ..segment import cached_cellpose, polygon_mask
    from ..state import Review, load_image
    rv = Review.load(info.folder, info.path)
    entries = (rv.labels or {}).get(EXISTS) or {}
    if not rv.reviewed or not entries:
        return None
    cp = cached_cellpose(info.folder, info.path, study.settings.cellpose)
    shape = cp.shape if cp is not None else load_image(info.path).shape[:2]
    truth, ignore = np.zeros(shape, np.int32), np.zeros(shape, bool)
    judged = set()
    k = 0
    for sid, entry in entries.items():
        if not sid.isdigit():
            continue
        oid = int(sid)
        if oid >= MANUAL_ID_BASE:
            i = oid - MANUAL_ID_BASE
            if i >= len(rv.manual):
                continue
            m = polygon_mask(shape, rv.manual[i])
        elif cp is not None:
            m = cp == oid
        else:
            continue
        judged.add(oid)
        final = ((entry or {}).get("final") or {}).get("value")
        if final == NUCLEUS:
            k += 1; truth[m] = k
        elif final != NOT:                       # disputed, unsure: never learned from
            ignore |= m
    if cp is not None:                           # segmented but never judged: undecided
        open_ = [c for c in np.unique(cp[cp > 0]) if int(c) not in judged]
        ignore |= np.isin(cp, open_)
    for p in rv.proposals or []:
        if p.get("state") in ("", "unsure"):
            ignore |= polygon_mask(shape, p["poly"])
    return truth, ignore & (truth == 0)


def collect_final(study, progress=print) -> dict:
    """Training data for "learn from my decisions": final results of the study's reviewed images,
    the held-back subjects left out (they are for comparing old and new)."""
    from ..detection import checker
    from ..detection.evaluate import drop, match
    from ..detection.detect import candidates
    from ..segment import image_pixel_size
    from ..state import load_image
    images = study.images()
    back = held_out(i.proband for i in images)
    Xs, ys, names = [], [], []
    for info in images:
        if info.proband in back:
            continue
        got = final_truth(study, info)
        if got is None:
            continue
        t, ign = got
        c = candidates(load_image(info.path), image_pixel_size(info.path))
        margin = study.settings.edge_margin
        t = drop(t, margin)
        kept = drop(c.labels, margin, ign)
        hit = set(match(t, c.labels).values())
        use = np.array([(kept == k + 1).any() for k in range(len(c.sources))], bool)
        y = np.array([k + 1 in hit for k in range(len(c.sources))], int)[use]
        Xs.append(c.features[use]); ys.append(y); names.append(info.path.name)
        progress(f"{info.path.name}: {len(y)} candidates, {y.sum()} nuclei")
    if not Xs:
        raise RuntimeError("No image with final results outside the held-back subjects.")
    return {"X": np.vstack(Xs), "y": np.concatenate(ys), "groups": np.repeat(np.arange(len(ys)), [len(y) for y in ys]),
            "features": np.array(checker.FEATURES), "images": np.array(names), "held_out": np.array(sorted(back))}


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
