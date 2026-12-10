"""Shape modules: area, perimeter, equivalent diameter and radius, axes, circularity, solidity."""

from __future__ import annotations

import math

import numpy as np
from skimage.measure import perimeter as _perimeter, regionprops

from . import area, length, register


@register("area", "Area")
def _area(ctx, mask):
    return area(ctx, float(mask.sum()), "area")


@register("perimeter", "Perimeter")
def _perim(ctx, mask):
    return length(ctx, float(_perimeter(np.pad(mask, 1))), "perimeter")


@register("diameter_eq", "Diameter (equivalent circle)")
def _diam(ctx, mask):
    return length(ctx, math.sqrt(4 * mask.sum() / math.pi), "diameter_eq")


@register("radius_eq", "Radius (equivalent circle)")
def _radius(ctx, mask):
    return length(ctx, math.sqrt(mask.sum() / math.pi), "radius_eq")


def _props(mask):
    return regionprops(np.pad(mask, 1).astype(np.uint8))[0]


@register("axis_major", "Long axis")
def _major(ctx, mask):
    return length(ctx, float(_props(mask).axis_major_length), "axis_major")


@register("axis_minor", "Short axis")
def _minor(ctx, mask):
    return length(ctx, float(_props(mask).axis_minor_length), "axis_minor")


@register("circularity", "Roundness (4πA/P²)")
def _circ(ctx, mask):
    p = _perimeter(np.pad(mask, 1))
    return {"circularity": float(4 * math.pi * mask.sum() / p ** 2) if p else 0.0}


@register("solidity", "Solidity (area / convex area)")
def _solid(ctx, mask):
    return {"solidity": float(_props(mask).solidity)}
