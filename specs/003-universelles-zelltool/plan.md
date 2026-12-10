# Implementation Plan: Universelles Zell-Tool

**Branch**: `odreview-0.11` (kein eigener Branch angelegt; spec-kit nennt `003-universelles-zelltool`)
| **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/003-universelles-zelltool/spec.md`

## Summary

ODReview wird vom OD-Werkzeug zu einem allgemeinen Zell-Tool. Kern des Umbaus ist ein neues
Datenmodell pro Bild: Objekte mit Typ und „gehört zu“, Label-Gruppen mit getrenntem Regelwert und
Urteil pro Reviewer, Bildqualität als Label am Bild, Messgrößen aus einem Katalog von Bausteinen.
Darauf setzen auf: die Erkennung führt beliebig viele Modelle nach Rangfolge zusammen und merkt
sich, wer was gefunden hat; die Review-Runden richten sich nach Übereinstimmung; das Prüfmodell
bewertet nur noch. Die Oberfläche bekommt einen Ablauf als feste Kette mit Stationsfenstern, zwei
Einstellungsbereiche (lokal, Studie), eine Bilder-Leiste nach Proband mit „nächstes offenes Bild“.
Mehrere Reviewer arbeiten über Pakete mit Review-Key und signierten Studien-Einstellungen; der
Besitzer löst Konflikte in einer eigenen Runde. In der App lernt nur das Prüfmodell. Alles baut
auf Spec 001 auf (Studie als Graph, Pakete `.odrpkg`, Entscheidungen, Erkennungsversionen).

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: PySide6 (Oberfläche), numpy, scipy, scikit-image, tifffile, Pillow
(wie bisher). Neu: `cryptography` (Ed25519 für signierte Studien-Einstellungen, wie in
ErysReview `erysreview/license.py`). Rechenteil auf Abruf wie bisher: PyTorch, Cellpose 3/4,
InstanSeg; Training des Prüfmodells mit scikit-learn im Rechenteil-Python
(`nkreview/adapt/fit_checker.py`), nicht in der App-Umgebung.

**Storage**: Dateien. Studie als JSON im App-Support-Ordner (`studien/<name>.json`) mit
Signatur daneben; pro Bild `.nk_cache/<stem>_review.json` (neu: `schema: 2`), Konturen-,
Kontrast- und Kandidaten-Cache wie heute; Pakete `.odrpkg` (Zip); lokale Einstellungen in
`app.json`; Owner-Schlüssel und Review-Keys im App-Support-Ordner (`keys/`).

**Testing**: Testskripte `tests/test_*.py` (ohne pytest, `.venv/bin/python tests/test_x.py`,
Qt offscreen); Referenzsatz-Lauf `tools/benchmark.py` und Blind-Auswertung `tools/blind_eval.py`
für jede Erkennungsänderung (Grundsatz I).

**Target Platform**: macOS 13+ (arm64, x86_64), Windows 10/11

**Project Type**: Desktop-App

**Performance Goals**: Bild öffnen weiterhin unter 0,5 s (heute 0,38–0,45 s); nächster Kern im
Review unter 100 ms; Messkatalog pro Bild (100 Kerne, alle Bausteine) unter 1 s; Zusammenführen
von 4 Modellmasken pro Bild unter 0,5 s; Prüfmodell lernen unter 30 s für 5000 Objekte; Paket
zusammenführen (7 Bilder, 3 Reviewer) unter 5 s.

**Constraints**: offline, kein Server; Messwerte nur am Original; Reviewer ohne GPU und ohne
Modelle (Paket bringt Segmentierung mit); alte Studien und Review-Dateien (0.11) lesbar, Migration
mit Sicherung; Oberfläche EN/DE, hell/dunkel, Farben nur aus Tokens, kein „·“.

**Scale/Scope**: Studien bis ~2000 Bilder und ~100 000 Kerne; 1–5 Reviewer; 1–5 Modelle; bis
~10 Label-Gruppen (Standard 1); ~15 Messbausteine.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Grundsatz | Wie der Plan ihn erfüllt | Status |
|---|---|---|
| I Erkennung wird gemessen | Zusammenführen nach Rangfolge, Runden nach Übereinstimmung und Prüfmodell-Bewertung ändern die Erkennung: jede Stufe läuft vor Übernahme gegen Referenzsatz (`tools/benchmark.py`) und Blind-Satz (`tools/blind_eval.py`); Lernen in der App vergleicht alt gegen neu auf zurückgelegten Bildern | erfüllt |
| II Messwerte unverfälscht | Messbausteine bekommen nur das Original und die Kontur; Kontrastbild bleibt Anzeige; jeder Export trägt App-Version, Studienversion, Modellversionen; I₀-Felder bleiben fest | erfüllt |
| III Mensch entscheidet | Prüfmodell filtert nicht mehr still, nur sichtbares Ausblenden; Regelwert und Urteil getrennt; nur bestätigte (Endergebnis) Objekte zählen; Konfliktrunde durch den Besitzer | erfüllt, verschärft |
| IV Gemeinsame Basis | Signatur mit derselben Technik wie ErysReview-Lizenz; Einstellungen-Fenster und Hintergrundaufgaben aus der Basis; Fachlogik (Messbausteine, Zusammenführen, Labels, Kappa, Pakete) ohne Qt | erfüllt |
| V Lokal und einfach | kein Server, Pakete sind Dateien; neue Abhängigkeit `cryptography` nur für die Signatur (Anforderung 6), sonst nicht erfüllbar; Formel-Editor, Nachtrainieren von Erkennungsmodellen und Kern+Zelle in der Oberfläche bewusst nicht gebaut | erfüllt |
| Arbeitsweise: Mockup vor sichtbarer Änderung | Jede UI-Stufe (Bilder-Leiste, Ablauf-Kette, Stationsfenster, Konfliktrunde, Bildqualität) beginnt mit Mockup hell/dunkel und Freigabe | erfüllt |
| Arbeitsweise: Migration mit Sicherung | Review-Dateien `schema 1 → 2` mit Kopie nach `.nk_cache/backup-0.11/`; Studien-JSON gleich | erfüllt |

Nach Phase 1 erneut geprüft: keine Abweichung. Eine Spannung ist dokumentiert (research R5):
das alte Prüfmodell passt nicht zu den neuen Merkmalen und wird bis zum ersten Lernen
abgeschaltet; das verschlechtert den Referenzsatz nicht, weil es nur noch sortiert.

## Project Structure

### Documentation (this feature)

```text
specs/003-universelles-zelltool/
├── spec.md              # Anforderungen (Brainstorming 10.12.2026)
├── plan.md              # dieser Plan
├── research.md          # Phase 0: Entscheidungen R1–R14
├── data-model.md        # Phase 1: Objekte, Labels, Messgrößen, Studie, Paket
├── quickstart.md        # Phase 1: wie man jede Stufe prüft
├── contracts/
│   ├── review-file-v2.md      # Review-Datei schema 2 und Migration
│   ├── study-file.md          # Studie: Stationen, Labels, Messkatalog, Signatur
│   ├── measure-module.md      # Schnittstelle eines Messbausteins
│   ├── package.md             # .odrpkg mit Review-Key und Rückweg
│   └── ui-stations.md         # Stationen, Fenster, Abhängigkeiten, Bilder-Leiste
└── tasks.md             # Phase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
nkreview/
├── objects.py              # NEU: Objekt, Label-Gruppe, Urteil, Endergebnis (ohne Qt)
├── measures/               # NEU: Katalog der Messbausteine
│   ├── __init__.py         #   Registry, run(ctx, objects, enabled)
│   ├── shape.py            #   Fläche, Umfang, Durchmesser, Radius, Achsen, Rundheit, Solidity
│   ├── intensity.py        #   Helligkeit pro Kanal
│   ├── od.py               #   OD mittel/summiert (nutzt measure.py, I₀)
│   └── rim.py              #   Radialprofil vom Rand, Knick, gekürzte Maske
├── labels.py               # NEU: Regeln (Messgröße → Klasse), ersetzt Kopplung in classes.py
├── agreement.py            # NEU: Kappa (Cohen, Fleiss), Konflikte finden
├── package.py              # NEU: .odrpkg schreiben/lesen/zusammenführen, Bild-Prüfsummen
├── signing.py              # NEU: Ed25519, Owner-Schlüssel, Review-Keys
├── detection/
│   ├── merge.py            # GEÄNDERT: Rangfolge, found_by, beliebige Modelle
│   ├── proposers.py        # GEÄNDERT: Registry inkl. nuclei_ft
│   └── checker.py          # GEÄNDERT: Merkmale pro Modellname, nur Bewertung
├── review/
│   ├── queue.py            # GEÄNDERT: Runden nach Übereinstimmung, Konfliktrunde
│   └── decisions.py        # GEÄNDERT: Urteile pro Reviewer und Gruppe
├── state.py                # GEÄNDERT: Review schema 2, Migration
├── study.py                # GEÄNDERT: Stationen, Labels, Messkatalog, Rollen, Version
├── export.py               # GEÄNDERT: Spalten aus Katalog und Gruppen, Kappa
└── qt/
    ├── chain.py            # NEU: Ablauf als feste Kette (ersetzt pipeline_editor.py in der UI)
    ├── stations/           # NEU: ein Fenster pro Station
    ├── sidebar.py          # NEU: Bilder-Leiste (Proband, nächstes offenes, einklappen)
    ├── conflicts.py        # NEU: Konfliktrunde
    ├── studies.py          # GEÄNDERT: Einstellungen-Fenster nur Lokal + Studie-Allgemein
    └── app.py              # GEÄNDERT: Leiste, Inspektor nur Objekt, Bildqualität (Q), N

