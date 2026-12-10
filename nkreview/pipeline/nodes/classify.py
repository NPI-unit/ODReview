"""Class per nucleus from its OD (FR-010/011): the proposal, not the reviewer's decision."""

from __future__ import annotations

from ..registry import NodeType, register


@register
class Classify(NodeType):
    type = "classify"
    preview = True
    inputs = ("measures", "settings")
    outputs = ("classes",)
    params_schema = {"schema": ""}      # "" = the study's schema, else a template: pos_neg, ki67_4

    def run(self, ctx, params):
        from ...classes import classify_od, effective_schema, template
        s = ctx["settings"]
        name = params.get("schema", "")
        schema = template(name, s.pos_threshold) if name else effective_schema(s)
        return {"classes": {r["cell"]: classify_od(r["od"], schema) for r in ctx["measures"].rows}}
