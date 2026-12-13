"""Radial profile and knee (spec 003 §2a, research R15)."""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nkreview import measures as M
from nkreview.measures import rim

PS = 0.25           # µm per px: 0.5 µm steps = 2 px
I0 = 240.0


def nucleus(r_out, r_in, soft=False):
    """Dark core of radius r_in, pale background seam out to r_out (px)."""
    size = 2 * r_out + 9
    y, x = np.mgrid[:size, :size]
    d = np.hypot(x - size // 2, y - size // 2)
    mask = d <= r_out
    if soft:                                   # OD falls evenly from the centre to the edge
        gray = 60 + (200 - 60) * np.clip(d / r_out, 0, 1)
    else:
        gray = np.where(d <= r_in, 60.0, 225.0)
    return mask, gray


def ctx(gray):
    return M.Ctx(gray=gray, i0=I0, pixel_size=PS)


def test_seam_2um_found_and_trimmed():
    mask, gray = nucleus(20, 12)               # seam 8 px = 2 µm, radius 5 µm (40 %)
    r = M.run(ctx(gray), mask, ["radial_rim"])
    assert abs(r["rim_width_um"] - 2.0) <= 0.5, r
    assert r["rim_slope_pct_per_um"] > 30
    assert rim.has_knee(r, rim.DEFAULTS, radius_um=5.0)
    inner = rim.trim_mask(mask, r["rim_width_um"], PS)
    want = np.pi * 12 ** 2
    assert abs(inner.sum() - want) / want < 0.12, (inner.sum(), want)


def test_soft_edge_no_knee():
    mask, gray = nucleus(20, 20, soft=True)
    r = M.run(ctx(gray), mask, ["radial_rim"])
    assert not rim.has_knee(r, rim.DEFAULTS, radius_um=5.0), r


def test_wide_seam_beyond_guard_no_knee():
    mask, gray = nucleus(20, 6)                # seam 14 px = 3.5 µm = 70 % of the radius
    r = M.run(ctx(gray), mask, ["radial_rim"])
    assert not rim.has_knee(r, rim.DEFAULTS, radius_um=5.0), r


def test_trim_switches_counted_version_decision_wins():
    mask, gray = nucleus(20, 12)
    whole = M.run(ctx(gray), mask, ["area", "od_mean", "radial_rim"], rim_settings=rim.DEFAULTS)
    assert "area_um2_trim" in whole and whole["area_um2_trim"] < whole["area_um2"]
    assert whole["od_mean_trim"] > whole["od_mean"], "the pale seam lowered the whole contour's OD"
    s_mark = {**rim.DEFAULTS, "action": "mark"}
    s_trim = {**rim.DEFAULTS, "action": "trim"}
    assert rim.counted_version(whole, s_mark, None) == "whole"
    assert rim.counted_version(whole, s_trim, None) == "trim"
    assert rim.counted_version(whole, s_trim, "keep") == "whole", "a decision in the review wins"
    assert rim.counted_version(whole, s_mark, "trim") == "trim"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
