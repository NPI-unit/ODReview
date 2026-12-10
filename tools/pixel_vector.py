"""R1h: per-pixel feature vector + small classifier trained on few confirmed nuclei.

Stages (see research_notes/R1h_pixel_vektor.md for the exact commands):
  feat       (NKReview venv)       filter bank per image -> OUT/feat/<stem>.npz
  fit        (ErysTrainer venv -I) sample N nuclei on ADAPT, train HistGradientBoosting, predict p -> OUT/p/
  instanseg  (NKReview venv)       variant b: InstanSeg on 255*(1-p) -> OUT/inst_b/
  score      (NKReview venv)       instances + threshold on ADAPT + one count on TEST -> OUT/score.json
  union      (NKReview venv)       bonus: ft first, pixel-vector objects on free ground

Always HOME=<sandbox>. Reads the study, writes only below OUT.
"""

from __future__ import annotations

import json
import sys
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = Path("/private/tmp/claude-501/s/757897190278/scratchpad/r1h")
R1D = OUT.parent / "r1d"
STUDY = "ODReview reference"
SIGMAS = (1, 2, 4, 8)
BASES = ("grey", "wide", "app_c")
NS = (3, 10, 30, 100, "all")
SEEDS = (0, 1, 2)
THRS = (0.3, 0.5, 0.7, 0.8, 0.9, 0.95, 0.98)
PER_NUC = 200            # pixels per nucleus: positives, ring, random crop


def configs():
    return [(n, s) for n in NS for s in (SEEDS if n != "all" else (0,))]


def cname(n, s):
    return f"N{n}_s{s}"


# ───────── stage feat ─────────
def bank(m: np.ndarray, name: str):
    """ilastik-style: Gaussian, gradient magnitude, LoG, Hessian eigenvalues (max, min) at SIGMAS."""
    from scipy import ndimage as ndi
    m = m.astype(np.float32)
    for s in SIGMAS:
        yield f"{name}_g{s}", ndi.gaussian_filter(m, s)
        yield f"{name}_gm{s}", ndi.gaussian_gradient_magnitude(m, s)
        yield f"{name}_log{s}", ndi.gaussian_laplace(m, s) * s * s
        hyy, hxx, hxy = (ndi.gaussian_filter(m, s, order=o) * s * s for o in ((2, 0), (0, 2), (1, 1)))
        tr, det = (hyy + hxx) / 2, np.sqrt(((hyy - hxx) / 2) ** 2 + hxy ** 2)
        yield f"{name}_hmax{s}", tr + det
        yield f"{name}_hmin{s}", tr - det


def feat_one(args):
    stem = args
    sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
    from nkreview.detection.evaluate import drop, ignored, pale_ids, truth_labels
    from nkreview.segment import image_pixel_size
    from nkreview.state import load_image
    from nkreview.study import list_studies
    import window_study as W
    t0 = time.time()
    study = next(s for s in list_studies() if s.name == STUDY)
    info = next(i for i in study.images() if i.path.stem == stem)
    full = truth_labels(study, info)
    rgb = load_image(info.path)[..., :3]
    ign = ignored(study, info, full.shape)
    margin = study.settings.edge_margin
    truth = drop(full, margin, ign)
    pale = np.array(sorted(pale_ids(rgb, truth)), np.int32)
    imgs, z, od, f = W.window_images(rgb)
    chans = {k: imgs[k] for k in ("nd20", "wide", "mid", "app_c", "fine", "coarse", "od", "hem", "clahe", "gamma", "flat_n")}
    chans["flat"] = f
    chans["od_raw"] = od
    for i, c in enumerate("rgb"):
        chans[f"rgb_{c}"] = rgb[..., i]
    chans["grey"] = imgs["rgb_grey"]
    base = {"grey": imgs["rgb_grey"], "wide": imgs["wide"], "app_c": imgs["app_c"]}
    for b in BASES:
        chans.update(dict(bank(base[b], b)))
    names = list(chans)
    F = np.stack([np.nan_to_num(chans[k]).astype(np.float16) for k in names])
    np.savez(OUT / "feat" / f"{stem}.npz", F=F, names=np.array(names), truth=truth, truth_any=full > 0, ignore=ign,
             pale=pale, px=image_pixel_size(info.path), margin=margin, split=split_name(info))
    return stem, time.time() - t0, F.shape[0]


