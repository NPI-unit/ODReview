# Implementation Plan: ODReview als Zellplattform

**Branch**: `001-zellplattform` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/001-zellplattform/spec.md`

## Summary

ODReview wird von einem OD-Messwerkzeug zu einer Plattform umgebaut, auf der Kerne erkannt,
gezählt, klassifiziert, gemessen und im Review bestätigt werden. Den Rahmen (Aussehen,
Einstellungen, Installer, Update, Beta, Lizenz) übernimmt die App aus einer mit ErysReview geteilten
Basis. Im Kern steht eine zweistufige Erkennung: lokal angepasste Kontrastverstärkung, mehrere
Modelle als Vorschlagsgeber (Cellpose `nuclei`, InstanSeg, weitere), ein Prüfmodell als zweite
Stufe; alles gemessen an einem Referenzsatz und aus Review-Entscheidungen nachtrainierbar. Eine
Studie ist intern ab dem ersten Schritt ein Ablauf aus Bausteinen; der sichtbare Ablauf-Editor
im Stil von n8n kommt erst, wenn Erkennung, Review und Export stehen.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: PySide6-Essentials (Oberfläche), numpy, scipy, scikit-image, tifffile,
pandas; Rechenteil auf Abruf: PyTorch, Cellpose 4 (cpsam, cpdino), Cellpose 3 im Nebenordner
(`nuclei`, `cyto3`), InstanSeg; für Training im Rechenteil scikit-learn; cryptography (Lizenz,
Update-Signaturen)

**Storage**: Dateien neben den Bildern: Studie als JSON (mit Ablauf), pro Bild Masken-Cache (npz)
und Review-Datei (JSON); Bericht-Datenbank SQLite wie `erys.db`; Modelle und Erkennungsversionen im
App-Support-Ordner

**Testing**: eigenes Testskript wie bisher (`tests/test_core.py`) und ErysReviews
`tools/run_tests.py`; dazu ein Referenzsatz-Lauf `tools/benchmark.py`

**Target Platform**: macOS 13+ (arm64, x86_64), Windows 10/11

**Project Type**: Desktop-App

**Performance Goals**: Erkennung eines 1920×1200-Bildes unter 15 s auf einem M3 mit 8 GB
(Vorschlagsgeber zusammen gemessen: ~2–6 s je Modell); Review: nächster Kern in unter 100 ms;
Anpassung (Nachtraining) unter 15 min für ~500 Kerne

**Constraints**: offline; 8 GB Arbeitsspeicher müssen reichen (cpdino-vitb nur mit Stapelgröße 1);
Messwerte nur am Original; Updates ohne neue Pakete ersetzen nur den App-Ordner

**Scale/Scope**: Studien mit bis zu ~2000 Bildern und ~100 000 Kernen; mehrere Reviewer pro Studie

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Grundsatz | Wie der Plan ihn erfüllt | Status |
|---|---|---|
| I Erkennung wird gemessen | Referenzsatz mit Anpassungs- und Prüfteil, `tools/benchmark.py` vor jeder Erkennungsänderung; Erkennungsversion trägt ihr Ergebnis | erfüllt |
| II Messwerte unverfälscht | Vorverarbeitung ist ein eigener Baustein, der nur an Erkennung und Anzeige geht; I₀-Felder werden gespeichert statt neu gesetzt (Fix aus Test vom 03.12.) | erfüllt |
| III Mensch entscheidet | Vorschläge haben Status `proposed`, Zählung nur `confirmed`; jede Entscheidung mit Zeit und Herkunft | erfüllt |
| IV Gemeinsame Basis | Basis-Ordner aus eigenem Repo, in beide Apps übernommen; Fachlogik ohne Qt | erfüllt, Umbau ErysReview erst nach 18.5.0 |
| V Lokal und einfach | kein Server; Ablauf als Graph mit Abzweigen (vom Nutzer gewünscht, Mockup freigegeben 07.12.2026); Pakete sind Dateien, kein Server | erfüllt |

Nach Phase 1 erneut geprüft: keine Abweichung.

## Project Structure

### Documentation (this feature)

```text
specs/001-zellplattform/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── node-contract.md
│   └── review-keys.md
└── tasks.md
```

### Source Code (repository root)

```text
nkreview/
├── base/                  # geteilte Basis mit ErysReview (git subtree aus Repo "labbase")
│   ├── theme.py  style.py  icons.py  display_adjust.py
│   ├── settings_store.py  tasks.py  splash.py  whats_new.py
│   ├── license.py  updater.py  update_install.py  update_apply.py  uninstall.py
│   └── engine.py          # Rechenteil (PyTorch, Modelle) auf Abruf
├── pipeline/              # Ablauf: Bausteine, Register, Läufer, Cache
│   ├── graph.py  runner.py  registry.py
│   └── nodes/  import_.py  preprocess.py  detect.py  check.py  measure.py  classify.py  export.py
├── detection/             # Vorverarbeitung, Vorschlagsgeber, Zusammenführung, Prüfmodell
│   ├── contrast.py  proposers.py  merge.py  checker.py  versions.py
├── review/                # Warteschlange, Entscheidungen, Fortschritt (ohne Qt)
│   ├── queue.py  decisions.py
├── adapt/                 # Nachtrainieren (läuft im Rechenteil)
│   ├── dataset.py  finetune.py  train_checker.py  compare.py
├── measure.py  od.py  analysis.py  export.py  study.py  state.py   # bestehend, angepasst
└── qt/
    ├── app.py  view.py  cellpanel.py  studies.py  batch.py         # bestehend
    ├── review_mode.py     # Rayyan-artiger Review
    ├── image_overview.py  # Ganzbild am Ende eines Bildes
    ├── adapt_dialog.py    # Anpassen und Vergleich
    └── pipeline_editor.py # Ablauf-Editor (spät)
tools/
├── benchmark.py  build_release.py  publish_release.py  make_lock.py
tests/
├── test_core.py  test_pipeline.py  test_detection.py  test_review.py  test_migration.py
benchmark/                 # nicht im Repo: Referenzbilder + Annotationen, Pfad in Einstellungen
```

**Structure Decision**: Das Paket heißt weiter `nkreview`, damit bestehende Studien, Caches und
Imports gültig bleiben. Neue Fachteile bekommen eigene Unterpakete ohne Qt; die geteilte Basis
liegt unter `nkreview/base/`, damit Build (Cython) und Update sie wie den Rest behandeln.

## Complexity Tracking

Keine Verstöße gegen die Grundsätze. Abzweige im Ablauf und mehrere Reviewer sind seit
07.12.2026 vorgesehen (US6, US9). Bewusst aufgeschoben: Übereinstimmungsmaße, Training eines
Prüfmodells aus der Oberfläche (FR-027, „Bald verfügbar“).
