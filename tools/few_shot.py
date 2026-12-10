"""Three marked pale nuclei -> the settings that find them -> the rest of the series (research R1f).

    HOME=<sandbox> .venv/bin/python tools/few_shot.py "ODReview reference" OUT_DIR

Per image series: take 3 pale nuclei of one image as the examples (the image with the most
pale nuclei; the 3 closest to its median pale size). Try every setting of the grid on crops
around the examples only, keep the one whose InstanSeg objects match the drawn areas best
(IoU). Then run that setting on every image of the series and count, without the 3 examples,
pale/dark found and false (IoU >= 0.5, edge and ignored areas as in benchmark.py). Compared on
the same nuclei with the fine-tuned model (ft) and the app contrast window (app_c), both from
OUT_DIR/<image>.npz of tools/window_study.py. Reads the study, writes nothing to it.
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SERIES = {"08-27 Ki67": "2026-08-27", "P2ME02R2": "P2ME02R2", "Control positive": "Control positive",
          "1g6j": "1g6j"}
GRID = {"clip_lo": (-10.0, -20.0, -40.0, -80.0), "sigma": (20.0, 40.0, 80.0),
        "win_lo": (-2.0, -3.0, -5.0, -8.0), "px": (0.5, 0.6, 0.7, 0.85, 1.0)}
HALF = 128          # crop around each example: 256 x 256 px


def contrast(rgb, clip_lo, sigma):
    from nkreview.detection import contrast as C
    old = C.LOCAL_SIGMA
    C.LOCAL_SIGMA = sigma
    try:
        return C.local_contrast(rgb, False, (clip_lo, 6.0))
    finally:
        C.LOCAL_SIGMA = old


def grey3(z, win_lo):
    g = np.clip(255 * (z - win_lo) / (2.0 - win_lo), 0, 255).astype(np.uint8)
    return np.repeat(g[..., None], 3, -1)


def instanseg(img, px):
    from nkreview.segment import CellposeParams, run_instanseg
    return run_instanseg(img, CellposeParams(model="instanseg", pixel_size=px))


def best_iou(mask, lab):
    ids, n = np.unique(lab[mask & (lab > 0)], return_counts=True)
    a = mask.sum()
    return max((c / (a + (lab == i).sum() - c) for i, c in zip(ids, n)), default=0.0)


def score(truth, pred, pale, skip):
    from nkreview.detection.evaluate import match
    m = match(truth, pred)
    ids = [int(t) for t in np.unique(truth[truth > 0]) if int(t) not in skip]
    used = {m[t] for t in skip if t in m}            # objects matching an example are neither hit nor false
    n_pred = len(set(np.unique(pred[pred > 0]).tolist()) - used)
    hits = [t for t in ids if t in m]
    return {"pale": sum(t in pale for t in ids), "pale_found": sum(t in pale for t in hits),
            "dark": sum(t not in pale for t in ids), "dark_found": sum(t not in pale for t in hits),
            "false": n_pred - len(hits)}


def add(a, b):
    return {k: a.get(k, 0) + v for k, v in b.items()}


def main(study_name: str, out: Path) -> int:
    from nkreview.detection.evaluate import drop, ignored, pale_ids, truth_labels
    from nkreview.segment import image_pixel_size
    from nkreview.state import load_image
    from nkreview.study import list_studies
    study = next(s for s in list_studies() if s.name == study_name)
    report = {}
    for series, key in SERIES.items():
        imgs = []
        for info in study.images():
            if key not in info.path.name:
                continue
            truth = truth_labels(study, info)
            if truth is None:
                continue
            rgb = load_image(info.path)[..., :3]
            ign, margin = ignored(study, info, truth.shape), study.settings.edge_margin
            truth = drop(truth, margin, ign)
            cache = dict(np.load(out / f"{info.path.stem}.npz"))
            imgs.append({"info": info, "rgb": rgb, "truth": truth, "pale": pale_ids(rgb, truth),
                         "px": image_pixel_size(info.path),
                         "ref": {k: drop(cache[k], margin, ign) for k in ("ft", "app_c")},
                         "margin": margin, "ign": ign})
        ex_img = max(imgs, key=lambda d: len(d["pale"]))
        if len(ex_img["pale"]) < 3:
            print(series, "fewer than 3 pale nuclei in one image, skipped"); continue
        t = ex_img["truth"]
        areas = {p: int((t == p).sum()) for p in ex_img["pale"]}
        med = np.median(list(areas.values()))
        examples = sorted(areas, key=lambda p: abs(areas[p] - med))[:3]
        H, W = t.shape
        boxes = []
        for p in examples:
            ys, xs = np.nonzero(t == p)
            cy, cx = int(ys.mean()), int(xs.mean())
            y0, x0 = min(max(cy - HALF, 0), H - 2 * HALF), min(max(cx - HALF, 0), W - 2 * HALF)
            boxes.append((slice(y0, y0 + 2 * HALF), slice(x0, x0 + 2 * HALF)))
        # search on the example crops only
        trials = []
        zc = {}
        for clip_lo, sigma in itertools.product(GRID["clip_lo"], GRID["sigma"]):
            zc[clip_lo, sigma] = contrast(ex_img["rgb"], clip_lo, sigma)
        for clip_lo, sigma, win_lo, px in itertools.product(*GRID.values()):
            g = grey3(zc[clip_lo, sigma], win_lo)
            ious = [best_iou(t[sl] == p, instanseg(g[sl], ex_img["px"] * px)) for p, sl in zip(examples, boxes)]
            trials.append({"clip_lo": clip_lo, "sigma": sigma, "win_lo": win_lo, "px": px,
                           "hits": int(sum(i >= 0.5 for i in ious)), "mean_iou": round(float(np.mean(ious)), 3)})
        trials.sort(key=lambda r: (-r["hits"], -r["mean_iou"]))
        best = trials[0]
        # the chosen setting on the whole series
        tot = {"chosen": {}, "ft": {}, "app_c": {}, "ft + chosen": {}}
        skip_of = lambda d: set(examples) if d is ex_img else set()
        for d in imgs:
            from nkreview.detection.evaluate import drop as drop_
            z = contrast(d["rgb"], best["clip_lo"], best["sigma"])
            lab = drop_(instanseg(grey3(z, best["win_lo"]), d["px"] * best["px"]), d["margin"], d["ign"])
            sk = skip_of(d)
            tot["chosen"] = add(tot["chosen"], score(d["truth"], lab, d["pale"], sk))
            for k in ("ft", "app_c"):
                tot[k] = add(tot[k], score(d["truth"], d["ref"][k], d["pale"], sk))
            from nkreview.detection.merge import merge
            both, _ = merge({"ft": d["ref"]["ft"], "chosen": lab})
            tot["ft + chosen"] = add(tot["ft + chosen"], score(d["truth"], both, d["pale"], sk))
        report[series] = {"example_image": ex_img["info"].path.name, "examples": [int(e) for e in examples],
                          "example_areas_px": [areas[e] for e in examples], "best": best,
                          "top5": trials[:5], "n_trials": len(trials), "series": tot,
                          "images": [d["info"].path.name for d in imgs]}
        print(f"\n{series}: examples {examples} in {ex_img['info'].path.name}")
        print("  best", best, "| next", [(r['hits'], r['mean_iou']) for r in trials[1:5]])
        for k, v in tot.items():
            print(f"  {k:12s} pale {v['pale_found']}/{v['pale']}  dark {v['dark_found']}/{v['dark']}  false {v['false']}",
                  flush=True)
    (out / "few_shot.json").write_text(json.dumps(report, indent=1, default=int), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], Path(sys.argv[2])))