def split_name(info):
    from nkreview.detection.evaluate import split_of
    return split_of(info)


def stage_feat():
    sys.path.insert(0, str(ROOT))
    from multiprocessing import Pool
    from nkreview.detection.evaluate import truth_labels
    from nkreview.study import list_studies
    study = next(s for s in list_studies() if s.name == STUDY)
    stems = [i.path.stem for i in study.images() if truth_labels(study, i) is not None]
    (OUT / "feat").mkdir(parents=True, exist_ok=True)
    with Pool(4) as pool:
        for stem, sec, c in pool.imap_unordered(feat_one, stems):
            print(f"{stem}  {c} channels  {sec:.0f} s", flush=True)


# ───────── stage fit (no nkreview!) ─────────
def stage_fit():
    from scipy import ndimage as ndi
    from sklearn.ensemble import HistGradientBoostingClassifier
    files = sorted((OUT / "feat").glob("*.npz"))
    meta = {}
    for f in files:
        d = np.load(f)
        meta[f.stem] = (str(d["split"]), set(int(x) for x in d["pale"]), int(d["truth"].max()), d["truth"])
    pool = [(st, i, i in m[1]) for st, m in meta.items() if m[0] == "adapt" for i in range(1, m[2] + 1) if (m[3] == i).any()]
    pale_n = sum(p for *_, p in pool)
    print(f"adapt nuclei {len(pool)}, pale {pale_n}", flush=True)
    chosen = {}
    for n, s in configs():
        rng = np.random.default_rng(1000 + s)
        if n == "all":
            sel = list(range(len(pool)))
        else:
            pale = [k for k, p in enumerate(pool) if p[2]]; dark = [k for k, p in enumerate(pool) if not p[2]]
            k_pale = min(len(pale), max(1, round(n * len(pale) / len(pool)))) if n <= 30 else None
            if k_pale is None:
                sel = list(rng.choice(len(pool), n, replace=False))
            else:
                sel = list(rng.choice(pale, k_pale, replace=False)) + list(rng.choice(dark, n - k_pale, replace=False))
        chosen[cname(n, s)] = sorted(int(k) for k in sel)
    (OUT / "train_sets.json").write_text(json.dumps({k: [[pool[i][0], pool[i][1], int(pool[i][2])] for i in v]
                                                      for k, v in chosen.items()}), "utf-8")
    # collect training pixels per config, image by image
    X = {c: [] for c in chosen}; Y = {c: [] for c in chosen}
    for stem in {pool[i][0] for v in chosen.values() for i in v}:
        d = np.load(OUT / "feat" / f"{stem}.npz")
        F = d["F"].reshape(d["F"].shape[0], -1)
        truth, tany, ign = d["truth"], d["truth_any"], d["ignore"]
        H, W = truth.shape
        bad = tany | ign
        for c, v in chosen.items():
            ids = [pool[i][1] for i in v if pool[i][0] == stem]
            if not ids:
                continue
            rng = np.random.default_rng(zlib.crc32(f"{c}{stem}".encode()))
            marked = np.isin(truth, ids)
            dist = ndi.distance_transform_edt(~marked)
            ring = ((dist >= 3) & (dist <= 25) & ~bad)
            ring_idx = np.flatnonzero(ring.ravel())
            pos_idx, rnd_idx = [], []
            cy, cx = zip(*[np.argwhere(truth == i).mean(0) for i in ids])
            for i, y0, x0 in zip(ids, cy, cx):
                p = np.flatnonzero((truth == i).ravel())
                pos_idx.append(rng.choice(p, min(PER_NUC, len(p)), replace=False))
                y0, x0 = int(y0), int(x0)
                crop = np.zeros((H, W), bool)
                crop[max(0, y0 - 128):y0 + 128, max(0, x0 - 128):x0 + 128] = True
                q = np.flatnonzero((crop & ~bad).ravel())
                if len(q):
                    rnd_idx.append(rng.choice(q, min(PER_NUC, len(q)), replace=False))
            pos = np.concatenate(pos_idx)
            neg = np.concatenate([rng.choice(ring_idx, min(PER_NUC * len(ids), len(ring_idx)), replace=False)] + rnd_idx)
            X[c] += [F[:, pos].T.astype(np.float32), F[:, neg].T.astype(np.float32)]
            Y[c] += [np.ones(len(pos), np.int8), np.zeros(len(neg), np.int8)]
        print("sampled", stem, flush=True)
    models = {}
    for c in chosen:
        x, y = np.vstack(X[c]), np.concatenate(Y[c])
        t0 = time.time()
        models[c] = HistGradientBoostingClassifier(max_iter=150, max_depth=6, learning_rate=0.1, class_weight="balanced",
                                                   random_state=0).fit(x, y)
        print(f"{c}: {len(y)} px ({int(y.sum())} pos) fit {time.time() - t0:.1f} s", flush=True)
    for c in models:
        (OUT / "p" / c).mkdir(parents=True, exist_ok=True)
    for f in files:
        if all((OUT / "p" / c / f"{f.stem}.npy").exists() for c in models):
            continue                                        # resumable
        t0 = time.time()
        F = np.load(f)["F"]
        Fm = F.reshape(F.shape[0], -1).T                    # float16 view, converted per chunk (memory)
        for c, m in models.items():
            p = np.concatenate([m.predict_proba(Fm[i:i + 300_000].astype(np.float32))[:, 1] for i in range(0, Fm.shape[0], 300_000)])
            np.save(OUT / "p" / c / f"{f.stem}.npy", (255 * p.reshape(F.shape[1:])).astype(np.uint8))
        print(f"predicted {f.stem} ({len(models)} models) {time.time() - t0:.0f} s", flush=True)


