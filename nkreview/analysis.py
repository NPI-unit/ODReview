"""One image from pixels to per-cell rows: contour → I₀ fields → OD → statistics.

Cellpose is the only slow step and is cached; everything here runs in well
under a second per image, so it is simply recomputed whenever the user changes
something (threshold, method, a discarded or drawn cell, an I₀ field).

Main value per cell is the Fiji-conform grey OD (see measure.py), or — when the
study says so — the DAB share after colour unmixing, against the I₀ of a ring
around the cell. Both are always exported; the total RGB OD and a ring-I₀
control are extra columns.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

from . import od as odm
from .classes import class_keys, classify_od, effective_schema
from .measure import CellMeasure, PROFILE_RINGS, _seed, gray_image, measure_cell, place_image_fields
from .segment import (
    METHOD_CELLPOSE, METHOD_HYBRID, METHOD_THRESHOLD, cached_contrast, cached_cellpose, params_for_image, polygon_mask,
    refine_hybrid, threshold_segment,
)
from .state import I0_LOCAL, I0_PER_IMAGE, I0_RELATIVE, MANUAL_ID_BASE, OD_DAB, Review, Settings

IMAGE_KEY = "image"     # Review.i0_fields / i0_seed key of the per-image fields

STATUS_KEPT = "kept"
STATUS_DISCARDED = "discarded"
STATUS_EXCLUDED = "excluded"


@dataclass
class ImageResult:
    labels: np.ndarray                  # final cell labels (manual cells included)
    method: str                         # what actually produced the contours
    threshold: float
    background: odm.Background
    stains: np.ndarray                  # HxWx3 OD per stain channel
    tod: np.ndarray                     # HxW total OD (unsmoothed)
    gray: np.ndarray                    # HxW grey value as the method defines it
    rows: list[dict] = field(default_factory=list)   # every cell, with its status
    image_fields: list | None = None    # I₀ per image: the image's fields (else None)
    pins_changed: bool = False          # rv.i0_auto changed: the caller should save the review
    cells: dict[int, CellMeasure] = field(default_factory=dict)
    note: str = ""


def _contours(img, s: Settings, rv: Review, cp: np.ndarray | None,
              method: str, thr: float):
    """(labels, method actually used, background, smoothed total OD, note)."""
    note = ""
    if method in (METHOD_HYBRID, METHOD_CELLPOSE) and cp is None:
        method, note = METHOD_THRESHOLD, "Segmentation has not run yet – OD threshold used"
    # I₀ first from a provisional mask (Cellpose, or a rough threshold on an
    # image-median I₀), then the contour from the OD that I₀ defines.
    if cp is not None:
        provisional = cp > 0
    else:
        rough = odm.estimate_background(img, None)
        provisional = threshold_segment(odm.smoothed_total_od(img, rough.i0), thr, s.min_area) > 0
    bg = odm.estimate_background(img, provisional, rv.roi)
    tod_s = odm.smoothed_total_od(img, bg.i0)
    if method == METHOD_CELLPOSE:
        labels = cp.copy()
    elif method == METHOD_HYBRID:
        labels = refine_hybrid(cp, tod_s, thr, s.grow)
    else:
        labels = threshold_segment(tod_s, thr, s.min_area)
    return labels, method, bg, tod_s, note


def _ring_i0(img, labels, cid, sl, inner, outer):
    H, W = labels.shape
    y0, y1 = max(sl[0].start - outer - 1, 0), min(sl[0].stop + outer + 1, H)
    x0, x1 = max(sl[1].start - outer - 1, 0), min(sl[1].stop + outer + 1, W)
    sub = labels[y0:y1, x0:x1]
    cell = sub == cid
    ring = ndi.binary_dilation(cell, iterations=outer) & ~ndi.binary_dilation(cell, iterations=inner)
    ring &= ~ndi.binary_dilation(sub > 0, iterations=inner)     # keep clear of all cells
    pix = img[y0:y1, x0:x1][ring]
    if len(pix) < 50:
        return None
    return np.median(pix.reshape(-1, 3), axis=0)


def area_limits(s: Settings, image: Path) -> tuple[float, float]:
    """Kept object area in px (0 = no limit). The objective's tile gives a nucleus Ø in µm,
    turned into px with the file's own µm/px; else the study's px areas, scaled when the
    image has another pixel size than the study."""
    from .segment import image_objective
    px = params_for_image(image, s.cellpose).pixel_size
    rule = s.objectives.get(image_objective(image), {})
    if px and (rule.get("min_d") or rule.get("max_d")):
        disc = lambda d: np.pi * (d / 2) ** 2 / px ** 2
        return disc(rule.get("min_d") or 0), disc(rule.get("max_d") or 0)
    k = (s.cellpose.pixel_size / px) ** 2 if px and s.cellpose.pixel_size else 1.0
    return s.min_cell_area * k, s.max_cell_area * k


def pixel_size(s: Settings, image: Path) -> float | None:
    """µm per px: the file's own, else the study's objective; None if unknown."""
    return params_for_image(image, s.cellpose).pixel_size or s.cellpose.pixel_size or None


DECISIONS = ("confirmed", "not_nucleus", "unsure", "open", "excluded")


def decision_of(status: str, cid: int, confirmed: set, discarded: set, unsure: set) -> str:
    """The reviewer's verdict on one cell, as counted: only "confirmed" enters counts and means."""
    if cid in discarded:
        return "not_nucleus"
    if status != STATUS_KEPT:
        return "excluded"           # image edge, no background: never reviewed
    if cid in confirmed:
        return "confirmed"
    return "unsure" if cid in unsure else "open"


