"""Detection steps (research R1): enhance, propose and merge, check."""

from __future__ import annotations

from ..registry import NodeType, register


@register
class Preprocess(NodeType):
    """Enhanced grey image for the models and the view; never measured."""
    type = "preprocess"
    preview = True
    inputs = ("image_original",)
    outputs = ("image_display",)
    params_schema = {"denoise": True}

    def run(self, ctx, params):
        from ...detection.contrast import contrast_rgb
        return {"image_display": contrast_rgb(ctx["image_original"], bool(params["denoise"]))}


@register
class Detect(NodeType):
    """Candidates from today's segmentation plus three models on the enhanced image."""
    type = "detect"
    preview = True
    inputs = ("image_original", "image_display", "source", "settings")
    outputs = ("candidates",)
    needs_engine = True

    def run(self, ctx, params):
        from ...detection.detect import candidates
        from ...detection.evaluate import app_labels
        from ...segment import image_pixel_size
        info, img = ctx["source"], ctx["image_original"]
        return {"candidates": candidates(img, image_pixel_size(info.path) or ctx["settings"].cellpose.pixel_size,
                                         ctx["image_display"], dab_labels=app_labels(ctx["settings"], info, img))}


@register
class Check(NodeType):
    """Keeps the likely nuclei (current detector version); today's segmentation always stays."""
    type = "check"
    preview = True
    inputs = ("candidates",)
    outputs = ("nuclei", "confidence")
    params_schema = {"detector": "current"}

    def run(self, ctx, params):
        from ...detection import checker, versions
        from ...detection.detect import keep
        f = versions.current() if params["detector"] == "current" else versions.root() / params["detector"] / "checker.json"
        lab, p = keep(ctx["candidates"], checker.load(f) if f and f.exists() else None)
        return {"nuclei": lab, "confidence": p}
