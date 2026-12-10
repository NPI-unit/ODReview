# Data Model: Universelles Zell-Tool (Phase 1)

Ergänzt `specs/001-zellplattform/data-model.md`. Formate im Detail: `contracts/`.

## Study (`<app support>/studien/<name>.json` + `<name>.sig`)

| Feld | Typ | Regeln |
|---|---|---|
| `name` | str | |
| `version` | int | +1 bei jeder Änderung der Studien-Einstellungen durch den Besitzer |
| `owner` | {name, key_id, public_key} | Besitzer; nur er ändert Einstellungen (Spec 6) |
| `object_type` | str | „nucleus“ (heute einziger Wert); eigener Name erlaubt |
| `pipeline` | Graph | wie 001; Stationen sind eine Sicht darauf (research R10) |
| `models` | list[{name, version, enabled}] | Rangfolge = Reihenfolge |
| `rounds` | {n: 1–3, agree_min: int ≥ 1} | Runden nach Übereinstimmung |
| `probability` | {detector: id/null, hide_below: float, learn_after: int} | Prüfmodell bewertend |
| `label_groups` | list[LabelGroup] | ≥ 0; Standard eine Gruppe |
| `image_quality` | bool | Gruppe „Bildqualität“ an |
| `blind` | bool | Regelwert und Messwerte beim Labeln verdeckt |
| `measures` | list[str] | eingeschaltete Messbausteine (Keys) |
| `rim` | {method: slope / drop / drop_width, threshold_pct_per_um: 30, min_um: 1, max_frac: 0.4, action: mark / trim / review} | Radialprofil und Knick |
| `i0`, `stain` | wie heute | nur nötig, wenn ein Baustein sie braucht |
| `roles` | wie heute | Dateinamen-Rollen; `proband` für die Bilder-Leiste |
| `reviewers` | list[Reviewer] | |

Validierung: jede Regel verweist auf einen eingeschalteten Baustein; jeder eingeschaltete Baustein
hat seine `needs` erfüllt (sonst schaltet die Kette sie ein, research R11).

## LabelGroup

| Feld | Typ | Regeln |
|---|---|---|
| `key`, `label` | str | `key` eindeutig in der Studie |
| `applies_to` | „object“ / „image“ | Bildqualität = image |
| `classes` | list[{key, label, hotkey?, color?}] | ≥ 2 |
| `rule` | {measure, bounds: [{class, min}]}? | optional; aufsteigend; höchste erreichte Klasse |
| `reasons` | list[str]? | nur Bildqualität: Gründe zur Auswahl |
| `excludes` | class key? | Bildqualität: „unusable“ blendet das Bild aus |

## Reviewer

`{key_id: "R-7F3K", name, role: owner | reviewer, issued_at, signature}`. Der Besitzer ist auch
Reviewer (eigene Urteile). Migration: heutige Entscheidungen gehören dem Besitzer.

## ImageRecord (Review-Datei `schema: 2`)

| Feld | Typ | Regeln |
|---|---|---|
| `schema` | 2 | |
| `image_id` | {name, sha256} | research R13 |
| `study_version` | int | mit welcher Studienversion bearbeitet |
| `objects` | dict[id → Object] | |
| `labels` | dict[group → dict[id → LabelEntry]] | für Gruppen mit `applies_to=object` und für `exists` |
| `image_labels` | dict[group → LabelEntry] | Bildqualität u. a. |
| `i0_fields`, `i0_auto`, `display`, `notes`, `marks`, `note` | wie schema 1 | unverändert übernommen |
| `proposals` | wie schema 1 | Kandidaten, bis sie Objekte werden |

## Object

| Feld | Typ | Regeln |
|---|---|---|
| `id` | int | stabil pro Bild (research R2) |
| `type` | str | = Studie.object_type |
| `parent` | id? | „gehört zu“; heute immer leer |
| `origin` | „model“ / „drawn“ / „candidate“ | |
| `found_by` | list[model name] | leer bei gezeichneten |
| `probability` | float? | Kern-Wahrscheinlichkeit; fehlt ohne Prüfmodell |
| `hidden` | bool | unter `hide_below`, sichtbar ausgeblendet (R7) |
| `contour` | Polygon? | nur gezeichnete/Kandidaten; Modellkonturen bleiben im Masken-Cache |
| `rim` | {slope_pct_per_um, width_um}? | stetige Werte des Profils; „markiert“ ergibt sich erst mit der Schwelle der Studie |
| `contour_choice` | „keep“ / „trim“ / null | Entscheidung im Review; null = Einstellung der Studie gilt |

Regel „Rohdaten bleiben vollständig“ (Spec 9a): `probability`, Knick-Steilheit und Saumbreite
werden als stetige Werte im Masken-Cache bzw. der Review-Datei gehalten, Schwellen nur beim Lesen
angewendet; `hidden` ist eine Ableitung, kein Verwerfen.

Messwerte werden nicht gespeichert, sondern aus Kontur und Original berechnet (gleiches Ergebnis
bei gleicher Eingabe, Grundsatz II); der Export rechnet sie.

## LabelEntry

| Feld | Typ | Regeln |
|---|---|---|
| `rule_value` | class key? | aus der Regel; fehlt ohne Regel |
| `by` | dict[key_id → Judgement] | ein Urteil pro Reviewer |
| `final` | Judgement? | Endergebnis: einziges Urteil, Einigkeit oder Konfliktrunde |
| `reason`, `note` | str? | Bildqualität |

**Judgement**: `{value, at, changed_from}`; `value` ist Klasse, bei `exists`: nucleus / not /
unsure.

**Zustände eines Objekts (Gruppe `exists`):** offen → entschieden (pro Reviewer) → final (einig
oder Konfliktrunde) ; jederzeit rückgängig. Nur `final == nucleus` zählt. Ein Objekt ist
**strittig**, wenn zwei Reviewer verschiedene Werte haben.

**Bild ausgeblendet**, wenn `image_labels.quality.final == excludes` (oder bei nur einem Reviewer
dessen Urteil). Ausgeblendete Bilder zählen nicht und nicht bei „nächstes offenes Bild“.

## MeasureModule (Code, nicht Datei)

`key`, `label`, `unit_px`, `unit_um`, `needs ⊆ {contour, original, i0, stain, pixel_size}`,
`columns`, `compute(ctx, mask) -> dict[column → float]`. Siehe `contracts/measure-module.md`.

## Package (`*.odrpkg`)

Wie 001, ergänzt: `study.json` + `study.sig`, `review_key.json` (für wen), `cache/` (Konturen,
Kontrast, Kandidaten), `reviews/` (Rückweg: nur Urteile des Reviewers), `images/` optional,
`manifest.json` mit Bild-IDs. Siehe `contracts/package.md`.

## LocalSettings (`app.json`)

Sprache, Theme, Konturfarben, Panels, Tastenkürzel, `sidebar` {group_by: [Rolle, Rolle?],
filter: all | open | conflicts, visible, collapsed}, `image_dirs` {studie: [Pfade]},
`model_dirs`.
