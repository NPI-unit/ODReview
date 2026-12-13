"""Measurement catalogue (spec 003, US2): each module on known shapes; OD as today."""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nkreview import measures as M


def disk(r, size=None, cx=None, cy=None):
    size = size or 2 * r + 9
    cx = size // 2 if cx is None else cx
    cy = size // 2 if cy is None else cy
    y, x = np.mgrid[:size, :size]
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def ellipse(a, b):
    y, x = np.mgrid[-b - 4:b + 5, -a - 4:a + 5]
    return (x / a) ** 2 + (y / b) ** 2 <= 1


def close(v, want, rel=0.05):
    assert abs(v - want) <= rel * abs(want), (v, want)


def test_shape_circle_px_and_um():
    m = disk(10)
    px = M.run(M.Ctx(), m, ["area", "perimeter", "diameter_eq", "radius_eq", "circularity"])
    close(px["area_px2"], math.pi * 100)
    close(px["perimeter_px"], 2 * math.pi * 10, 0.08)
    close(px["diameter_eq_px"], 20, 0.03)
    close(px["radius_eq_px"], 10, 0.03)
    assert 0.85 < px["circularity"] <= 1.05
    um = M.run(M.Ctx(pixel_size=0.5), m, ["area", "diameter_eq"])
    close(um["area_um2"], math.pi * 100 * 0.25)
    close(um["diameter_eq_um"], 10, 0.03)
    assert "area_px2" not in um, "with a pixel size only µm columns"


def test_shape_ellipse_axes_solidity():
    r = M.run(M.Ctx(), ellipse(20, 10), ["axis_major", "axis_minor", "solidity"])
    close(r["axis_major_px"], 40, 0.05)
    close(r["axis_minor_px"], 20, 0.08)
    assert r["solidity"] > 0.93          # convex hull on the pixel grid


def test_intensity_per_channel():
    m = disk(6)
    rgb = np.zeros(m.shape + (3,), np.uint8); rgb[m] = (200, 100, 50); rgb[~m] = 255
    r = M.run(M.Ctx(rgb=rgb), m, ["intensity"])
    assert (r["intensity_r"], r["intensity_g"], r["intensity_b"]) == (200, 100, 50)


def test_od_equals_today():
    from nkreview.measure import measure_cell
    from nkreview.state import Settings
    rng = np.random.default_rng(3)
    m = disk(8, size=40)
    gray = np.full(m.shape, 230.0); gray[m] = rng.uniform(60, 160, m.sum()).round()
    labels = m.astype(np.int32)
    sl = (slice(0, 40), slice(0, 40))
    cm = measure_cell(gray, labels, 1, sl, ~m, Settings(), "k", image_fields=[[2, 2]])
    r = M.run(M.Ctx(gray=gray, i0=cm.i0), m, ["od_mean", "od_sum"])
    close(r["od_mean"], cm.od, 1e-9)
    close(r["od_pixel_mean"], cm.pix_mean, 1e-6)
    close(r["od_sum_px2"], cm.pix_mean * m.sum(), 1e-6)


def test_missing_needs():
    assert M.missing(["area", "od_mean", "intensity"], {"contour"}) == ["od_mean", "intensity"]
    assert M.missing(["area"], {"contour"}) == []


def test_same_input_same_result():
    m = disk(9)
    a = M.run(M.Ctx(pixel_size=0.3), m, list(M.REGISTRY))
    b = M.run(M.Ctx(pixel_size=0.3), m, list(M.REGISTRY))
    assert a == b


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
