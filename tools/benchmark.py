"""Detection against the reference set (constitution I, research R3).

    ./.venv/bin/python tools/benchmark.py "ODReview reference"
    ./.venv/bin/python tools/benchmark.py "ODReview reference" --split adapt

The reference set is an ordinary study. Truth per image, as in calibrate.py: the
nuclei confirmed (C) plus the ones drawn (tool 2), only on images marked reviewed
(Enter). Images in a folder named "adapt" are for tuning; all others are the
test part, which nothing may be tuned on. A nucleus counts as pale when it is
less than PALE_GREY grey values darker than its local background.

Detector "current": what the app shows today (the cached segmentation of the
study's settings, area limits applied). "two_stage": enhanced image, four proposers
(today's included), merge, checker of the current detector version. Result: table + JSON under
<app support>/benchmarks/.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nkreview.detection import versions  # noqa: E402
from nkreview.detection.evaluate import app_labels, drop, ignored, match, pale_ids, split_of, truth_labels  # noqa: E402
from nkreview.paths import app_support_dir  # noqa: E402
from nkreview.segment import image_pixel_size  # noqa: E402
from nkreview.state import load_image  # noqa: E402
from nkreview.study import list_studies  # noqa: E402

def detect_current(study, info) -> np.ndarray:
    return app_labels(study.settings, info)


def detect_two_stage(study, info) -> np.ndarray:
    """Enhanced image, three proposers, merge, checker of the current detector version."""
    from nkreview.detection import checker
    from nkreview.detection.detect import candidates, keep
    f = versions.current()
    c = candidates(load_image(info.path), image_pixel_size(info.path), dab_labels=app_labels(study.settings, info))
    lab, _ = keep(c, checker.load(f) if f else None)
    return lab


DETECTORS = {"current": detect_current, "two_stage": detect_two_stage}


def score(img, truth, pred) -> dict:
    m = match(truth, pred)
    pale = pale_ids(img, truth)
    ids = [t for t in range(1, int(truth.max()) + 1) if (truth == t).any()] if truth.max() else []
    dark = [t for t in ids if t not in pale]
    n_pred = len(np.unique(pred[pred > 0]))
    return {"dark": len(dark), "dark_found": sum(t in m for t in dark),
            "pale": len(pale), "pale_found": sum(t in m for t in pale),
            "predicted": n_pred, "false": n_pred - len(m)}


def summary(rows: list[dict]) -> dict:
    tot = {k: sum(r[k] for r in rows) for k in ("dark", "dark_found", "pale", "pale_found", "predicted", "false")}
    pct = lambda a, b: round(100 * a / b, 1) if b else None
    tot["dark_pct"] = pct(tot["dark_found"], tot["dark"])
    tot["pale_pct"] = pct(tot["pale_found"], tot["pale"])
    found = tot["dark_found"] + tot["pale_found"]
    tot["false_per_true"] = round(tot["false"] / found, 2) if found else None
    # spec SC-001/SC-002: ≥ 95 % dark, ≥ 90 % pale, ≤ 1 false per 4 true
    tot["meets_goal"] = bool((tot["dark_pct"] or 0) >= 95 and (tot["pale_pct"] or 0) >= 90
                             and tot["false_per_true"] is not None and tot["false_per_true"] <= 0.25)
    return tot


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("study"); ap.add_argument("--detector", default="current", choices=sorted(DETECTORS))
    ap.add_argument("--split", default="test", choices=("test", "adapt"))
    a = ap.parse_args()
    study = next((s for s in list_studies() if s.name == a.study), None)
    if study is None:
        print(f"No study named “{a.study}”."); return 1
    rows = []
    for info in study.images():
        if split_of(info) != a.split:
            continue
        truth = truth_labels(study, info)
        if truth is None:
            continue
        img = load_image(info.path)
        ign, margin = ignored(study, info, truth.shape), study.settings.edge_margin
        r = {"image": info.path.name, **score(img, drop(truth, margin, ign),
                                              drop(DETECTORS[a.detector](study, info), margin, ign))}
        rows.append(r)
        print(f"{r['image'][-40:]:40s} dark {r['dark_found']:3d}/{r['dark']:<3d} pale {r['pale_found']:3d}/{r['pale']:<3d} false {r['false']}")
    if not rows:
        print(f"No reviewed image in the {a.split} part yet."); return 1
    tot = summary(rows)
    print(f"\n{a.split}, {len(rows)} images: dark {tot['dark_pct']} %, pale {tot['pale_pct']} %, "
          f"false per true {tot['false_per_true']}, goal {'met' if tot['meets_goal'] else 'not met'}")
    out = app_support_dir() / "benchmarks"; out.mkdir(parents=True, exist_ok=True)
    f = out / f"{dt.datetime.now():%Y-%m-%d_%H%M}_{a.detector}_{a.split}.json"
    f.write_text(json.dumps({"study": study.name, "detector": a.detector, "split": a.split,
                             "images": rows, "total": tot}, indent=2), "utf-8")
    print(f"Saved {f}")
    cur = versions.current()
    if a.detector == "two_stage" and cur is not None:
        versions.add_benchmark(cur.parent.name, {"study": study.name, "split": a.split, "total": tot,
                                                 "date": f"{dt.datetime.now():%Y-%m-%d %H:%M}"})
    return 0


def _selftest() -> None:
    t = np.zeros((60, 60), np.int32); t[5:15, 5:15] = 1; t[30:40, 30:40] = 2
    p = np.zeros_like(t); p[6:16, 6:16] = 5; p[50:55, 50:55] = 7
    assert match(t, p) == {1: 5}
    img = np.full((60, 60, 3), 200, np.uint8); img[5:15, 5:15] = 120; img[30:40, 30:40] = 195
    s = score(img, t, p)
    assert (s["dark"], s["dark_found"], s["pale"], s["pale_found"], s["false"]) == (1, 1, 1, 0, 1), s
    assert summary([s])["meets_goal"] is False


if __name__ == "__main__":
    _selftest()
    sys.exit(main())
