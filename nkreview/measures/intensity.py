"""Brightness of the original image inside the object, per channel (0–255, no I₀ needed)."""

from __future__ import annotations

from . import register


@register("intensity", "Brightness per channel", needs=("contour", "original"))
def _intensity(ctx, mask):
    if ctx.rgb is None:                       # only a grey image: one channel
        return {"intensity_gray": float(ctx.gray[mask].mean())}
    px = ctx.rgb[..., :3][mask].astype(float)
    return {f"intensity_{c}": float(px[:, k].mean()) for k, c in enumerate("rgb")}
