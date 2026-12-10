"""OD modules: the same numbers as measure.measure_cell (constitution II: values unchanged).

od_mean is today's "od" (OD of the mean grey value); od_pixel_mean the mean of the pixel ODs;
od_sum the integrated OD (pixel ODs summed, times the pixel area when the pixel size is known).
"""

from __future__ import annotations

import numpy as np

from . import area, register

NEEDS = ("contour", "original", "i0")


def pixel_od(ctx, mask) -> np.ndarray:
    return -np.log10(np.clip(ctx.gray[mask].astype(float), 1.0, None) / ctx.i0)


@register("od_mean", "OD (mean)", needs=NEEDS)
def _od_mean(ctx, mask):
    g = ctx.gray[mask].astype(float)
    return {"od_mean": float(-np.log10(g.mean() / ctx.i0)), "od_pixel_mean": float(pixel_od(ctx, mask).mean())}


@register("od_sum", "OD (integrated)", needs=NEEDS)
def _od_sum(ctx, mask):
    return area(ctx, float(pixel_od(ctx, mask).sum()), "od_sum")