def count_image(rows: list[dict], schema: dict | None = None) -> dict:
    """Counts of one image (FR-012): confirmed nuclei, by origin, and what is left; OD and
    positive share over the confirmed ones only; n_<class> per class of `schema`."""
    c = {f"n_{d}": sum(r.get("decision") == d for r in rows) for d in DECISIONS}
    ok = [r for r in rows if r.get("decision") == "confirmed"]
    c["n_pale"] = sum(r.get("origin") == "pale" for r in ok)
    c["n_drawn"] = sum(r.get("origin") == "drawn" for r in ok)
    od = [r["od"] for r in ok if r.get("od") is not None]
    pos = [r["positive"] for r in ok if r.get("positive") is not None]
    c["od_mean"] = round(float(np.mean(od)), 4) if od else None
    c["n_positive"] = sum(pos) if pos else None
    c["share_positive"] = round(sum(pos) / len(pos), 4) if pos else None
    for k in class_keys(schema):
        c[f"n_{k}"] = sum(r.get("class") == k for r in ok)
    return c


def field_spread(means: list) -> float | None:
    """Largest deviation of one I₀ field from the fields' mean, in % (None below 2 fields)."""
    if len(means) < 2:
        return None
    m = float(np.mean(means))
    return float(np.max(np.abs(np.asarray(means) - m)) / m * 100) if m else None


def _r(v, n=4):
    return None if v is None else round(float(v), n)


BODY_GREY = 15.0      # shortcut: the default `pale_grey` of Study.rounds; pass the study's value when it varies


def cell_bodies(folder: Path, image: Path, shape: tuple, proposals: list | None, free: np.ndarray,
                margin: int) -> np.ndarray:
    """Where a cell body may be that the contours miss: every pale candidate not approved (an approved
    one is a drawn cell already) and every spot of the contrast image darker than its free background
    by more than BODY_GREY, each grown by `margin` px."""
    out = np.zeros(shape, bool)
    for p in proposals or []:
        if p.get("state") != "approved" and p.get("poly"):
            out |= polygon_mask(shape, p["poly"])
    c = cached_contrast(folder, image)
    if c is not None and c.shape[:2] == shape and free.any():
        g = c[..., 0].astype(np.float32)
        out |= g < float(np.median(g[free])) - BODY_GREY
    return ndi.binary_dilation(out, iterations=margin) if out.any() and margin > 0 else out