# ───────── instances ─────────
MIN_A, MAX_A = 150, 6000


def inst_a(p: np.ndarray, t: float) -> np.ndarray:
    from scipy import ndimage as ndi
    from skimage.feature import peak_local_max
    from skimage.measure import label
    from skimage.morphology import remove_small_objects
    from skimage.segmentation import watershed
    m = ndi.gaussian_filter(p, 1.0) > t
    m = ndi.binary_fill_holes(remove_small_objects(m, 60))
    d = ndi.gaussian_filter(ndi.distance_transform_edt(m), 2.0)
    cc = label(m)
    pk = peak_local_max(d, min_distance=8, labels=cc, exclude_border=False)
    mk = np.zeros(m.shape, np.int32); mk[tuple(pk.T)] = np.arange(1, len(pk) + 1)
    lab = watershed(-d, mk, mask=m)
    a = np.bincount(lab.ravel())
    bad = (a < MIN_A) | (a > MAX_A); bad[0] = False
    lab[bad[lab]] = 0
    return lab


def load_eval(stem: str, cfg: str, adapt_exclude: bool):
    """truth, ignore, pale set, margin for scoring; training nuclei of `cfg` left out on the adapt part."""
    d = np.load(OUT / "feat" / f"{stem}.npz")
    truth, ign, pale = d["truth"].copy(), d["ignore"].copy(), set(int(x) for x in d["pale"])
    split = str(d["split"])
    if split == "adapt" and adapt_exclude:
        ts = json.loads((OUT / "train_sets.json").read_text("utf-8"))[cfg]
        ids = [i for s, i, _ in ts if s == stem]
        if ids:
            ign |= np.isin(truth, ids); truth[np.isin(truth, ids)] = 0
    return truth, ign, pale, int(d["margin"]), split


