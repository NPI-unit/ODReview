"""The steps of the detection and review as single nodes (T054): objective, one propose per
model, merge, review, I₀. With their defaults they give what the app gives today."""

from __future__ import annotations

import copy
from dataclasses import dataclass, replace

import numpy as np

from ..registry import NodeType, register


@dataclass
class Proposal:
    model: str
    labels: np.ndarray


@dataclass
class I0Plan:
    overrides: dict             # Settings fields for I₀ (empty = the study's)
    fields: list                # [[x, y], …] centres placed on the image, for the preview
    size: int


def i0_settings(settings, ctx):
    """The study settings with an I₀ step's choices, if one ran upstream."""
    plan = ctx.get("i0")
    return replace(settings, **plan.overrides) if plan is not None and plan.overrides else settings


@register
class Objective(NodeType):
    """Kept nucleus size for the image's objective (Ø in µm per objective, from the study)."""
    type = "objective"
    inputs = ("source", "settings")
    outputs = ("size_limits",)

    def run(self, ctx, params):
        from ...analysis import area_limits
        return {"size_limits": area_limits(ctx["settings"], ctx["source"].path)}


# = detection.proposers.NAMES, plus nuclei_ft (not in NAMES: that fixes the checker's features)
MODELS = ("dab", "nuclei_ft", "instanseg_rgb", "nuclei", "instanseg")


@register
class Propose(NodeType):
    """Candidate nuclei from one model. dab: the study's segmentation on the original;
    instanseg_rgb: InstanSeg on the original; nuclei: Cellpose 3 nuclei and instanseg:
    InstanSeg, both on the enhanced image; nuclei_ft: fine-tuned Cellpose 3 on its own wide
    contrast of the original."""
    type = "propose"
    preview = True
    needs_engine = True
    inputs = ("image_original", "source", "settings")
    optional = ("image_display", "size_limits")
    outputs = ("proposals",)
    params_schema = {"model": "instanseg"}

    def run(self, ctx, params):
        from ...detection import proposers
        from ...detection.contrast import contrast_rgb
        from ...detection.evaluate import app_labels
        from ...segment import image_pixel_size
        m, info, img = params["model"], ctx["source"], ctx["image_original"]
        if m not in MODELS:
            raise ValueError(f"Unknown model “{m}” (one of {', '.join(MODELS)}).")
        if m == "dab":
            return {"proposals": Proposal(m, app_labels(ctx["settings"], info, img))}
        if m == "nuclei_ft":
            return {"proposals": Proposal(m, np.asarray(proposers.nuclei_ft(img), np.int32))}
        px = image_pixel_size(info.path) or ctx["settings"].cellpose.pixel_size
        disp = ctx.get("image_display")
        if disp is None:
            disp = contrast_rgb(img)
        fn = {"instanseg_rgb": lambda: proposers.instanseg_original(disp, px, img),
              "nuclei": lambda: proposers.nuclei_cp3(disp, px),
              "instanseg": lambda: proposers.instanseg(disp, px)}[m]
        return {"proposals": Proposal(m, np.asarray(fn(), np.int32))}


@register
class Merge(NodeType):
    """Joins all proposals into one set of candidates; where models agree the more trusted
    model draws the contour (dab, nuclei_ft, instanseg_rgb, nuclei, instanseg)."""
    type = "merge"
    inputs = ("proposals", "image_original", "source", "settings")
    optional = ("image_display",)
    outputs = ("candidates",)

    def run(self, ctx, params):
        from ...detection import checker
        from ...detection.contrast import contrast_rgb, flatten
        from ...detection.detect import Candidates
        from ...detection.merge import merge
        from ...segment import image_pixel_size
        props = [v for _, v in ctx.all("proposals")]
        rank = {m: k for k, m in enumerate(MODELS)}
        props.sort(key=lambda p: rank.get(p.model, len(rank)))       # stable: run order breaks ties
        named: dict = {}
        for p in props:
            k, j = p.model, 2
            while k in named:
                k = f"{p.model}_{j}"; j += 1
            named[k] = p.labels
        lab, src = merge(named)
        img = ctx["image_original"]
        disp = ctx.get("image_display")
        if disp is None:
            disp = contrast_rgb(img)
        px = image_pixel_size(ctx["source"].path) or ctx["settings"].cellpose.pixel_size
        return {"candidates": Candidates(lab, src, checker.features(lab, src, disp[..., 0], flatten(img), px))}


@register
class Review(NodeType):
    """How the review goes: rounds (round 2 can be left out), and nuclei this close to the
    image edge (px) are left out of review and counts."""
    type = "review"
    outputs = ("review_config",)
    params_schema = {"rounds": 3, "edge_margin": -1}       # -1: the study's setting

    def run(self, ctx, params):
        return {"review_config": {"rounds": max(2, min(3, int(params["rounds"]))),
                                  "edge_margin": int(params["edge_margin"])}}


@register
class I0(NodeType):
    """Background fields for I₀: per cell (ring around it) or per image, as set below. The
    preview places the fields on the sample image."""
    type = "i0"
    preview = True
    inputs = ("image_original", "source", "settings", "review")
    optional = ("nuclei", "size_limits")
    outputs = ("i0",)
    params_schema = {"scope": "", "fields": -1, "field_size": -1, "ring_inner": -1, "ring_outer": -1}

    def run(self, ctx, params):
        from ...analysis import analyze
        names = {"scope": "i0_scope", "fields": "i0_fields", "field_size": "i0_field_size",
                 "ring_inner": "i0_ring_inner", "ring_outer": "i0_ring_outer"}
        over = {names[k]: v for k, v in params.items() if k in names and v not in ("", -1, None)}
        s = replace(ctx["settings"], **over)
        info = ctx["source"]
        rv = copy.deepcopy(ctx["review"])      # analyze pins fields into the review: not this one
        res = analyze(info.folder, info.path, ctx["image_original"], s, rv, ctx.get("nuclei"), ctx.get("size_limits"))
        pts = res.image_fields if res.image_fields is not None else [p for c in res.cells.values() for p in c.fields]
        return {"i0": I0Plan(over, [list(p) for p in pts], s.i0_field_size)}
