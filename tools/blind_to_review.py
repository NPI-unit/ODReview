"""Puts ft's results next to the blind annotation, to be labelled in the app (study "Blind P2ME02R2"):
- ft's wrong proposals (objects matching no drawn nucleus, sure or unsure) become round 2 candidates
  (src "nuclei_ft"): approve = it is a nucleus after all, reject = not one, unsure.
- drawn nuclei ft missed get a comment circle "ft missed", to look at once more.
Backs up every review file first; never overwrites candidates already there.

    .venv/bin/python tools/blind_to_review.py FT_MASK_DIR BACKUP_DIR [--write]
"""
import json, shutil, sys
from pathlib import Path
import numpy as np
from skimage.measure import approximate_polygon, find_contours
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nkreview.detection.evaluate import match
from nkreview.review.pale import mark_edge
from nkreview.state import MANUAL_ID_BASE, Review
from nkreview.study import list_studies

MISSED = "ft missed this nucleus (blind check)"


def rasterize(polys, shape):
    from skimage.draw import polygon as fill_poly
    lab = np.zeros(shape, np.int32)
    for k, p in enumerate(polys, 1):
        p = np.asarray(p, float)
        rr, cc = fill_poly(p[:, 1], p[:, 0], shape)
        lab[rr, cc] = k
    return lab


def poly_of(m: np.ndarray) -> list:
    ys, xs = np.nonzero(m)
    y0, x0 = ys.min(), xs.min()
    cont = max(find_contours(np.pad(m[y0:ys.max() + 1, x0:xs.max() + 1], 1).astype(np.uint8), 0.5), key=len)
    return [[round(float(x + x0 - 1), 1), round(float(y + y0 - 1), 1)] for y, x in approximate_polygon(cont, 0.8)]


def main(ft_dir: Path, backup: Path, write: bool) -> None:
    st = next(s for s in list_studies() if s.name == "Blind P2ME02R2")
    backup.mkdir(parents=True, exist_ok=True)
    for info in sorted(st.images(), key=lambda i: i.path.name):
        rv = Review.load(info.folder, info.path)
        ft = np.load(ft_dir / f"{info.path.stem}_ft.npy")
        val = {int(k) - MANUAL_ID_BASE: d["value"] for k, d in rv.decisions.items()}
        drawn = rasterize(rv.manual, ft.shape)                       # every drawn outline, sure or unsure
        sure = rasterize([p for i, p in enumerate(rv.manual) if val.get(i) == "nucleus"], ft.shape)
        hit = set(match(drawn, ft).values())
        wrong = [k for k in np.unique(ft[ft > 0]) if k not in hit]
        props = []
        for k in wrong:
            m = ft == k
            ys, xs = np.nonzero(m)
            props.append({"poly": poly_of(m), "src": ["nuclei_ft"], "state": "",
                          "x": round(float(xs.mean()), 1), "y": round(float(ys.mean()), 1)})
        props.sort(key=lambda d: (int(d["y"] // 120), d["x"] if int(d["y"] // 120) % 2 == 0 else -d["x"]))
        mark_edge(props, ft.shape, st.settings.edge_margin)
        found = set(match(sure, ft))
        missed = [t for t in np.unique(sure[sure > 0]) if t not in found]
        marks = []
        for t in missed:
            ys, xs = np.nonzero(sure == t)
            r = max(xs.max() - xs.min(), ys.max() - ys.min()) / 2 + 12
            marks.append({"x": round(float(xs.mean()), 1), "y": round(float(ys.mean()), 1), "r": round(float(r), 1),
                          "text": MISSED})
        shown = sum(not p["edge"] for p in props)
        state = "has candidates already, skipped" if rv.proposals is not None else ""
        print(f"{info.path.stem[-3:]}: {shown} wrong ft proposals to label ({len(props) - shown} at the edge, hidden), "
              f"{len(marks)} missed nuclei marked {state}")
        if write and rv.proposals is None:
            shutil.copyfile(Review.path(info.folder, info.path), backup / Review.path(info.folder, info.path).name)
            rv.proposals = props
            rv.marks = [m for m in rv.marks if m.get("text") != MISSED] + marks
            rv.save(info.folder, info.path)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), "--write" in sys.argv)
