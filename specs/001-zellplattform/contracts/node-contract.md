# Contract: Pipeline-Schritt (Knoten)

Jeder Schritt ist eine Klasse in `nkreview/pipeline/nodes/`, im Register unter seinem `type`
eingetragen. Ohne Qt, ohne Zugriff auf andere Schritte. Der Ablauf ist ein Graph ohne Kreise
(`Pipeline.nodes` + `Pipeline.edges`, Schema 3); er dient nur dem Einrichten, verarbeitet wird im
Review-Fenster (US6, Mockup 07.12.2026).

```python
class NodeType:
    type: str                 # "propose"
    version: int              # erhöhen, wenn sich das Ergebnis bei gleichen Parametern ändert
    inputs: tuple[str, ...]   # Pflicht-Namen aus dem Kontext, z. B. ("image_display",)
    optional: tuple[str, ...] # gelesen, wenn vorhanden
    outputs: tuple[str, ...]  # z. B. ("proposals",)
    params_schema: dict       # Name -> Standard
    needs_engine: bool        # braucht PyTorch (Rechenteil)
    preview: bool             # True: kostet Zeit, Knopf „Preview on sample image“;
                              # False: schnell, aktualisiert sich sofort, kein Knopf

    def run(self, ctx: Context, params: dict) -> dict: ...
```

## Regeln

1. `run` liest nur `inputs`/`optional` aus `ctx`, gibt genau `outputs` zurück, schreibt keine Dateien.
2. Ein Schritt sieht nur, was seine Vorgänger (alle Schritte, von denen ein Weg zu ihm führt) und
   der Läufer (`source`, `settings`, `review`) liefern. Geschwister-Zweige sind unsichtbar.
3. Liefern mehrere Vorgänger denselben Namen (parallele Zweige, z. B. drei `propose`), gibt
   `ctx[name]` den zuletzt gelaufenen und `ctx.all(name)` alle als Liste `[(step_id, value)]`
   in Laufreihenfolge. `merge` liest `ctx.all("proposals")`.
4. Ergebnis hängt nur von Eingaben, `params` und `version` ab. Der Cache-Schlüssel eines Schritts
   ist der Hash aus den Schlüsseln seiner Vorgänger, `type`, `version` und `params`. Ein Schritt,
   der `review` liest, und alles danach wird nie zwischengespeichert.
5. `needs_engine = True`: der Läufer prüft vorher, ob der Rechenteil installiert ist.
6. `preprocess` gibt `image_display` (für Modelle und Anzeige) aus; `measure` liest immer
   `image_original` (Grundsatz II). Ein Ablauf, in dem `measure` `image_display` liest, wird
   abgelehnt.
7. Fortschritt über `ctx.progress(fraction, text)`; Abbruch über `ctx.cancelled()`.
8. Vorschau: `run(pipe, ctx, cache, key, upto=step_id)` rechnet nur diesen Schritt und seine
   Vorgänger, für ein Bild; fertige Vorgänger kommen aus dem Cache.

## Prüfung (`Pipeline.validate`)

Kein Kreis; ids eindeutig; genau ein aktiver `import` ohne Vorgänger; jede Pflicht-Eingabe kommt
von einem Vorgänger oder vom Läufer; `measure` nie nach `classify`, `review` nie nach `export`
auf demselben Weg. Ausgeschaltete Schritte reichen ihre Eingaben durch.

## Schritte

| type | Eingaben | Ausgaben | preview | Stand |
|---|---|---|---|---|
| `import` | source | image_original, meta | – | da |
| `objective` | source, settings | size_limits | – | da |
| `preprocess` (Contrast) | image_original | image_display | ja | da |
| `propose` (param `model`: dab, instanseg, nuclei, cyto3 …) | image_original, image_display? | proposals (Modell + Label-Bild) | ja | da |
| `merge` | proposals (alle), image_original | candidates | – | da |
| `detect` | image_original, image_display | candidates | ja | alt, nur für bestehende Studien |
| `check` | candidates | nuclei, confidence | ja | da |
| `review` (Runden, Randabstand, was zählt) | – | review_config | – | da (App liest Runden ab T057) |
| `i0` (pro Bild / Ring pro Zelle) | image_original, review, nuclei?, size_limits? | i0 (Einstellungen + Felder) | ja | da |
| `unmix` (Farbvektoren) | image_original | channels | ja | neu (T059) |
| `measure` | image_original, review, nuclei?, size_limits?, review_config?, i0? | measures | ja | da |
| `classify` | measures | classes | ja | geplant (T029) |
| `export` | measures, meta | table | ja | da |

## Kontext-Namen

| Name | Inhalt | erzeugt von |
|---|---|---|
| `image_original` | Rohbild, uint8/uint16 RGB | import |
| `meta` | Proband, Gruppe, Zeitpunkt, Objektiv, µm/px | import |
| `size_limits` | min/max Kernfläche in px für dieses Bild | objective |
| `image_display` | verstärktes Graubild | preprocess |
| `proposals` | Label-Bild eines Modells | propose |
| `candidates` | Label-Bild + je Objekt Herkunft | merge, detect |
| `nuclei`, `confidence` | Label-Bild + Vertrauen je Objekt | check |
| `review_config` | Runden, Randabstand, was zählt | review |
| `i0` | I₀ je Kern oder Bild | i0 |
| `channels` | OD je Farbkanal | unmix |
| `measures` | Tabelle je Kern | measure |
| `classes` | vorgeschlagene Klasse je Kern | classify |
| `table` | Zeilen für den Export | export |

## Vorlagen

- `od_today`: import → measure → export
- `two_stage`: import → objective → preprocess → propose ×4 (parallel) → merge → check → review
  → i0 → measure → export
- `treg_foxp3` (T060): import → objective → propose → merge → check → review(1 Runde) → i0(Ring)
  → unmix → measure → export