def eval_task(args):
    """-> {thr: score} for one (variant, config, image)."""
    variant, cfg, stem, thrs, exclude = args
    sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
    from nkreview.detection.evaluate import drop
    import window_study as W
    truth, ign, pale, margin, split = load_eval(stem, cfg, exclude)
    truth = drop(truth, margin, ign)
    p = np.load(OUT / "p" / cfg / f"{stem}.npy").astype(np.float32) / 255
    out = {}
    if variant == "b":
        lab0 = np.load(OUT / "inst_b" / cfg / f"{stem}.npy")
        from scipy import ndimage as ndi
        n = int(lab0.max())
        mp = np.asarray(ndi.mean(p, lab0, np.arange(1, n + 1))) if n else np.zeros(0)
    for t in thrs:
        if variant == "a":
            lab = inst_a(p, t)
        else:
            keep = np.concatenate([[0], np.where(mp >= t, np.arange(1, n + 1), 0)]) if n else np.zeros(1, int)
            lab = keep[lab0] if n else lab0
        out[t] = W.score(truth, drop(lab, margin, ign), pale)
    return variant, cfg, stem, split, out


def run_pool(tasks):
    from multiprocessing import Pool
    with Pool(8) as pool:
        return pool.map(eval_task, tasks, chunksize=1)


def f1(d):
    tp = d["dark_found"] + d["pale_found"]; fn = d["dark"] + d["pale"] - tp
    return 2 * tp / max(2 * tp + d["false"] + fn, 1)


def tot(rows):
    return {k: sum(r[k] for r in rows) for k in ("dark", "dark_found", "pale", "pale_found", "false")}


def stage_instanseg():
    sys.path.insert(0, str(ROOT))
    from nkreview.segment import CellposeParams, run_instanseg
    for c in (cname(n, s) for n, s in configs()):
        (OUT / "inst_b" / c).mkdir(parents=True, exist_ok=True)
        for f in sorted((OUT / "feat").glob("*.npz")):
            o = OUT / "inst_b" / c / f"{f.stem}.npy"
            if o.exists():
                continue
            t0 = time.time()
            p = np.load(OUT / "p" / c / f"{f.stem}.npy")
            g = np.repeat((255 - p)[..., None], 3, -1)
            lab = run_instanseg(g, CellposeParams(model="instanseg", pixel_size=float(np.load(f)["px"]) * 0.68))
            np.save(o, lab.astype(np.int32))
            print(c, f.stem, f"{time.time() - t0:.1f} s", flush=True)


def stage_score():
    stems = {s: str(np.load(OUT / "feat" / f"{s}.npz")["split"]) for s in (p.stem for p in sorted((OUT / "feat").glob("*.npz")))}
    adapt = [s for s, v in stems.items() if v == "adapt"]; test = [s for s, v in stems.items() if v == "test"]
    res = {}
    for variant in ("a", "b"):
        cfgs = [cname(n, s) for n, s in configs()]
        t0 = time.time()
        # N=all: nothing is left out on adapt, the threshold is in-sample (documented)
        ad = run_pool([(variant, c, s, THRS, not c.startswith("Nall")) for c in cfgs for s in adapt])
        best = {}
        for c in cfgs:
            grid = {t: tot([r[4][t] for r in ad if r[1] == c]) for t in THRS}
            best[c] = max(THRS, key=lambda t: f1(grid[t]))
            res[f"{variant}/{c}/adapt_grid"] = {str(t): {**g, "f1": round(f1(g), 3)} for t, g in grid.items()}
        te = run_pool([(variant, c, s, (best[c],), True) for c in cfgs for s in test])
        for c in cfgs:
            rows = [r[4][best[c]] for r in te if r[1] == c]
            res[f"{variant}/{c}"] = {"thr": best[c], "test": tot(rows), "per_image_s": round((time.time() - t0) / (len(cfgs) * (len(adapt) * len(THRS) + len(test))), 2)}
        print(variant, "done", f"{time.time() - t0:.0f} s", flush=True)
    (OUT / "score.json").write_text(json.dumps(res, indent=1), "utf-8")
    table(res)


