# Contract: Review-Datei schema 2

Ort wie heute: `<Ordner>/.nk_cache/<stem>_review.json`. Felder: `data-model.md` (ImageRecord).

## Beispiel (gekürzt)
```json
{
  "schema": 2,
  "image_id": {"name": "…_014.tif", "sha256": "9f2c…"},
  "study_version": 3,
  "objects": {
    "7":     {"type": "nucleus", "origin": "model", "found_by": ["nuclei_ft", "instanseg_rgb"], "probability": 0.93, "hidden": false},
    "10003": {"type": "nucleus", "origin": "drawn", "found_by": [], "contour": [[12.0, 40.5], …]}
  },
  "labels": {
    "exists": {"7": {"by": {"R-OWNR": {"value": "nucleus", "at": "…", "changed_from": null}},
                     "final": {"value": "nucleus", "at": "…"}}},
    "ki67":   {"7": {"rule_value": "positive",
                     "by": {"R-OWNR": {"value": "negative"}, "R-7F3K": {"value": "positive"}},
                     "final": null}}
  },
  "image_labels": {"quality": {"by": {"R-7F3K": {"value": "limited"}}, "reason": "unscharf", "final": null}},
  "i0_fields": {}, "i0_auto": {}, "display": null, "notes": {}, "marks": [], "proposals": []
}
```

## Migration schema 1 → 2
- Original nach `.nk_cache/backup-0.11/<datei>` kopieren, nie überschreiben.
- `confirmed` → `labels.exists[id].by[owner] = nucleus`; `discarded` → `not`;
  `decisions[id].value` (Klasse / not_nucleus / unsure) → `exists` bzw. Gruppe des Klassenschemas.
- `manual` → Objekte `origin=drawn` mit `contour`, IDs wie bisher.
- OD-Klassen von heute → Gruppe aus dem Klassenschema mit `rule` auf `od_mean`; das bisherige
  Klassen-Urteil wird `by[owner]`.
- `classification` exclude/maybe/include → `image_labels.quality` unusable/limited/good.
- Mit nur einem Reviewer ist `final` = dessen Urteil.
- Lesen von schema 1 bleibt möglich (Migration beim ersten Speichern), Test mit echten
  0.11-Dateien (`tests/test_migration_v2.py`).
