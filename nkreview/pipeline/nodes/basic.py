"""The steps ODReview has today, as nodes: import, measure, export."""

from __future__ import annotations

from ..registry import NodeType, register


@register
class Import(NodeType):
    type = "import"
    inputs = ("source",)
    outputs = ("image_original", "meta")

    def run(self, ctx, params):
        from ...state import load_image
        info = ctx["source"]
        return {"image_original": load_image(info.path), "meta": dict(info.meta)}


@register
class Measure(NodeType):
    """OD per nucleus on the original image, as analyze() does. Nuclei, size limits, edge
    margin and I₀ fields from earlier steps if they made them, else the study settings."""
    type = "measure"
    preview = True
    inputs = ("image_original", "source", "settings", "review")
    optional = ("nuclei", "size_limits", "review_config", "i0")
    outputs = ("measures",)

    def run(self, ctx, params):
        from dataclasses import replace
        from ...analysis import analyze
        from .steps import i0_settings
        info, s = ctx["source"], i0_settings(ctx["settings"], ctx)
        rc = ctx.get("review_config") or {}
        if rc.get("edge_margin", -1) >= 0:
            s = replace(s, edge_margin=rc["edge_margin"])
        res = analyze(info.folder, info.path, ctx["image_original"], s, ctx["review"],
                      ctx.get("nuclei"), ctx.get("size_limits"))
        return {"measures": res}


@register
class Export(NodeType):
    """Rows of one image for the study table: kept cells, with the file's meta."""
    type = "export"
    preview = True
    inputs = ("measures", "meta")
    outputs = ("table",)

    def run(self, ctx, params):
        from ...analysis import STATUS_KEPT
        rows = [r for r in ctx["measures"].rows if r["status"] == STATUS_KEPT]
        return {"table": [{**ctx["meta"], **r} for r in rows]}