def analyze(folder: Path, image: Path, img: np.ndarray, s: Settings, rv: Review,
            cp: np.ndarray | None = None, limits: tuple | None = None) -> ImageResult:
    """`limits`: kept nucleus area in px from an Objective step; None = area_limits()."""
    if cp is None:
        cp = cached_cellpose(folder, image, s.cellpose)
    method = rv.method or s.method
    thr = float(rv.threshold if rv.threshold is not None else s.threshold)
    labels, used, bg, tod_s, note = _contours(img, s, rv, cp, method, thr)
    lo, hi = limits if limits is not None else area_limits(s, image)
    px_um = pixel_size(s, image)
    if (lo > 0 or hi > 0) and labels.max():
        # Cellpose finds specks (debris, noise) far smaller than any nucleus
        sizes = np.bincount(labels.ravel())
        drop = (sizes < lo) | ((hi > 0) & (sizes > hi))
        drop[0] = False
        labels[drop[labels]] = 0

    for k, poly in enumerate(rv.manual):
        m = polygon_mask(labels.shape, poly)
        labels[m] = MANUAL_ID_BASE + k

    od = odm.od_rgb(img, bg.i0)
    stains = odm.deconvolve(od, s.stain_vectors)
    tod = odm.total_od(od)
    gray = gray_image(img, s.gray_mode)
    res = ImageResult(labels, used, thr, bg, stains, tod, gray, note=note)

    # Background fields may not sit on stained debris either.
    background_ok = tod_s < thr
    # The image's free background: far from every cell, unstained. Reference
    # for the relative I₀ check (exposure differs between series).
    free = ~ndi.binary_dilation(labels > 0, iterations=40) & background_ok
    i0_ref = float(np.median(gray[free][::7])) if free.sum() > 5000 else None
    # Cell bodies seen only in enhanced contrast: new I₀ fields keep off them; fields already
    # stored or set by hand stay (Finn, 2026-12-11; a hint for those was dropped as unreliable).
    bodies = cell_bodies(folder, image, labels.shape, rv.proposals, free, s.i0_ring_inner)
    place_ok, place_free = background_ok & ~bodies, free & ~bodies
    H, W = labels.shape
    discarded = set(int(v) for v in rv.discarded)
    confirmed = set(int(v) for v in rv.confirmed)
    unsure = {int(k) for k, d in rv.decisions.items() if k.isdigit() and d.get("value") == "unsure"}
    from_pale = {int(p["cell"]) for p in (rv.proposals or []) if p.get("state") == "approved" and p.get("cell") is not None}
    margin = max(int(getattr(s, "edge_margin", 0) or 0), 0)
    i0_img = np.asarray(bg.i0)
    by_dab = s.main_od == OD_DAB
    foxp3 = s.stain_preset == odm.FOXP3_PRESET
    inv = np.linalg.inv(odm.stain_matrix(s.stain_vectors))
    schema = effective_schema(s)
    speckle_dab = None
    if foxp3:
        # Control: background speckle is FoxP3 chromogen without DAB, so its DAB share must be ~0.
        sp = ~ndi.binary_dilation(labels > 0, iterations=40) & (tod > 0.04)
        if sp.mean() >= 0.005:
            speckle_dab = float(stains[..., odm.DAB][sp].mean())
    # Automatically placed fields stay where they were first placed (research R8); new
    # settings that move contours or fields place them anew. Drawn cells are not part of it.
    key = repr((used, thr, lo, hi, s.cellpose, s.i0_scope, s.i0_fields, s.i0_field_size,
                s.i0_ring_inner, s.i0_ring_outer))
    if rv.i0_auto_key != key:
        res.pins_changed = bool(rv.i0_auto) or rv.i0_auto_key != ""
        rv.i0_auto, rv.i0_auto_key = {}, key

    def _pin(k: str, fields: list) -> None:
        if k not in rv.i0_fields and rv.i0_auto.get(k) != fields:
            rv.i0_auto[k] = [list(p) for p in fields]
            res.pins_changed = True

    if s.i0_scope == I0_PER_IMAGE:
        res.image_fields = (rv.i0_fields.get(IMAGE_KEY) or rv.i0_auto.get(IMAGE_KEY)
                            or place_image_fields(place_free, s, _seed(image.name, 0, int(rv.i0_seed.get(IMAGE_KEY, 0)))))
        _pin(IMAGE_KEY, res.image_fields)
    for idx, sl in enumerate(ndi.find_objects(labels), start=1):
        if sl is None:
            continue
        cid = idx
        m = labels[sl] == cid
        n = int(m.sum())
        if n == 0:
            continue
        cm = measure_cell(gray, labels, cid, sl, place_ok, s, image.name,
                          manual_fields=rv.i0_fields.get(str(cid)) or rv.i0_auto.get(str(cid)),
                          redraw=int(rv.i0_seed.get(str(cid), 0)), image_fields=res.image_fields)
        res.cells[cid] = cm
        if res.image_fields is None and cm.fields:
            _pin(str(cid), cm.fields)
        dab = stains[sl][..., odm.DAB][m]
        h = stains[sl][..., 0][m]
        t = tod[sl][m]
        ys, xs = np.nonzero(m)
        ring = _ring_i0(img, labels, cid, sl, s.ring_inner, s.ring_outer)
        ring_dev = None if ring is None else float(np.max(np.abs(ring - i0_img) / i0_img) * 100)
        manual = cid >= MANUAL_ID_BASE
        h_mean = float(h.mean())
        dev = None if (cm.i0 is None or not i0_ref) else (cm.i0 - i0_ref) / i0_ref * 100
        spread = field_spread(cm.field_means)
        if s.i0_check == I0_RELATIVE:
            cm.i0_ok = dev is not None and abs(dev) <= s.i0_rel_pct
        elif s.i0_check == I0_LOCAL and cm.i0 is not None:
            cm.i0_ok = spread is None or spread <= s.i0_rel_pct      # one field: nothing to compare
        # OD against the ring's I₀ instead of the image's: a shift per channel, and
        # unmixing is linear. The ring median ignores speckle and follows the shading.
        shift = np.zeros(3) if ring is None else np.log10(np.clip(ring, 1, None) / i0_img)
        od_fox, od_dab, od_rest = np.array([h_mean, dab.mean(), stains[sl][..., 2][m].mean()]) + shift @ inv
        od_blue = float(od[sl][..., 2][m].mean() + shift[2])
        main = float(od_dab) if by_dab else cm.od
        if by_dab:
            cm.i0_ok = True                 # the field check belongs to the grey OD
        near_edge = margin > 0 and (sl[0].start < margin or sl[1].start < margin
                                     or H - sl[0].stop < margin or W - sl[1].stop < margin)
        if cid in discarded:
            status, reason = STATUS_DISCARDED, "by hand"
        elif near_edge:                     # cut off by the image edge: its OD is not the whole nucleus
            status, reason = STATUS_EXCLUDED, "image edge"
        elif by_dab:
            status, reason = STATUS_KEPT, ""
        elif cm.i0 is None:                 # no OD at all: nothing a reviewer could confirm
            status, reason = STATUS_EXCLUDED, "no background next to the cell"
        # A failed I₀ check is a warning, not an exclusion: the cell stays kept, is shown
        # for a look, and counts once the reviewer confirms it (summary.csv: confirmed only).
        elif not cm.i0_ok and s.i0_check == I0_RELATIVE:
            status, reason = STATUS_KEPT, (
                "no free background in the image" if dev is None
                else f"I₀ {cm.i0:.1f} deviates {dev:+.1f} % from the background")
        elif not cm.i0_ok and s.i0_check == I0_LOCAL:
            status, reason = STATUS_KEPT, f"I₀ fields disagree by {spread:.1f} %"
        elif not cm.i0_ok:
            status, reason = STATUS_KEPT, f"I₀ {cm.i0:.1f} outside {s.i0_min:g}–{s.i0_max:g}"
        else:
            status, reason = STATUS_KEPT, ""
        row = {
            "cell": cid,
            "status": status,
            "reason": reason,
            "discarded": cid in discarded,
            # only a kept cell can be confirmed; summary.csv counts confirmed cells only
            "confirmed": status == STATUS_KEPT and cid in confirmed,
            "has_note": bool(str(rv.notes.get(str(cid), "")).strip()),
            "i0_warning": status == STATUS_KEPT and not cm.i0_ok,
            "manual": manual,
            "origin": "pale" if cid in from_pale else ("drawn" if manual else "model"),
            "decision": decision_of(status, cid, confirmed, discarded, unsure),
            "contour": "manual" if manual else used,
            "area_px": n,
            "x": round(float(xs.mean() + sl[1].start), 1),
            "y": round(float(ys.mean() + sl[0].start), 1),
            "edge": near_edge,
            "unsure": cid in unsure and cid not in discarded and cid not in confirmed,
            "edge_cell": bool(sl[0].start == 0 or sl[1].start == 0 or sl[0].stop == H or sl[1].stop == W),
            "od": _r(main),
            "i0": _r(cm.i0, 2),
            "i0_ok": cm.i0_ok,
            "i0_background": _r(i0_ref, 2),
            "i0_dev_pct": _r(dev, 2),
            "i0_field_spread_pct": _r(spread, 2),
            "positive": (None if s.pos_threshold <= 0 or main is None
                        else bool(main > s.pos_threshold)),
            "class": classify_od(main, schema),
            "class_source": "rule",     # later: "reviewer" once a class is set by hand
            "mean_gray": _r(cm.mean_gray, 2),
            "pixel_od_mean": _r(cm.pix_mean),
            "pixel_od_sd": _r(cm.pix_sd),
            "pixel_od_median": _r(cm.pix_median),
            "pixel_od_p5": _r(cm.pix_p5),
            "pixel_od_p95": _r(cm.pix_p95),
            "share_od_above": _r(cm.share_high),
        }
        if cm.i0:       # radial profile: continuous values only, the study's knee rule applies when reading
            from .measures import REGISTRY, Ctx
            row.update(REGISTRY["radial_rim"].compute(Ctx(gray=gray[sl], i0=cm.i0, pixel_size=px_um), m))
        for k in range(s.i0_fields):
            row[f"i0_field{k + 1}"] = cm.field_means[k] if k < len(cm.field_means) else None
        for k in range(PROFILE_RINGS):
            row[f"profile_r{k + 1}"] = _r(cm.profile[k])
        row.update({
            "dab_od_mean": _r(dab.mean()),
            "dab_iod": _r(dab.sum(), 1),
            "total_od_mean": _r(t.mean()),
            "h_channel_od_mean": _r(h_mean),
            "ring_i0_dev_pct": None if ring_dev is None else round(ring_dev, 2),
            "debris_suspect": bool(s.debris_h > 0 and h_mean >= s.debris_h),
            "threshold_od": thr,
            "od_grey": _r(cm.od),
            "od_dab": _r(od_dab),           # ring I₀; dab_od_mean above uses the image's I₀
            "od_blue": _r(od_blue),         # blue channel alone: least FoxP3, needs no stain vector
        })
        if foxp3:
            row.update({
                "od_foxp3": _r(od_fox),
                "od_rest": _r(od_rest),     # neither stain: large = the vectors do not fit this cell
                "speckle_dab": _r(speckle_dab),
                # Beer–Lambert fails where hardly any light gets through
                "too_dark": bool((od[sl][m].max(axis=-1) > 1.0).mean() > 0.05),
            })
        res.rows.append(row)
    return res