tests/
├── test_objects.py  test_measures.py  test_labels.py  test_agreement.py
├── test_package.py  test_migration_v2.py  test_merge_rank.py  test_sidebar.py  test_chain.py
```

**Structure Decision**: Eine Desktop-App wie bisher. Fachlogik als Module ohne Qt direkt unter
`nkreview/` (Grundsatz IV), Oberfläche unter `nkreview/qt/`. `pipeline/` bleibt als
Speicherformat der Studie; die Stationen der Kette sind eine Sicht darauf (research R10).

## Stufen (Reihenfolge aus der Spec, Vorschlag)

1. **Bilder-Leiste**: Proband, nächstes offenes Bild (N), automatisch weiter, einklappen, Filter
   lokal. Hängt nur an Dateinamen-Rollen und Review-Status.
2. **Datenmodell**: `objects.py`, Review schema 2 mit Migration, `measures/`, `labels.py`,
   Bildqualität (ersetzt „Sort out…“), Radialprofil und Knick (research R15), Export aus Katalog.
3. **Ablauf-Kette**: `chain.py`, Stationsfenster, Abhängigkeiten, zwei Einstellungsbereiche,
   Inspektor nur Objekt.
4. **Erkennung**: Zusammenführen nach Rangfolge, Runden nach Übereinstimmung, Prüfmodell
   bewertend mit sichtbarem Ausblenden; Referenz- und Blind-Lauf.
5. **Mehrere Reviewer**: `signing.py`, `package.py`, Review-Keys, Konfliktrunde, Kappa.
6. **Lernen in der App**: Knopf, Vorschlag nach N Entscheidungen, Vergleich, Übernahme.

## Complexity Tracking

| Abweichung | Warum nötig | Einfachere Alternative verworfen, weil |
|---|---|---|
| Neue Abhängigkeit `cryptography` | Veränderte Studien-Einstellungen in Paketen erkennen (Spec 6) | Prüfsumme ohne Schlüssel kann jeder neu berechnen; Technik ist aus ErysReview schon bekannt |
| Datenmodell erlaubt mehrere Objekttypen, Label-Gruppen, Reviewer, obwohl die Oberfläche je einen zeigt | Spec 1 und 3: später ohne Umbau der Dateien erweiterbar | Ein späterer Umbau hieße zweite Migration aller Review-Dateien |
