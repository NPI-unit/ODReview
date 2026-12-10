"""Several contrast windows, one model each, merged by overlap (research R1d).

Question: does running the detector on several contrast settings of the same image,
and merging what overlaps, find more nuclei than one setting? And does the vector of
how a candidate looks in every window predict "nucleus" better than counting votes?

    HOME=<sandbox> .venv/bin/python tools/window_study.py "ODReview reference" OUT_DIR
    <python with scikit-learn> tools/window_study.py --fit OUT_DIR

Part 1 (this venv) runs the models per window, scores each window, merges and writes
the candidates with their feature vectors to OUT_DIR/candidates.npz. Part 2 (needs
scikit-learn, nothing from nkreview) scores vote rules and a classifier on those vectors:
leave-one-image-out on the adapt part, then once on the test part. Truth, edge margin,
ignored areas and IoU ≥ 0.5 as in tools/benchmark.py. Reads the study, writes nothing to it.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# window name -> (input, InstanSeg pixel-size factor). Order = trust in the merge.
WINDOWS = {
    "app": ("study segmentation (cached)", None),
    "ft": ("fine-tuned Cellpose 3 nuclei on c_wide", None),
    "rgb": ("original RGB", 0.68),
    "wide": ("local contrast, clip -80", 0.61),
    "mid": ("local contrast, clip -40", 0.68),
    "app_c": ("local contrast as the app shows it (clip -20, denoised)", 0.68),
    "fine": ("local contrast, neighbourhood 20 px, clip -40", 0.68),
    "coarse": ("local contrast, neighbourhood 80 px, clip -40", 0.68),
    "od": ("OD against the local background", 0.68),
    # R1e: aimed at pale nuclei
    "wide_s": ("c_wide, smaller pixel size", 0.5),
    "wide_l": ("c_wide, larger pixel size", 0.8),
    "rgb_s": ("original RGB, smaller pixel size", 0.5),
    "nd20": ("local contrast clip -20, not denoised", 0.68),
    "hem": ("haematoxylin OD (skimage rgb2hed), inverted", 0.68),
    "clahe": ("grey, CLAHE", 0.68),
    "gamma": ("grey stretched p1..p99.5, gamma 2.5 (spreads the bright end)", 0.68),
    "flat_n": ("grey minus local background, window -25..3", 0.68),
}
SAME_IOU = 0.3
INSIDE = 0.5


def consensus_merge(per_win: dict) -> tuple[np.ndarray, list[set[str]]]:
    """Like merge.py, but the contour the other windows agree with most wins, not the first
    window's (R1e gallery: a cell-sized outline from a trusted window hid a good nucleus).
    Greedy: the object with the most support (sum of IoU >= SAME_IOU with other windows'
    objects) is kept, everything that overlaps it that much joins it; repeat. Painted in that
    order on free ground; an object mostly under earlier ones is dropped."""
    from scipy import ndimage as ndi
    names = list(per_win)
    objs, masks = [], []                                        # (window, id, slice)
    for w in names:
        lab = np.asarray(per_win[w], np.int32)
        for i, sl in enumerate(ndi.find_objects(lab), start=1):
            if sl is not None:
                objs.append((w, i, sl))
    shape = next(iter(per_win.values())).shape
    index = {(w, i): k for k, (w, i, _) in enumerate(objs)}
    area = np.array([int((np.asarray(per_win[w])[sl] == i).sum()) for w, i, sl in objs])
    iou: dict[int, dict[int, float]] = {k: {} for k in range(len(objs))}
    for a in range(len(names)):
        la = np.asarray(per_win[names[a]], np.int64)
        for b in range(a + 1, len(names)):
            lb = np.asarray(per_win[names[b]], np.int64)
            both = (la > 0) & (lb > 0)
            if not both.any():
                continue
            n_b = int(lb.max()) + 1
            pair, inter = np.unique(la[both] * n_b + lb[both], return_counts=True)
            for code, n in zip(pair, inter):
                i, j = divmod(int(code), n_b)
                ka, kb = index[names[a], i], index[names[b], j]
                v = n / (area[ka] + area[kb] - n)
                if v >= SAME_IOU:
                    iou[ka][kb] = iou[kb][ka] = v
    support = np.array([sum(iou[k].values()) for k in range(len(objs))])
    order = sorted(range(len(objs)), key=lambda k: (-support[k], names.index(objs[k][0])))
    out = np.zeros(shape, np.int32)
    sources: list[set[str]] = []
    taken = np.zeros(len(objs), bool)
    for k in order:
        if taken[k]:
            continue
        group = [k] + [j for j in iou[k] if not taken[j]]
        taken[group] = True
        w, i, sl = objs[k]
        m = np.zeros(shape, bool)
        m[sl] = np.asarray(per_win[w])[sl] == i
        free = m & (out == 0)
        if free.sum() > (1 - INSIDE) * m.sum():
            sources.append({objs[j][0] for j in group})
            out[free] = len(sources)
    return out, sources


def _selftest_merge() -> None:
    a = np.zeros((40, 40), np.int32); a[2:30, 2:30] = 1           # cell-sized outline, first window
    b = np.zeros_like(a); b[5:15, 5:15] = 1; b[18:28, 18:28] = 2   # two nuclei, two windows agree
    lab, src = consensus_merge({"a": a, "b": b, "c": b.copy()})
    assert src[:2] == [{"b", "c"}, {"b", "c"}], src                 # both nuclei keep b's contour
    assert (lab[5:15, 5:15] == 1).all() and (lab[18:28, 18:28] == 2).all()


def grey3(g: np.ndarray) -> np.ndarray:
    return np.repeat(np.clip(g, 0, 255).astype(np.uint8)[..., None], 3, axis=-1)


def window_images(rgb: np.ndarray) -> dict[str, np.ndarray]:
    """Grey uint8 (nuclei dark) per window that InstanSeg runs on; also the response maps."""
    from nkreview.detection import contrast as C
    out = {}

    def lc(clip, sigma=C.LOCAL_SIGMA, denoise=False):
        old = C.LOCAL_SIGMA
        C.LOCAL_SIGMA = sigma
        try:
            return C.local_contrast(rgb, denoise, clip)
        finally:
            C.LOCAL_SIGMA = old
    z = {"nd20": lc(C.CLIP), "wide": lc((-80.0, 6.0)), "mid": lc((-40.0, 6.0)), "app_c": lc(C.CLIP, denoise=True),
         "fine": lc((-40.0, 6.0), 20.0), "coarse": lc((-40.0, 6.0), 80.0)}
    win = {"nd20": (-3.0, 2.0), "wide": (-8.0, 2.0), "mid": (-5.0, 2.0), "app_c": (-3.0, 2.0), "fine": (-5.0, 2.0), "coarse": (-5.0, 2.0)}
    for k, v in z.items():
        lo, hi = win[k]
        out[k] = 255 * (v - lo) / (hi - lo)
    f = C.flatten(rgb)
    g = rgb[..., :3].astype(np.float32).mean(-1)
    od = -np.log10(np.maximum(g, 1) / np.maximum(g - f, 1))
    out["od"] = 255 * (1 - np.clip(od / 0.4, 0, 1))
    out["rgb_grey"] = g
    out["wide_s"] = out["wide_l"] = out["wide"]
    from skimage.color import rgb2hed
    from skimage.exposure import equalize_adapthist
    h = rgb2hed(rgb[..., :3])[..., 0]
    lo, hi = np.percentile(h, (1, 99.5))
    out["hem"] = 255 * (1 - np.clip((h - lo) / max(hi - lo, 1e-6), 0, 1))
    out["clahe"] = 255 * equalize_adapthist(g / 255.0, clip_limit=0.02)
    lo, hi = np.percentile(g, (1, 99.5))
    out["gamma"] = 255 * np.clip((g - lo) / max(hi - lo, 1e-6), 0, 1) ** 2.5
    out["flat_n"] = 255 * np.clip((f + 25) / 28, 0, 1)
    return out, z, od, f


def labels_per_window(study, info, rgb, imgs, px, have=None) -> dict[str, np.ndarray]:
    """Missing windows only (`have`: already computed, from the cache)."""
    from nkreview.detection.evaluate import app_labels
    from nkreview.detection.proposers import nuclei_ft
    from nkreview.segment import CellposeParams, run_instanseg
    out = dict(have or {})
    if "app" not in out:
        out["app"] = app_labels(study.settings, info)
    if "ft" not in out:
        out["ft"] = nuclei_ft(rgb)
    for k, (_, f) in WINDOWS.items():
        if f is None or k in out:
            continue
        x = rgb[..., :3] if k in ("rgb", "rgb_s") else grey3(imgs[k])
        out[k] = run_instanseg(x, CellposeParams(model="instanseg", pixel_size=px * f))
    return out


def features(cand: np.ndarray, sources, per_win: dict, maps: dict, pixel_size: float) -> tuple[np.ndarray, list]:
    """One row per merged candidate: shape, per window found/IoU of its best object, and the
    candidate's contrast in every response map (inside minus a 4 px ring)."""
    from scipy import ndimage as ndi
    from skimage.measure import regionprops
    n = len(sources)
    names = ["area_um2", "solidity", "eccentricity", "votes"]
    names += [f"found_{k}" for k in per_win] + [f"iou_{k}" for k in per_win]
    names += [f"in_{k}" for k in maps] + [f"ring_{k}" for k in maps] + [f"contrast_{k}" for k in maps] + \
             [f"sd_{k}" for k in maps]
    X = np.zeros((n, len(names)))
    if not n:
        return X, names
    idx = np.arange(1, n + 1)
    props = {r.label: r for r in regionprops(cand)}
    area = ndi.sum(np.ones(cand.shape), cand, idx)
    for k in range(n):
        r = props.get(k + 1)
        X[k, :4] = (area[k] * pixel_size ** 2, r.solidity if r else 0, r.eccentricity if r else 0, len(sources[k]))
    col = 4
    ious = []
    for name, lab in per_win.items():                # best IoU of this window's objects with each candidate
        iou = np.zeros(n)
        both = (cand > 0) & (lab > 0)
        if both.any():
            npred = int(lab.max()) + 1
            pair, inter = np.unique(cand[both].astype(np.int64) * npred + lab[both], return_counts=True)
            ap = np.bincount(lab.ravel(), minlength=npred)
            for code, cnt in zip(pair, inter):
                c, p = divmod(int(code), npred)
                iou[c - 1] = max(iou[c - 1], cnt / (area[c - 1] + ap[p] - cnt))
        X[:, col] = iou >= SAME_IOU
        ious.append(iou)
        col += 1
    for iou in ious:
        X[:, col] = iou; col += 1
    ring = ndi.grey_dilation(cand, size=9) * (cand == 0)
    ins, rgs, sds = [], [], []
    for m in maps.values():
        m = m.astype(np.float64)
        i_ = np.asarray(ndi.mean(m, cand, idx))
        r_ = np.nan_to_num(np.asarray(ndi.mean(m, ring, idx)), nan=0.0)
        s_ = np.sqrt(np.maximum(np.asarray(ndi.mean(m * m, cand, idx)) - i_ ** 2, 0))
        ins.append(i_); rgs.append(r_); sds.append(s_)
    for block in (ins, rgs, [r - i for i, r in zip(ins, rgs)], sds):
        for v in block:
            X[:, col] = v; col += 1
    return X, names


