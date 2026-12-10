"""Round 2 of the review: pale nuclei, found by the two-stage detector next to the
cells the review already shows (research R1b: they come out only on the enhanced image)."""

from __future__ import annotations

import numpy as np

from . import decisions as dc

OVERLAP = 0.2       # a candidate this much inside a shown cell is that cell, not a new one
NUCLEUS = "nucleus"  # decision value until the study has its own classes (T029)


def find(img: np.ndarray, pixel_size: float, cell_labels: np.ndarray, stain_vectors=None) -> list[dict]:
    """Proposals {"poly", "src", "p", "state": ""}, top to bottom, left to right."""
    from ..detection import checker, versions
    from ..detection.detect import candidates, keep
    f = versions.current()
    model = checker.load(f) if f else None
    c = candidates(img, pixel_size, stain_vectors=stain_vectors, dab_labels=cell_labels)
    lab, p = keep(c, model)
    orig = [int(v) for v in np.unique(c.labels[lab > 0])]     # keep() renumbers in this order
    out = []
    for k in range(1, int(lab.max()) + 1):
        m = lab == k
        if not m.any() or (cell_labels[m] > 0).mean() > OVERLAP:
            continue
        out.append(proposal(m, sorted(c.sources[orig[k - 1] - 1]), float(p[k - 1])))
    return reading_order(out)


def proposal(m: np.ndarray, src: list, p: float) -> dict:
    """One round-2 proposal {"poly", "src", "p", "state": "", "x", "y"} from its mask."""
    from skimage.measure import approximate_polygon, find_contours
    ys, xs = np.nonzero(m)
    y0, x0 = ys.min(), xs.min()
    cont = max(find_contours(np.pad(m[y0:ys.max() + 1, x0:xs.max() + 1], 1).astype(np.uint8), 0.5), key=len)
    cont = approximate_polygon(cont, 0.8)
    poly = [[round(float(x + x0 - 1), 1), round(float(y + y0 - 1), 1)] for y, x in cont]
    return {"poly": poly, "src": list(src), "p": round(p, 3), "state": "",
            "x": round(float(xs.mean()), 1), "y": round(float(ys.mean()), 1)}


def reading_order(props: list[dict]) -> list[dict]:
    """Top to bottom in 120 px bands, left to right, then right to left (a snake)."""
    return sorted(props, key=lambda d: (int(d["y"] // 120), d["x"] if int(d["y"] // 120) % 2 == 0 else -d["x"]))


def next_open(props: list[dict], after: int = -1) -> int:
    """Index of the next undecided proposal after `after`, wrapping round; -1 = none.
    Unsure counts as decided (Finn, 2026-12-07): it does not come back."""
    n = len(props)
    for i in list(range(after + 1, n)) + list(range(0, min(after + 1, n))):
        if props[i]["state"] == "" and not props[i].get("edge"):
            return i
    return -1


def mark_edge(props: list[dict], shape: tuple, margin: int) -> None:
    """Flag proposals cut off by the image edge (not shown, not counted); follows the setting."""
    H, W = shape
    for d in props:
        xs, ys = zip(*d["poly"])
        d["edge"] = margin > 0 and (min(xs) < margin or min(ys) < margin or W - max(xs) <= margin or H - max(ys) <= margin)


def decide(rv, i: int, val: str, manual_base: int, by: str = "") -> int | None:
    """Approve, reject or leave unsure proposal i. Approving makes it a drawn cell, confirmed;
    returns that cell's id. The caller saves rv."""
    prop = rv.proposals[i]
    if val in (dc.NOT_NUCLEUS, dc.UNSURE):
        prop["state"] = "rejected" if val == dc.NOT_NUCLEUS else dc.UNSURE
        return None
    prop["state"] = "approved"
    rv.manual.append([list(pt) for pt in prop["poly"]])
    cid = manual_base + len(rv.manual) - 1
    prop["cell"] = cid
    dc.decide(rv, cid, val, by=by or "pale")
    return cid
