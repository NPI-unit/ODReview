"""Check the knee defaults on a set of images (spec 003 T026): how many nuclei get a knee, and a
gallery of them with the inner contour dashed, for a person to judge "contour too large".

    python tools/rim_check.py IMAGE_DIR MASK_DIR OUT_DIR [pixel_size]

MASK_DIR holds <image stem>_ft.npy label images. Reads only; writes into OUT_DIR.
I₀ here is the 95th percentile of the grey value away from all nuclei (an approximation for the
check, not the study's I₀ fields).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from skimage.segmentation import find_boundaries

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nkreview import measures as M                      # noqa: E402
from nkreview.measure import gray_image                 # noqa: E402
from nkreview.measures import rim                       # noqa: E402
from nkreview.state import load_image                   # noqa: E402

PAD = 6
TILE = 160


def main(img_dir: Path, mask_dir: Path, out: Path, ps: float) -> None:
    out.mkdir(parents=True, exist_ok=True)
    rows, tiles = [], []
    for f in sorted(mask_dir.glob("*_ft.npy")):
        stem = f.name[:-len("_ft.npy")]
        path = next(img_dir.glob(stem + ".*"))
        img = load_image(path)
        gray = gray_image(img, "mean")
        lab = np.load(f)
        away = ~ndi.binary_dilation(lab > 0, iterations=8)
        i0 = float(np.percentile(gray[away], 95))
        for k, sl in enumerate(ndi.find_objects(lab), 1):
            if sl is None:
                continue
            sl = tuple(slice(max(s.start - PAD, 0), s.stop + PAD) for s in sl)
            m = lab[sl] == k
            if m.sum() < 20:
                continue
            r = M.run(M.Ctx(rgb=img[sl], gray=gray[sl], i0=i0, pixel_size=ps), m, ["radial_rim"])
            knee = rim.has_knee(r, rim.DEFAULTS)
            rows.append({"image": stem[-3:], "id": k, **{c: round(v, 3) for c, v in r.items()}, "knee": knee})
            if knee:
                tiles.append((r["rim_slope_pct_per_um"], stem[-3:], k, img[sl][..., :3], m,
                              rim.trim_mask(m, r["rim_width_um"], ps)))
    with open(out / "rim.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, rows[0].keys()); w.writeheader(); w.writerows(rows)
    n = len(rows)
    print(f"{n} nuclei, knee at the defaults: {sum(r['knee'] for r in rows)}")
    for thr in (20, 30, 40, 60):
        for mx in (0.3, 0.4, 0.5):
            s = {**rim.DEFAULTS, "threshold_pct_per_um": thr, "max_frac": mx}
            print(f"  threshold {thr} %/µm, seam ≤ {int(mx * 100)} %: {sum(rim.has_knee(r, s) for r in rows)}")
    tiles.sort(key=lambda t: -t[0])
    cols = 8
    sheet = Image.new("RGB", (cols * TILE, ((len(tiles) + cols - 1) // cols) * (TILE + 14)), "white")
    d = ImageDraw.Draw(sheet)
    for j, (slope, im, k, rgb, m, inner) in enumerate(tiles):
        t = rgb.copy()
        t[find_boundaries(m, mode="inner")] = (40, 200, 90)                  # whole contour
        b = find_boundaries(inner, mode="inner")
        yy, xx = np.nonzero(b)
        dash = ((yy + xx) // 2) % 2 == 0                                     # inner contour dashed
        t[yy[dash], xx[dash]] = (230, 60, 200)
        x, y = (j % cols) * TILE, (j // cols) * (TILE + 14)
        sheet.paste(Image.fromarray(t).resize((TILE, TILE), Image.NEAREST), (x, y))
        d.text((x + 2, y + TILE), f"{im}/{k} {slope:.0f}%", fill="black")
    sheet.save(out / "rim_gallery.png")
    print(f"gallery: {out / 'rim_gallery.png'} ({len(tiles)} nuclei, steepest first)")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(Path(a[0]), Path(a[1]), Path(a[2]), float(a[3]) if len(a) > 3 else 0.25)