def score(truth, pred, pale) -> dict:
    from nkreview.detection.evaluate import match
    m = match(truth, pred)
    ids = [t for t in np.unique(truth[truth > 0])]
    n_pred = len(np.unique(pred[pred > 0]))
    return {"dark": sum(t not in pale for t in ids), "dark_found": sum(t in m and t not in pale for t in ids),
            "pale": sum(t in pale for t in ids), "pale_found": sum(t in m and t in pale for t in ids),
            "false": n_pred - len(m)}


def collect(study_name: str, out: Path) -> int:
    from nkreview.detection.evaluate import drop, ignored, match, pale_ids, split_of, truth_labels
    from nkreview.detection.merge import merge
    from nkreview.segment import image_pixel_size
    from nkreview.state import load_image
    from nkreview.study import list_studies
    study = next(s for s in list_studies() if s.name == study_name)
    out.mkdir(parents=True, exist_ok=True)
    rows, X_all, meta, names = [], [], [], None
    for info in study.images():
        truth = truth_labels(study, info)
        if truth is None:
            continue
        t0 = time.time()
        rgb = load_image(info.path)[..., :3]
        px = image_pixel_size(info.path)
        cache = out / f"{info.path.stem}.npz"
        imgs, z, od, f = window_images(rgb)
        per_win = dict(np.load(cache)) if cache.exists() else {}
        if set(WINDOWS) - set(per_win):
            per_win = labels_per_window(study, info, rgb, imgs, px, per_win)
            np.savez_compressed(cache, **per_win)
        ign, margin = ignored(study, info, truth.shape), study.settings.edge_margin
        truth = drop(truth, margin, ign)
        pale = pale_ids(rgb, truth)
        per_win = {k: drop(per_win[k], margin, ign) for k in WINDOWS}
        split = split_of(info)
        row = {"image": info.path.name, "split": split,
               "windows": {k: score(truth, v, pale) for k, v in per_win.items()}}
        # all windows merged in trust order; the candidates' vectors
        cand, sources = consensus_merge(per_win) if MERGE == "consensus" else merge(per_win)
        maps = {**z, "od": od, "flat": f, **{k: imgs[k] for k in ("hem", "clahe", "gamma")}}
        X, names = features(cand, sources, per_win, maps, px)
        m = match(truth, cand)
        inv = {p: t for t, p in m.items()}
        for k in range(len(sources)):
            t = inv.get(k + 1, 0)
            meta.append((len(rows), split == "test", int(t > 0), int(t in pale) if t else 0))
        X_all.append(X)
        ids = [t for t in np.unique(truth[truth > 0])]
        row["truth_dark"] = sum(t not in pale for t in ids)
        row["truth_pale"] = sum(t in pale for t in ids)
        row["candidates_cover"] = {"dark": sum(t in m and t not in pale for t in ids),
                                   "pale": sum(t in m and t in pale for t in ids)}
        rows.append(row)
        w = row["windows"]
        print(f"{info.path.name[-34:]:34s} {split:5s} " + "  ".join(
            f"{k} {w[k]['dark_found'] + w[k]['pale_found']}/{w[k]['false']}" for k in WINDOWS) +
              f"  ({time.time() - t0:.0f} s)", flush=True)
    meta = np.array(meta, np.int32)
    np.savez_compressed(out / "candidates.npz", X=np.vstack(X_all), image=meta[:, 0], test=meta[:, 1],
                        y=meta[:, 2], pale=meta[:, 3], names=np.array(names))
    (out / "images.json").write_text(json.dumps(rows, indent=1), "utf-8")
    print(f"\n{len(rows)} images, {len(meta)} candidates -> {out}")
    return 0


