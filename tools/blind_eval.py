"""Blind annotation (Desktop/test, study 'Blind P2ME02R2') vs ft and the app's old InstanSeg.
Reads the review files, writes nothing next to the images; ft masks cached in the scratchpad."""
import json, sys
from pathlib import Path
import numpy as np
from skimage.draw import polygon as fill_poly
sys.path.insert(0, "/Users/finndreisigacker/Desktop/Apps/NKReview")
from nkreview.detection.evaluate import drop, match, pale_ids
from nkreview.detection.proposers import nuclei_ft
from nkreview.state import load_image, Review, MANUAL_ID_BASE
from nkreview.study import list_studies

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/private/tmp/claude-501/s/757897190278/scratchpad/blind")
st = next(s for s in list_studies() if s.name == "Blind P2ME02R2")
margin = st.settings.edge_margin
GROUP = {"013": "adapt", "015": "adapt", "017": "adapt", "018": "ref-test", "014": "new", "016": "new", "019": "new"}

def rasterize(polys, shape):
    lab = np.zeros(shape, np.int32)
    for k, p in enumerate(polys, 1):
        p = np.asarray(p, float)
        rr, cc = fill_poly(p[:, 1], p[:, 0], shape)
        lab[rr, cc] = k
    return lab

rows = []
for info in sorted(st.images(), key=lambda i: i.path.name):
    num = info.path.stem[-3:]
    rgb = load_image(info.path)[..., :3]
    rv = Review.load(info.folder, info.path)
    val = {int(k) - MANUAL_ID_BASE: d["value"] for k, d in rv.decisions.items()}
    sure = [p for i, p in enumerate(rv.manual) if val.get(i) == "nucleus"]
    unsure = [p for i, p in enumerate(rv.manual) if val.get(i) == "unsure"]
    props = [d for d in (rv.proposals or []) if not d.get("edge")]
    unsure += [d["poly"] for d in props if d["state"] == "unsure"]     # ft candidates labelled unsure afterwards
    truth = drop(rasterize(sure, rgb.shape[:2]), margin)
    uns = drop(rasterize(unsure, rgb.shape[:2]), margin)
    pale = pale_ids(rgb, truth)
    pale_u = pale_ids(rgb, uns)
    f = OUT / f"{info.path.stem}_ft.npy"
    if not f.exists():
        np.save(f, nuclei_ft(rgb))
    preds = {"ft": np.load(f)}
    npz = info.folder / ".nk_cache" / f"{info.path.stem}_cellpose.npz"
    if npz.exists():
        preds["instanseg (old app)"] = np.load(npz)["masks"].astype(np.int32)
    row = {"image": num, "group": GROUP.get(num, "?"), "sure": int(len(np.unique(truth[truth > 0]))),
           "pale": len(pale), "unsure": int(len(np.unique(uns[uns > 0]))), "unsure_pale": len(pale_u),
           "checked": {k: sum(d["state"] == v for d in props) for k, v in
                       (("approved", "approved"), ("rejected", "rejected"), ("unsure", "unsure"), ("open", ""))}}
    for name, pred in preds.items():
        pred = drop(pred, margin)
        m = match(truth, pred)
        mu = match(uns, pred)                             # predictions on an unsure nucleus: neither hit nor false
        ids = [t for t in np.unique(truth[truth > 0])]
        used = set(m.values()) | set(mu.values())
        n_pred = len(np.unique(pred[pred > 0]))
        row[name] = {"found": len(m), "dark": sum(t in m and t not in pale for t in ids),
                     "pale": sum(t in m and t in pale for t in ids), "unsure_found": len(mu),
                     "false": n_pred - len(used)}
    rows.append(row)
    print(json.dumps(row), flush=True)
(OUT / "blind_eval.json").write_text(json.dumps(rows, indent=1))
