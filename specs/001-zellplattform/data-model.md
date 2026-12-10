# Data Model: ODReview als Zellplattform

## Study (`<app support>/studien/<name>.json`)

| Feld | Typ | Regeln |
|---|---|---|
| `name` | str | eindeutig in der Studienliste |
| `folders` | list[path] | mindestens einer |
| `name_scheme` | Trenner + Rollen | wie heute (`delimiters`, `roles`) |
| `pipeline` | Pipeline | Pflicht ab Schema-Version 2 |
| `class_scheme` | ClassScheme | Pflicht |
| `groups` | dict | wie heute |
| `schema_version` | int | 1 = ODReview ≤ 0.11 (wird migriert), 2 = neu |

## Pipeline

| Feld | Typ | Regeln |
|---|---|---|
| `template` | str | Name der Vorlage, aus der sie entstand |
| `nodes` | list[Node] | Typen siehe contracts/node-contract.md |
| `edges` | list[[from, to]] | ab Schema-Version 3; fehlt es, gilt die Reihenfolge von `nodes` als Kette (Migration) |

**Node**: `id` (str, eindeutig), `type` (import, objective, preprocess, propose, merge, check,
review, i0, unmix, measure, classify, export), `version` (int), `params` (dict, vom Typ geprüft),
`enabled` (bool), `pos` ([x, y], nur Anzeige).
Validierung: kein Kreis, genau ein `import` ohne Eingang, jede Pflicht-Eingabe verbunden,
`review` vor `measure`-Ausgängen, die exportiert werden.

## Reviewer und Entscheidungen

Study: `reviewers` = list[{`name`, `role`: reviewer | lead}], `review` = {`per_image`: 1 | 2 | all,
`blind`: bool, `assign`: split | all}. Review-Datei: `decisions` je Person
(`decisions_by[name][cid]`), die bisherige Liste `decisions` gilt als die der ersten Person
(Migration). Übereinstimmung: später.

## Package (`*.odrpkg`, Zip)

`manifest.json` (app_version, schema_version, created_at, contents, anonymised), `study.json`,
`reviews/` (wahlweise), `detector/` (wahlweise), `images/` (wahlweise). Import prüft Version und
fragt bei Konflikten.

## Image (abgeleitet aus Dateien, Zustand in `.nk_cache/<stem>_review.json`)

| Feld | Typ | Regeln |
|---|---|---|
| `path` | path | relativ zum Studienordner gespeichert |
| `meta` | dict | Proband, Gruppe, Zeitpunkt, Objektiv, Pixelgröße (aus Name und XMP) |
| `status` | enum | new → computed → in_review → reviewed; `stale`, wenn sich der Ablauf ändert |
| `i0_fields` | list | fest nach erstem Rechnen (research R8) |
| `review_cursor` | int | Position in der Warteschlange |

## Nucleus (Objekt)

| Feld | Typ | Regeln |
|---|---|---|
| `id` | int | stabil innerhalb des Bildes, auch nach Neurechnen (Zuordnung über Überlappung) |
| `contour` | Polygon | geschlossen, Fläche im Bereich des Ablaufs |
| `origin` | enum | `model:<name>`, `drawn`, `merged` |
| `confidence` | float 0–1 | aus Prüfmodell; fehlt bei `drawn` |
| `detector_version` | str | Erkennungsversion |
| `measures` | dict | OD (grau, DAB), Fläche, Pixel-OD-Statistik, Profil |
| `class_proposed` | str? | aus Klassifizierungs-Baustein |
| `decision` | Decision? | |

**Decision**: `value` (Klasse aus Schema, `not_nucleus`, `unsure`), `by` (Person), `at` (Zeit),
`changed_from` (vorheriger Wert). Zustände eines Kerns: proposed → confirmed | rejected | unsure;
jeder Zustand rückgängig machbar. Nur `confirmed` zählt (FR-012).

## ClassScheme

`name`, `classes`: list of {`key` (str), `label`, `hotkey` (1–9), `color` (Token-Name),
`rule` (optional, z. B. `od_gray >= 0.03`)}. Vorlagen: `pos_neg`, `ki67_4` (0/1+/2+/3+).

## DetectorVersion (`<app support>/detectors/<id>/`)

`id`, `created`, `base` (Vorgänger), `preprocess` (Parameter), `proposers` (Modelle + Gewichte-
Prüfsummen), `checker` (Datei + Merkmalsliste), `trained_on` (Studie, Bilder, Kernzahl),
`benchmark` (Ergebnis auf dem Prüfteil: gefunden dunkel/blass, falsch, mittlere IoU).

## BenchmarkSet (außerhalb des Repos)

`images` mit `split` (adapt | test), `annotations` (alle Kerne als Konturen, Klasse dunkel/blass),
`annotated_by`, `date`. Der Prüfteil darf nicht in `trained_on` einer DetectorVersion vorkommen.