# ── part 2: needs scikit-learn only ──────────────────────────
def fit(out: Path) -> int:
    from sklearn.ensemble import GradientBoostingClassifier
    rows = json.loads((out / "images.json").read_text("utf-8"))
    d = np.load(out / "candidates.npz")
    X, img, test, y, pale, names = d["X"], d["image"], d["test"].astype(bool), d["y"], d["pale"], list(d["names"])
    report = {"windows": {}, "rules": {}, "classifier": {}}

    def totals(part):
        rs = [r for r in rows if (r["split"] == "test") == part]
        return sum(r["truth_dark"] for r in rs), sum(r["truth_pale"] for r in rs)

    def pct(a, b):
        return round(100 * a / b, 1) if b else None

    def summary(keep, part):
        sel = keep & (test == part)
        D, P = totals(part)
        dark_f = int((sel & (y == 1) & (pale == 0)).sum()); pale_f = int((sel & (y == 1) & (pale == 1)).sum())
        false = int((sel & (y == 0)).sum())
        return {"dark": f"{dark_f}/{D}", "pale": f"{pale_f}/{P}", "found": dark_f + pale_f, "false": false,
                "dark_pct": pct(dark_f, D), "pale_pct": pct(pale_f, P),
                "false_per_true": round(false / max(dark_f + pale_f, 1), 2)}

    for part, label in ((False, "adapt"), (True, "test")):
        rs = [r for r in rows if (r["split"] == "test") == part]
        D, P = totals(part)
        for k in rs[0]["windows"]:
            df = sum(r["windows"][k]["dark_found"] for r in rs); pf = sum(r["windows"][k]["pale_found"] for r in rs)
            fl = sum(r["windows"][k]["false"] for r in rs)
            report["windows"].setdefault(k, {})[label] = {"dark": f"{df}/{D}", "pale": f"{pf}/{P}", "found": df + pf,
                                                          "false": fl, "false_per_true": round(fl / max(df + pf, 1), 2)}
        cov = (sum(r["candidates_cover"]["dark"] for r in rs), sum(r["candidates_cover"]["pale"] for r in rs))
        report.setdefault("union_covers", {})[label] = {"dark": f"{cov[0]}/{D}", "pale": f"{cov[1]}/{P}"}
    votes = X[:, names.index("votes")]
    for k in range(1, 7):
        report["rules"][f"votes>={k}"] = {p: summary(votes >= k, part) for p, part in (("adapt", False), ("test", True))}
    # the app's rule today, in this setting: its own segmentation always, others need 2 votes
    app = X[:, names.index("found_app")] > 0
    report["rules"]["app always, else votes>=2"] = {p: summary(app | (votes >= 2), part)
                                                    for p, part in (("adapt", False), ("test", True))}

    def gb():
        return GradientBoostingClassifier(n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.8,
                                          random_state=0)
    sets = {"votes only": [n for n in names if n.startswith("found_") or n == "votes"],
            "shape + votes": [n for n in names if n.startswith("found_") or n in ("votes", "area_um2", "solidity",
                                                                                     "eccentricity")],
            "vector (all windows)": names}
    A = ~test
    for set_name, cols in sets.items():
        ci = [names.index(c) for c in cols]
        p_cv = np.zeros(len(y))
        for i in np.unique(img[A]):                    # leave one adapt image out
            tr, te = A & (img != i), A & (img == i)
            p_cv[te] = gb().fit(X[tr][:, ci], y[tr]).predict_proba(X[te][:, ci])[:, 1]
        p_test = gb().fit(X[A][:, ci], y[A]).predict_proba(X[test][:, ci])[:, 1]
        res = {}
        for thr in (0.05, 0.1, 0.2, 0.3, 0.5):
            keep = np.zeros(len(y), bool)
            keep[A] = p_cv[A] >= thr
            keep[test] = p_test >= thr
            res[str(thr)] = {"adapt (left-out)": summary(keep, False), "test": summary(keep, True)}
        report["classifier"][set_name] = res
        if set_name == "vector (all windows)":
            imp = gb().fit(X[A][:, ci], y[A]).feature_importances_
            report["top_features"] = [(cols[j], round(float(imp[j]), 3)) for j in np.argsort(-imp)[:15]]
    (out / "report.json").write_text(json.dumps(report, indent=1), "utf-8")
    print(json.dumps(report, indent=1))
    return 0


MERGE = "trust"   # nkreview.detection.merge; "consensus" measured worse (R1g)

if __name__ == "__main__":
    _selftest_merge()
    if sys.argv[1] == "--fit":
        sys.exit(fit(Path(sys.argv[2])))
    sys.exit(collect(sys.argv[1], Path(sys.argv[2])))
