"""Measurement catalogue (spec 003 §2, contract measure-module.md).

A module measures one object from its mask and the original image; OD is one module among
others. Without a pixel size, lengths and areas come in px and their columns end in _px / _px2.
When the radial profile finds a knee, every other module also measures the trimmed contour
(columns ending in _trim); which version counts is decided when reading (rim.counted_version).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np

NEEDS = ("contour", "original", "i0", "pixel_size")


@dataclass
class Ctx:
    """What a module may use. rgb / gray: crops of the original image (never the contrast view),
    the same shape as the mask; gray is the image the OD is measured on."""
    rgb: np.ndarray | None = None
    gray: np.ndarray | None = None
    i0: float | None = None
    pixel_size: float | None = None          # µm per px

    def have(self) -> set:
        h = {"contour"}
        if self.rgb is not None or self.gray is not None:
            h.add("original")
        if self.i0:
            h.add("i0")
        if self.pixel_size:
            h.add("pixel_size")
        return h


@dataclass(frozen=True)
class Measure:
    key: str
    label: str
    needs: frozenset
    compute: Callable[[Ctx, np.ndarray], dict]


REGISTRY: dict[str, Measure] = {}


def register(key: str, label: str, needs=("contour",)):
    def deco(fn):
        REGISTRY[key] = Measure(key, label, frozenset(needs), fn)
        return fn
    return deco


def length(ctx: Ctx, v: float, name: str) -> dict:
    return {f"{name}_um": v * ctx.pixel_size} if ctx.pixel_size else {f"{name}_px": v}


def area(ctx: Ctx, v: float, name: str) -> dict:
    return {f"{name}_um2": v * ctx.pixel_size ** 2} if ctx.pixel_size else {f"{name}_px2": v}


def missing(enabled, have: set) -> list[str]:
    """Modules that cannot run with what the study has (said before measuring, never raised)."""
    return [k for k in enabled if k in REGISTRY and not REGISTRY[k].needs <= have]


def run(ctx: Ctx, mask: np.ndarray, enabled, rim_settings: dict | None = None) -> dict:
    """All enabled modules on one object. With a knee (rim_settings given), the others again on
    the trimmed contour, as <column>_trim."""
    from . import rim
    ok = [k for k in enabled if k in REGISTRY and k not in missing([k], ctx.have())]
    out: dict = {}
    for k in ok:
        out.update(REGISTRY[k].compute(ctx, mask))
    if "radial_rim" in ok and rim_settings and rim.has_knee(out, rim_settings):
        inner = rim.trim_mask(mask, out["rim_width_um"], ctx.pixel_size)
        if inner.any():
            for k in ok:
                if k != "radial_rim":
                    out.update({f"{c}_trim": v for c, v in REGISTRY[k].compute(ctx, inner).items()})
    return out


from . import shape, intensity, od, rim  # noqa: E402,F401  (registers the catalogue)