def table(res):
    print("variant N seed thr | dark pale found false (TEST, 248 nuclei: 208 dark + 40 pale)")
    for k, v in res.items():
        if k.endswith("adapt_grid"):
            continue
        t = v["test"]
        print(f"{k:14s} thr {v['thr']}  dark {t['dark_found']}/{t['dark']}  pale {t['pale_found']}/{t['pale']}  "
              f"found {t['dark_found'] + t['pale_found']}  false {t['false']}")


# ───────── stage union (bonus) ─────────
def stage_union():
    """ft first, then the pixel-vector objects (variant a) on free ground; N and threshold from score.json."""
    sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
    from nkreview.detection.evaluate import drop
    from nkreview.detection.merge import merge
    import window_study as W
    res = json.loads((OUT / "score.json").read_text("utf-8"))
    stems = [p.stem for p in sorted((OUT / "feat").glob("*.npz"))]
    out = {}
    for variant in ("a", "b"):
        for cfg in (cname(n, s) for n, s in configs()):
            t = res[f"{variant}/{cfg}"]["thr"]; rows = []
            for stem in stems:
                truth, ign, pale, margin, split = load_eval(stem, cfg, False)
                if split != "test":
                    continue
                truth = drop(truth, margin, ign)
                p = np.load(OUT / "p" / cfg / f"{stem}.npy").astype(np.float32) / 255
                if variant == "a":
                    lab = inst_a(p, t)
                else:
                    lab0 = np.load(OUT / "inst_b" / cfg / f"{stem}.npy")
                    from scipy import ndimage as ndi
                    n = int(lab0.max()); mp = np.asarray(ndi.mean(p, lab0, np.arange(1, n + 1)))
                    lab = np.concatenate([[0], np.where(mp >= t, np.arange(1, n + 1), 0)])[lab0]
                ft = np.load(R1D / f"{stem}.npz")["ft"]
                m, _ = merge({"ft": drop(ft, margin, ign), "pv": drop(lab, margin, ign)})
                rows.append(W.score(truth, m, pale))
            out[f"{variant}/{cfg}"] = tot(rows)
            print(variant, cfg, out[f"{variant}/{cfg}"], flush=True)
    (OUT / "union.json").write_text(json.dumps(out, indent=1), "utf-8")


def stage_summary():
    """Mean and spread (min..max) over the seeds, from score.json (and union.json when present)."""
    res = json.loads((OUT / "score.json").read_text("utf-8"))
    uf = OUT / "union.json"
    uni = json.loads(uf.read_text("utf-8")) if uf.exists() else {}
    for src, name in ((res, "score"), (uni, "union")):
        for v in ("a", "b"):
            for n in NS:
                ks = [f"{v}/{cname(n, s)}" for s in (SEEDS if n != "all" else (0,))]
                if not all(k in src for k in ks):
                    continue
                rows = [src[k]["test"] if name == "score" else src[k] for k in ks]
                f = lambda g: [g(r) for r in rows]
                def ms(x):
                    return f"{np.mean(x):.0f} ({min(x)}..{max(x)})"
                thr = ",".join(str(src[k]["thr"]) for k in ks) if name == "score" else ""
                print(f"{name} {v} N={n:>3}: dark {ms(f(lambda r: r['dark_found']))}  pale {ms(f(lambda r: r['pale_found']))}  "
                      f"false {ms(f(lambda r: r['false']))}  thr {thr}")


if __name__ == "__main__":
    {"feat": stage_feat, "fit": stage_fit, "instanseg": stage_instanseg, "score": stage_score, "union": stage_union, "summary": stage_summary}[sys.argv[1]]()
