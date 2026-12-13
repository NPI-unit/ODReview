"""Label groups of a study and the rule that proposes a class from a measure (spec 003,
data-model.md LabelGroup). No Qt.

A group: {key, label, applies_to: object | image, classes: [{key, label, hotkey?, color?}],
rule?: {measure, bounds: [{class, min}]}, reasons?: [str], excludes?: class key}.
Bounds ascend; an object gets the highest class whose `min` its value reaches (min None = no
lower bound), exactly as the 0.11 OD classes (classes.classify_od).
"""

from __future__ import annotations

QUALITY = {"key": "quality", "label": "Image quality", "applies_to": "image",
           "classes": [{"key": "good", "label": "Good", "hotkey": "1"},
                       {"key": "limited", "label": "Limited", "hotkey": "2"},
                       {"key": "unusable", "label": "Unusable", "hotkey": "3"}],
           "reasons": ["Blurred", "Artefact", "Staining", "Cut edge", "Other"],
           "excludes": "unusable"}


def from_schema(schema: dict | None, measure: str = "od_mean") -> dict | None:
    """The 0.11 class scheme ({name, classes: [{key, label, od_min}]}) as a label group."""
    if not schema or not schema.get("classes"):
        return None
    cls = [{k: c[k] for k in ("key", "label", "hotkey", "color") if c.get(k) is not None}
           for c in schema["classes"]]
    return {"key": "class", "label": schema.get("name") or "Class", "applies_to": "object",
            "classes": cls,
            "rule": {"measure": measure, "bounds": [{"class": c["key"], "min": c.get("od_min")}
                                                    for c in schema["classes"]]}}


def groups(study) -> list[dict]:
    """The study's label groups; an old study gets one from its class scheme, plus image quality."""
    from .classes import effective_schema
    out = list(study.label_groups) or [g for g in [from_schema(effective_schema(study.settings))] if g]
    if study.image_quality and not any(g["key"] == QUALITY["key"] for g in out):
        out.append(QUALITY)
    return out


# Columns the analysis puts on every row (not a measure module): a rule may use them directly.
ROW_MEASURES = {"od_foxp3": "FoxP3 OD", "od_dab": "DAB OD"}


def rule_inputs(row: dict, values: dict) -> dict:
    """What a rule reads for one object: the module measures, plus the row's OD columns."""
    return {"od_mean": row.get("od"), **{k: row.get(k) for k in ROW_MEASURES}, **values}


def rule_value(group: dict, values: dict) -> str | None:
    """Class the rule proposes for an object's measures (column → value); None without a rule,
    without the measure, or below the lowest bound."""
    rule = group.get("rule")
    if not rule:
        return None
    v = values.get(rule["measure"])
    if v is None:
        return None
    hit = None
    for b in rule["bounds"]:
        if b.get("min") is None or v >= b["min"]:
            hit = b["class"]
    return hit


def validate(group: dict, enabled: list[str]) -> list[str]:
    """Problems with a group, in plain words (empty = fine)."""
    out = []
    if len(group.get("classes") or []) < 2:
        out.append(f"“{group.get('label')}” needs at least two classes")
    keys = {c["key"] for c in group.get("classes") or []}
    rule = group.get("rule")
    if rule:
        from .measures import REGISTRY
        # a module's columns start with its key (area → area_um2, od_mean → od_mean)
        owner = next((k for k in REGISTRY if rule["measure"].startswith(k)), None)
        if rule["measure"] not in ROW_MEASURES and (owner is None or owner not in enabled):
            out.append(f"the rule of “{group.get('label')}” needs the measure {rule['measure']}")
        mins = [b["min"] for b in rule["bounds"] if b.get("min") is not None]
        if mins != sorted(mins):
            out.append(f"the bounds of “{group.get('label')}” must ascend")
        if any(b["class"] not in keys for b in rule["bounds"]):
            out.append(f"the rule of “{group.get('label')}” names a class it does not have")
    if group.get("excludes") and group["excludes"] not in keys:
        out.append(f"“{group.get('label')}” hides images by a class it does not have")
    return out

