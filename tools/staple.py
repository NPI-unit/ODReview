"""Experiment 3 (R1j): weight the contrast windows by how reliable they are, STAPLE-style.

STAPLE (Warfield 2004) estimates, without any truth, how often each rater says "yes" when
the object is real (sensitivity p) and "no" when it is not (specificity q), and from that the
probability W that each object is real. Here the raters are the 17 window detectors, the
objects are the merged candidates from tools/window_study.py (trust merge, contour of the
first trusted window), the votes are the found_<window> columns of candidates.npz.

Variants
  staple    EM per image, no truth at all (works on a new image as is)
  bayes     p and q counted from the adapt truth (weighted vote, naive Bayes);
            adapt scored leave-one-image-out, test with p, q from all adapt images
Window sets: all 17, and the R1e combination ft + wide_l + app_c + gamma.
Threshold on W chosen on adapt (objective 2*pale + dark - 0.5*false, as R1e), test counted once.

    .venv/bin/python tools/staple.py OUT_DIR     # OUT_DIR from window_study.py, writes staple.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

SETS = {"all 17": None, "ft+wide_l+app_c+gamma": ["ft", "wide_l", "app_c", "gamma"]}
THRESHOLDS = (0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9, 0.95, 0.99)
EPS = 0.01


def posterior(D: np.ndarray, p: np.ndarray, q: np.ndarray, f: float) -> np.ndarray:
    """P(real | votes) for candidates x windows 0/1 matrix D."""
    a = np.log(f) + (D * np.log(p) + (1 - D) * np.log(1 - p)).sum(1)
    b = np.log(1 - f) + ((1 - D) * np.log(q) + D * np.log(1 - q)).sum(1)
    return 1 / (1 + np.exp(b - a))


def staple(D: np.ndarray, iters: int = 100) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Binary STAPLE by EM. Start: every window good (p = q = 0.9), prior from the mean vote."""
    n = D.shape[1]
    p, q = np.full(n, 0.9), np.full(n, 0.9)
    f = float(np.clip(D.mean(), EPS, 1 - EPS))
    for _ in range(iters):
        W = posterior(D, p, q, f)
        p = np.clip((W[:, None] * D).sum(0) / max(W.sum(), 1e-9), EPS, 1 - EPS)
        q = np.clip(((1 - W)[:, None] * (1 - D)).sum(0) / max((1 - W).sum(), 1e-9), EPS, 1 - EPS)
        f = float(np.clip(W.mean(), EPS, 1 - EPS))
    return posterior(D, p, q, f), p, q


def counted(D: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """p, q, prior from labelled candidates (+1 smoothing)."""
    t, n = y == 1, y == 0
    p = (D[t].sum(0) + 1) / (t.sum() + 2)
    q = ((1 - D[n]).sum(0) + 1) / (n.sum() + 2)
    return p, q, float((t.sum() + 1) / (len(y) + 2))


def _selftest() -> None:
    rng = np.random.default_rng(0)
    y = rng.random(400) < 0.4
    good = np.stack([np.where(y, rng.random(400) < 0.9, rng.random(400) < 0.1) for _ in range(3)], 1)
    noise = rng.random((400, 2)) < 0.5
    W, p, q = staple(np.hstack([good, noise]).astype(float))
    assert (p[:3] > 0.8).all() and (abs(p[3:] - 0.5) < 0.15).all(), p
    assert ((W > 0.5) == y).mean() > 0.95


def main(out: Path) -> int:
    rows = json.loads((out / "images.json").read_text("utf-8"))
    d = np.load(out / "candidates.npz")
    names = [str(n) for n in d["names"]]
    img, test, y, pale = d["image"], d["test"].astype(bool), d["y"], d["pale"]
    truth = {part: (sum(r["truth_dark"] for r in rows if (r["split"] == "test") == part),
                    sum(r["truth_pale"] for r in rows if (r["split"] == "test") == part)) for part in (False, True)}

    def summary(keep, part):
        sel = keep & (test == part)
        df, pf = int((sel & (y == 1) & (pale == 0)).sum()), int((sel & (y == 1) & (pale == 1)).sum())
        D_, P_ = truth[part]
        return {"found": df + pf, "dark": f"{df}/{D_}", "pale": f"{pf}/{P_}", "false": int((sel & (y == 0)).sum()),
                "objective": 2 * pf + df - 0.5 * int((sel & (y == 0)).sum())}

    report = {"reference": {w: {lab: summary(d["X"][:, names.index(f"found_{w}")] > 0, part)
                                for lab, part in (("adapt", False), ("test", True))} for w in ("ft", "app")}}
    for set_name, wins in SETS.items():
        cols = [i for i, n in enumerate(names) if n.startswith("found_") and (wins is None or n[6:] in wins)]
        D = (d["X"][:, cols] > 0).astype(float)
        keep_any = D.sum(1) > 0                              # candidate came from this window set at all
        W_st, W_nb = np.zeros(len(y)), np.zeros(len(y))
        weights = {}
        for i in np.unique(img):
            m = (img == i) & keep_any
            W_st[m] = staple(D[m])[0]
            tr = (~test) & (img != i) & keep_any             # adapt images other than this one
            W_nb[m] = posterior(D[m], *counted(D[tr], y[tr]))
        _, p, q = staple(D[(~test) & keep_any])
        weights["staple, pooled adapt"] = {names[c][6:]: [round(float(a), 2), round(float(b), 2)]
                                           for c, a, b in zip(cols, p, q)}
        p, q, _ = counted(D[(~test) & keep_any], y[(~test) & keep_any])
        weights["counted from adapt truth"] = {names[c][6:]: [round(float(a), 2), round(float(b), 2)]
                                               for c, a, b in zip(cols, p, q)}
        res = {"weights [p, q]": weights}
        for meth, W in (("staple", W_st), ("bayes", W_nb)):
            grid = {str(t): {"adapt": summary(keep_any & (W >= t), False), "test": summary(keep_any & (W >= t), True)}
                    for t in THRESHOLDS}
            best = max(grid, key=lambda t: grid[t]["adapt"]["objective"])
            res[meth] = {"chosen on adapt": best, **grid[best], "grid": grid}
            print(f"{set_name:24s} {meth:6s} W>={best:5s} adapt {grid[best]['adapt']}  test {grid[best]['test']}")
        report[set_name] = res
    for w in ("ft", "app"):
        print(f"{w:31s} adapt {report['reference'][w]['adapt']}  test {report['reference'][w]['test']}")
    (out / "staple.json").write_text(json.dumps(report, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    _selftest()
    sys.exit(main(Path(sys.argv[1])))
