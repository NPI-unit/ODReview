"""Radial profile and knee (spec 003 §2a, research R15).

The OD profile runs from the contour inwards in fixed steps (0.5 µm; 1 px without a pixel size).
A knee is where it falls steepest towards the outside, measured against the OD of the centre
(innermost 30 % of the radius), in % per µm. The seam outside the knee must be 1 µm to 40 % of the
radius wide, else there is none. The module stores the continuous values only; whether that is a
knee, and whether it is trimmed, follows the study's settings when reading.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import register
from .od import NEEDS

STEP_UM = 0.5
CENTRE_FRAC = 0.3
# shortcut: only the steepest-point method (B, the default) is built; A/C come with the settings UI
DEFAULTS = {"method": "slope", "threshold_pct_per_um": 30.0, "min_um": 1.0, "max_frac": 0.4, "action": "mark"}


def _dist(mask: np.ndarray) -> np.ndarray:
    """Distance of each pixel centre from the contour line (half a pixel outside the outermost
    pixel centres): 0.5 for the outermost pixels."""
    return ndi.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1] - 0.5


def profile(ctx, mask) -> tuple[np.ndarray, np.ndarray, float, float]:
    """(OD per step from the edge inwards: raw, smoothed; step in px; radius in px)."""
    ps = ctx.pixel_size
    step = STEP_UM / ps if ps else 1.0
    d = _dist(mask)
    od = np.zeros(mask.shape)
    od[mask] = -np.log10(np.clip(ctx.gray[mask].astype(float), 1.0, None) / ctx.i0)
    k = (d[mask] // step).astype(int)
    raw = np.bincount(k, od[mask]) / np.maximum(np.bincount(k), 1)
    v = raw
    if len(v) >= 3:                                         # moving mean over 3 steps
        v = np.convolve(np.pad(v, 1, mode="edge"), np.ones(3) / 3, mode="valid")
    return raw, v, step, float(d.max() + 0.5)


@register("radial_rim", "Radial profile and knee", needs=NEEDS)
def _rim(ctx, mask):
    ps = ctx.pixel_size or 1.0
    raw, v, step, radius = profile(ctx, mask)
    d = _dist(mask)
    out = {"rim_radius_um": radius * ps, "rim_slope_pct_per_um": 0.0, "rim_width_um": 0.0}
    core = ctx.gray[mask & (d >= (1 - CENTRE_FRAC) * radius)]
    if len(v) < 2 or not core.size:         # a speck: no profile to speak of
        return out
    centre_od = -np.log10(max(float(core.mean()), 1.0) / ctx.i0)
    if centre_od <= 0:
        return out
    rise = np.diff(v) / (step * ps) / centre_od * 100      # % of the centre per µm, going inwards
    k = int(np.argmax(rise))
    out["rim_slope_pct_per_um"] = float(rise[k])
    lo = max(k - 1, 0)                     # smoothing spreads the step: place it on the raw profile
    k = lo + int(np.argmax(np.diff(raw)[lo:k + 2]))
    out["rim_width_um"] = float((k + 1) * step * ps)
    return out


def has_knee(r: dict, s: dict, radius_um: float | None = None) -> bool:
    radius_um = radius_um or r.get("rim_radius_um", 0.0)
    w = r.get("rim_width_um", 0.0)
    return bool(r.get("rim_slope_pct_per_um", 0.0) > s["threshold_pct_per_um"]
                and s["min_um"] <= w <= s["max_frac"] * radius_um)


def trim_mask(mask: np.ndarray, width_um: float, pixel_size: float | None) -> np.ndarray:
    """The contour shrunk evenly by the seam's width (shape kept, no circle)."""
    return mask & (_dist(mask) >= width_um / (pixel_size or 1.0))


def counted_version(r: dict, s: dict, decision: str | None) -> str:
    """'whole' or 'trim': a decision in the review wins over the study's action."""
    if not any(c.endswith("_trim") for c in r):
        return "whole"
    if decision in ("keep", "trim"):
        return "whole" if decision == "keep" else "trim"
    return "trim" if s.get("action") == "trim" else "whole"
