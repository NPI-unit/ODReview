"""Train the checker from a feature file (checker_data.py) and write the tree file.
Needs scikit-learn only, nothing from nkreview, so it runs in the engine's Python:

    python nkreview/adapt/fit_checker.py data.npz checker.json
"""

from __future__ import annotations

import json
import sys

import numpy as np


def export(gb, features: list[str], threshold: float) -> dict:
    """sklearn GradientBoostingClassifier (binary) -> plain numbers."""
    p = float(np.clip(gb.init_.class_prior_[1], 1e-6, 1 - 1e-6))
    trees = []
    for est in gb.estimators_[:, 0]:
        t = est.tree_
        leaf = t.children_left == -1
        trees.append({"feature": np.where(leaf, 0, t.feature).tolist(),
                      "threshold": np.where(leaf, 0.0, t.threshold).tolist(),
                      "left": np.where(leaf, 0, t.children_left).tolist(),
                      "right": np.where(leaf, 0, t.children_right).tolist(),
                      "leaf": leaf.astype(int).tolist(),
                      "value": (t.value[:, 0, 0] * gb.learning_rate).tolist()})
    return {"features": list(features), "baseline": float(np.log(p / (1 - p))), "threshold": threshold,
            "trees": trees}


def fit(X: np.ndarray, y: np.ndarray, groups: np.ndarray, features: list[str]) -> dict:
    from sklearn.ensemble import GradientBoostingClassifier
    gb = GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.05, subsample=0.8,
                                    random_state=0).fit(X, y)
    # 0.05: recall first; the review removes what is wrong, a missed nucleus is lost.
    # Leave-one-image-out on 4 adapt images, 07.12.2026 (research.md R1b).
    return export(gb, features, 0.05)


def main() -> int:
    z = np.load(sys.argv[1], allow_pickle=False)
    model = fit(z["X"], z["y"], z["groups"], [str(f) for f in z["features"]])
    model["trained_on"] = [str(n) for n in z["images"]] if "images" in z else []
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(model, f)
    print(f"{len(model['trees'])} trees, {int(z['y'].sum())} nuclei / {len(z['y'])} candidates -> {sys.argv[2]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
