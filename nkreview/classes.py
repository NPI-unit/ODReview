"""Class schema of a study (FR-010) and the OD rule that proposes a class (FR-011).

A schema is {"name": str, "classes": [{"key", "label", "od_min"}, ...]} in ascending
od_min; od_min None = no lower bound. A nucleus gets the highest class whose bound its
OD reaches (>=). Optional per class: "hotkey", "color" (for the later review UI)."""

from __future__ import annotations

# Placeholder bounds until the negative control sets them (T031).
KI67_BOUNDS = (0.1, 0.2, 0.3)
POS_NEG_BOUND = 0.1


def template(name: str, pos_threshold: float | None = None) -> dict:
    if name == "pos_neg":
        b = pos_threshold if pos_threshold and pos_threshold > 0 else POS_NEG_BOUND
        cl = [("negative", "negative", None), ("positive", "positive", b)]
    elif name == "ki67_4":
        cl = [("negative", "0", None), ("weak", "1+", KI67_BOUNDS[0]),
              ("moderate", "2+", KI67_BOUNDS[1]), ("strong", "3+", KI67_BOUNDS[2])]
    else:
        raise KeyError(f"Unknown class template “{name}”")
    return {"name": name, "classes": [{"key": k, "label": lb, "od_min": m} for k, lb, m in cl]}


def class_keys(schema: dict | None) -> list[str]:
    return [c["key"] for c in (schema or {}).get("classes", [])]


def classify_od(od, schema: dict | None) -> str | None:
    """Class key for an OD; None without schema, OD, or below the lowest bound."""
    if not schema or od is None:
        return None
    hit = None
    for c in schema["classes"]:
        if c.get("od_min") is None or od >= c["od_min"]:
            hit = c["key"]
    return hit


def effective_schema(settings) -> dict | None:
    """The study's schema; without one, pos_threshold > 0 means pos_neg at that threshold."""
    if settings.class_schema:
        return settings.class_schema
    return template("pos_neg", settings.pos_threshold) if settings.pos_threshold > 0 else None
