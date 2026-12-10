"""Which windows to run, chosen for pale nuclei (research R1e). Needs scikit-learn only:

    <python with scikit-learn> tools/window_search.py OUT_DIR

Reads OUT_DIR/candidates.npz from tools/window_study.py (candidates merged from all
windows). A combination = the windows whose models run; a candidate is in reach if one of
them found it, and its vector holds found/IoU for those windows, its shape and the
contrast of every response map (cheap, no model). Greedy forward selection, each step
scored leave-one-image-out on the adapt part only:  2 * pale + dark - 0.5 * false  at the
best of a few thresholds. The test part is counted once, for the chosen combinations.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

THRESHOLDS = (0.1, 0.2, 0.3, 0.5)
MAX_WINDOWS = 6


def gain(pale, dark, false):
    return 2 * pale + dark - 0.5 * false


def main(out: Path) -> int:
    from sklearn.ensemble import HistGradientBoostingClassifier
    d = np.load(out / "candidates.npz")
    X, img, test, y, pale, names = d["X"], d["image"], d["test"].astype(bool), d["y"], d["pale"], list(d["names"])
    wins = [n[6:] for n in names if n.startswith("found_")]
    base = [i for i, n in enumerate(names) if not n.startswith(("found_", "iou_")) and n != "votes"]
    A = ~test

    def model():
        return HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_depth=4, random_state=0)

    def run(ws, part_test=False):
        found = X[:, [names.index(f"found_{w}") for w in ws]].sum(1) > 0
        ci = base + [names.index(f"{p}_{w}") for w in ws for p in ("found", "iou")]
        p = np.zeros(len(y))
        if part_test:
            tr = A & found
            p[test] = model().fit(X[tr][:, ci], y[tr]).predict_proba(X[test][:, ci])[:, 1]
        else:
            for i in np.unique(img[A]):
                tr, te = A & found & (img != i), A & (img == i)
                p[te] = model().fit(X[tr][:, ci], y[tr]).predict_proba(X[te][:, ci])[:, 1]
        p[~found] = 0
        part = test if part_test else A
        res = {}
        for t in THRESHOLDS:
            k = part & (p >= t)
            res[t] = (int((k & (y == 1) & (pale == 1)).sum()), int((k & (y == 1) & (pale == 0)).sum()),
                      int((k & (y == 0)).sum()))
        return res

    report = {}
    for label, pool in (("untrained only", [w for w in wins if w not in ("ft", "app")]),
                        ("all", wins)):
        chosen, steps = [], []
        while len(chosen) < MAX_WINDOWS:
            best = None
            for w in pool:
                if w in chosen:
                    continue
                res = run(chosen + [w])
                t = max(res, key=lambda t: gain(*res[t]))
                g = gain(*res[t])
                if best is None or g > best[0]:
                    best = (g, w, t, res[t])
            if steps and best[0] <= steps[-1]["gain"]:
                break
            chosen.append(best[1])
            steps.append({"windows": list(chosen), "gain": best[0], "threshold": best[2],
                          "adapt pale/dark/false": best[3]})
            print(label, steps[-1], flush=True)
        for s in steps:
            s["test pale/dark/false"] = run(s["windows"], True)[s["threshold"]]
            print(label, "test", s["windows"], s["test pale/dark/false"], flush=True)
        report[label] = steps
    (out / "search.json").write_text(json.dumps(report, indent=1), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
