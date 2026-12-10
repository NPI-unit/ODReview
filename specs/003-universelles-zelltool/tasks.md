# Tasks: Universelles Zell-Tool

**Input**: Design documents from `specs/003-universelles-zelltool/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Ja. Die Verfassung verlangt Tests ohne Oberfläche für jede Fachfunktion und den
Referenzsatz-Lauf für jede Erkennungsänderung; quickstart.md nennt die Testdateien.
Tests laufen als `QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_x.py` (kein pytest).

**UI-Regel**: Jede sichtbare Änderung beginnt mit einer Mockup-Aufgabe (hell und dunkel, echte
Beispielbilder, Freigabe durch Finn). Ohne Freigabe wird die folgende UI-Aufgabe nicht begonnen.
Texte über `tr()` mit DE-Eintrag in `nkreview/i18n.py`, Farben nur aus `nkreview/qt/style.py`,
kein „·“ als Trenner.

**User Stories** (aus spec.md „Reihenfolge“, Stufen 1–6, plus Nachträge 2a und 9a):
US1 Bilder-Leiste (P1, MVP), US2 Datenmodell, Messkatalog, Labels, Bildqualität, Knick (P1),
US3 Ablauf-Kette und Einstellungen (P1), US4 Erkennung nach Rangfolge (P2), US5 Mehrere Reviewer
(P2), US6 Lernen in der App (P3).

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

**Purpose**: Abhängigkeit, Testgerüst, Sicherung der Testdaten.

- [ ] T001 `cryptography` in `requirements.txt` und `requirements-lock-macos.txt` aufnehmen (Version wie in ErysReview `requirements*.txt`), in `.venv` installieren, Import in `tools/check_packages.py` ergänzen
- [X] T002 [P] Testdaten-Kopie anlegen: `tools/make_fixture_v1.py` kopiert die 7 Review-Dateien des Blind-Satzes und 3 Review-Dateien der Referenzstudie (nur JSON, keine Bilder) nach `tests/fixtures/v1/` und anonymisiert Pfade
- [ ] T003 [P] Gemeinsame Test-Helfer (synthetisches Bild, Kreis- und Ellipsenmaske, Study im Temp-Ordner, Qt offscreen) in `tests/helpers.py`

---

## Phase 2: Foundational (blockiert alle Stories außer US1)

**Purpose**: Datenmodell schema 2 und Migration; darauf bauen US2–US6.

**⚠️ CRITICAL**: US2–US6 beginnen erst nach dieser Phase. US1 hängt nicht daran.

- [X] T004 Test zuerst: `tests/test_migration_v2.py` wandelt alle Dateien aus `tests/fixtures/v1/` um und prüft: bestätigte Kerne, verworfene, Klassen, Kandidaten, Notizen, Kreise, I₀-Felder vorher = nachher; Sicherung in `backup-0.11/`; zweites Laden ändert nichts (contracts/review-file-v2.md „Migration“)
- [X] T005 Objekt-Modell ohne Qt in `nkreview/objects.py`: `Object` (data-model.md Object.id, Object.type, Object.parent, Object.origin, Object.found_by, Object.probability, Object.hidden, Object.contour, Object.rim, Object.contour_choice), `Judgement`, `LabelEntry` (data-model.md LabelEntry.rule_value, LabelEntry.by, LabelEntry.final, LabelEntry.reason, LabelEntry.note), Funktionen `judge(record, group, oid, key_id, value)`, `undo`, `final_of`, `is_counted`
- [X] T006 `Review` auf schema 2 in `nkreview/state.py`: Felder data-model.md ImageRecord.schema, ImageRecord.image_id, ImageRecord.study_version, ImageRecord.objects, ImageRecord.labels, ImageRecord.image_labels; schema-1-Dateien werden beim Laden gelesen und beim ersten Speichern mit Sicherung `.nk_cache/backup-0.11/` umgewandelt; `move_image` nimmt die Sicherung mit
- [X] T007 Migration in `nkreview/state.py` (`migrate_v1`): Abbildung exakt nach contracts/review-file-v2.md; Besitzer-Key `R-OWNR` für alte Urteile (data-model.md Reviewer)
- [X] T008 Lesestellen umstellen auf `objects.py`: `nkreview/review/decisions.py`, `nkreview/review/pale.py`, `nkreview/analysis.py`, `nkreview/export.py`, `nkreview/qt/app.py` (Zählung nur `final == nucleus`, data-model.md LabelEntry.final); `tests/test_review.py` und `tests/test_core.py` laufen weiter. Umgesetzt als Sicht: `objects.view`/`objects.write` leiten die 0.11-Felder aus schema 2 ab und schreiben sie zurück; die Lesestellen blieben unverändert
- [X] T009 Studie erweitern in `nkreview/study.py`: data-model.md Study.version, Study.owner, Study.object_type, Study.models, Study.rounds, Study.probability, Study.label_groups, Study.image_quality, Study.blind, Study.measures, Study.rim, Study.reviewers; alte Studien bekommen Standardwerte (eine Gruppe aus dem Klassenschema mit Regel auf `od_mean`, ein Modell aus `settings.cellpose.model`)
- [X] T010 Regel „Rohdaten bleiben vollständig“ (spec.md 9a) als Test in `tests/test_migration_v2.py`: nach Migration und Neurechnen sind `probability`, `rim` und alle Kandidaten inkl. abgelehnter vorhanden; Schwellen werden nur beim Lesen angewendet

**Checkpoint**: alte Studien öffnen, zählen und exportieren identisch; Dateien sind schema 2.

---

## Phase 3: User Story 1 – Bilder-Leiste (Priority: P1) 🎯 MVP

**Goal**: Gruppiert nach Proband, „nächstes offenes Bild“, automatisch weiter, einklappbar, Filter lokal (spec.md 8, contracts/ui-stations.md „Bilder-Leiste“).

**Independent Test**: Studie mit zwei Probanden öffnen, N drücken bis zum Ende: springt im Probanden, dann weiter mit Hinweis; Leiste einklappen; Filter „nur offene“ (quickstart.md Stufe 1).

- [X] T011 [US1] Mockup Bilder-Leiste (aufgeklappt, eingeklappt, Filter, Hinweis „<Proband> fertig“) hell/dunkel in `docs/mockups/sidebar.html`; Freigabe einholen
- [X] T012 [P] [US1] Test zuerst `tests/test_sidebar.py`: Gruppierung nach Rolle `proband`, flach ohne Rolle, `next_open` innerhalb und über Probanden, ausgeblendete Bilder übersprungen
- [X] T013 [P] [US1] Logik ohne Qt in `nkreview/sidebar_model.py`: `groups(images, group_by)`, `next_open(images, current, status)`, Status offen/fertig/strittig/ausgeblendet aus Review-Datei (ab Phase 2 aus `final`, bis dahin aus `reviewed`/`classification`)
- [X] T014 [US1] Widget `nkreview/qt/sidebar.py` (ersetzt Baum-Aufbau in `nkreview/qt/app.py` `_build_tree`): Gruppen mit Fortschritt, Pfeil zum Einklappen auf Streifen, Filter-Menü
- [X] T015 [US1] „Nächstes offenes Bild“: Knopf und Taste N in `nkreview/qt/app.py`, automatisch weiter am Ende eines Probanden mit Banner-Hinweis
- [x] T016 [US1] Lokale Einstellungen der Leiste in `app.json` (data-model.md LocalSettings: `sidebar`) und Seite „Sidebar“ im Einstellungen-Fenster `nkreview/qt/studies.py` (Gruppieren 0–2 Rollen, Filter, an/aus)
- [X] T017 [US1] DE-Texte in `nkreview/i18n.py`; Screenshots hell/dunkel in der Sandbox

**Checkpoint**: Leiste nutzbar, auch ohne die übrigen Stories.

---

## Phase 4: User Story 2 – Datenmodell sichtbar: Messkatalog, Labels, Bildqualität, Knick (Priority: P1)

**Goal**: Messbausteine wählbar, Label-Gruppen mit Regelwert und Urteil, blind, Bildqualität statt „Sort out…“, Radialprofil mit Knick (spec.md 2, 2a, 3, 7, 9).

**Independent Test**: quickstart.md Stufe 2: Kreis r = 10 px misst richtig; Regel OD ≥ 0,1 liefert Regelwert neben Urteil; Bild als unbrauchbar ausgeblendet zählt nicht; Knick bei synthetischem Saum erkannt; Export hat alle Spalten.

### Tests

- [X] T018 [P] [US2] `tests/test_measures.py`: jeder Baustein an Kreis und Ellipse (Fläche, Umfang, Durchmesser, Radius, Achsen, Rundheit, Solidity), px ohne Pixelgröße, µm mit; `od_mean` = `measure.measure_cell` am selben Kern (contracts/measure-module.md)
- [X] T019 [P] [US2] `tests/test_rim.py`: Saum 2 µm → Knick bei 2 µm und gekürzte Fläche stimmt; weicher Rand → kein Knick; Saum > 40 % Radius → kein Knick; Umstellen markieren → kürzen ändert gezählte Fassung, Einzelentscheidung bleibt (research.md R15)
- [X] T020 [P] [US2] `tests/test_labels.py`: Regel auf Messgröße → `rule_value`; Urteil getrennt; blind verdeckt Regelwert bis Abschluss; Bildqualität `unusable` blendet aus

### Implementation

- [X] T021 [P] [US2] Registry und Schnittstelle in `nkreview/measures/__init__.py` (`Measure`, `register`, `run(ctx, objects, enabled)`, `missing(study)`) nach contracts/measure-module.md
- [X] T022 [P] [US2] Form-Bausteine in `nkreview/measures/shape.py`
- [X] T023 [P] [US2] Helligkeit pro Kanal in `nkreview/measures/intensity.py`
- [X] T024 [P] [US2] OD-Bausteine in `nkreview/measures/od.py` über `nkreview/measure.py` (I₀-Felder fest, Grundsatz II)
- [X] T025 [US2] Radialprofil und Knick in `nkreview/measures/rim.py`: Profil vom Rand in 0,5 µm (1 px), Arten slope/drop/drop_width, Schwelle % pro µm, Leitplanken, gekürzte Maske; speichert stetige Werte data-model.md Object.rim; Kürzen nach data-model.md Study.rim und Object.contour_choice
- [x] T026 [US2] Standardwerte des Knicks am Blind-Satz prüfen: `tools/rim_check.py` zählt markierte Kerne bei 30 %/µm, 1 µm, 40 % und schreibt eine Galerie; Ergebnis in `research_notes/R1l_knick.md`; Finn prüft die Galerie, Werte in data-model.md Study.rim ggf. anpassen
- [X] T027 [US2] Regeln in `nkreview/labels.py` (data-model.md LabelGroup.rule, LabelGroup.classes, LabelGroup.applies_to, LabelGroup.excludes, LabelGroup.reasons); `nkreview/classes.py` delegiert dorthin
- [X] T028 [US2] Export in `nkreview/export.py`: Spalten aus eingeschalteten Bausteinen (ganz und gekürzt), pro Gruppe Regelwert und Urteil und Übereinstimmung, Bildqualität mit Grund, Herkunft (App-, Studien-, Modellversion); Messwerte beim Export gerechnet
- [X] T029 [US2] Mockup Review mit Knick (gestrichelter innerer Rand, Trim T, Profil im Inspektor, Filter „markierte Konturen“) und Bildqualität (Q, Rechtsklick, ausgegraut) hell/dunkel in `docs/mockups/knick-qualitaet.html`; Freigabe einholen
- [X] T030 [US2] Review-UI Knick in `nkreview/qt/app.py`, `nkreview/qt/view.py`, `nkreview/qt/review_mode.py` (RAIL: „Trim“, T), `nkreview/qt/cellpanel.py` (Profil mit Knick)
- [X] T031 [US2] Bildqualität in `nkreview/qt/app.py` (Taste Q, Rechtsklick in der Leiste), ersetzt `_sort_out`; ausgeblendete Bilder in `nkreview/qt/sidebar.py` ausgegraut
- [X] T032 [US2] Blind labeln: Regelwert und Messwerte im Inspektor und in der Liste verdeckt, solange data-model.md Study.blind und Bild nicht abgeschlossen (`nkreview/qt/app.py`, `nkreview/qt/cellpanel.py`)
- [X] T033 [US2] DE-Texte, Screenshots hell/dunkel

**Checkpoint**: Messen, Labeln, Bildqualität und Knick funktionieren mit einem Reviewer.

---

## Phase 5: User Story 3 – Ablauf-Kette und zwei Einstellungsbereiche (Priority: P1)

**Goal**: Feste Kette aus sieben Stationen mit Stationsfenstern, Abhängigkeiten, Einstellungen lokal/Studie, Inspektor nur Objekt (spec.md 8, contracts/ui-stations.md, contracts/study-file.md „Stationen ↔ Graph“).

**Independent Test**: quickstart.md Stufe 3: Graph ↔ Stationen ohne Verlust; OD einschalten schaltet I₀ ein; Modell umstellen → Karte zeigt es sofort.

- [X] T034 [P] [US3] `tests/test_chain.py`: Abbildung Graph ↔ Stationen für `od_today`, `two_stage` und eine 0.11-Studie; Abhängigkeiten (research.md R11); abgeschaltete Station = `enabled: false`
- [X] T035 [US3] Abbildung ohne Qt in `nkreview/pipeline/stations.py`: `stations(study)`, `apply(study, station, values)`, `needs(study)`
- [X] T036 [US3] Mockup Kette und drei Stationsfenster (Bilder, Erkennung, Messen) hell/dunkel in `docs/mockups/ablauf-kette.html` (baut auf `docs/mockups/ablauf-stand.html` auf); Freigabe einholen
- [X] T037 [US3] Kette `nkreview/qt/chain.py` im Workflow-Panel statt `nkreview/qt/pipeline_editor.py`; Karten mit echtem Stand und Fortschritt, nach jeder Änderung neu
- [X] T038 [US3] Stationsfenster in `nkreview/qt/stations/` (eine Datei je Station), Inhalte aus den Seiten von `nkreview/qt/studies.py` übernommen (images, seg, i0, analysis); Warnung „betrifft n Bilder“ vor dem Speichern (001 FR-020)
- [x] T039 [US3] Einstellungen-Fenster auf Lokal + Studie-Allgemein reduzieren in `nkreview/qt/studies.py`; Bildordner nach lokal (research.md R12, data-model.md LocalSettings.image_dirs). Stand: Ergebnis-Seiten sind aus dem Einstellungsfenster heraus (in den Stationen unter „Mehr“); Bildordner nach lokal steht noch aus
- [X] T040 [US3] Inspektor nur Objekt in `nkreview/qt/app.py` / `nkreview/qt/cellpanel.py`: Labels pro Gruppe, Messgrößen, gefunden von, Kern-Wahrscheinlichkeit
- [X] T041 [US3] ⌘K findet Stationseinstellungen (`nkreview/qt/palette.py`)
- [X] T042 [US3] DE-Texte, Screenshots hell/dunkel, `tests/test_workflow_panel.py` an die Kette anpassen

**Checkpoint**: Studie lässt sich vollständig über die Kette einrichten.

---

## Phase 6: User Story 4 – Erkennung nach Rangfolge (Priority: P2)

**Goal**: Mehrere Modelle zusammenführen, Runden nach Übereinstimmung, Prüfmodell nur bewertend mit sichtbarem Ausblenden (spec.md 4, research.md R4–R7).

**Independent Test**: quickstart.md Stufe 4: ein Modell → identisch mit heute; Referenz- und Blind-Lauf ohne Verlust gefundener Kerne.

- [x] T043 [P] [US4] `tests/test_merge_rank.py`: ein Modell identisch mit heute; zwei Modelle → Kontur vom ranghöheren, data-model.md Object.found_by vollständig
  - 2026-12-10: als `tests/test_rank.py`, `tests/test_segment_cache.py`; found_by in `_found_by.json`.
- [x] T044 [US4] Vorschlagsgeber-Registry mit `nuclei_ft` in `nkreview/detection/proposers.py`
  - 2026-12-10: Registry in `nkreview/detection/models.py` (Katalog: ft, InstanSeg, cyto3, nuclei, Cellpose-SAM, eigene Datei).
- [x] T045 [US4] Zusammenführen nach data-model.md Study.models (Rangfolge) in `nkreview/detection/merge.py`
  - 2026-12-10: `nkreview/detection/rank.py` auf `merge.py`; Runde 1/2 nach Übereinstimmung oder Blässe.
- [ ] T046 [US4] Prüfmodell nur bewertend in `nkreview/detection/checker.py` und `nkreview/detection/detect.py`: Merkmale pro Modellname, Modellliste im Prüfmodell gespeichert, nicht passend → aus; data-model.md Object.probability und Object.hidden nach Study.probability (`hide_below`); alte Version `20261207-165816` nicht übernehmen (research.md R5)
  - 2026-12-10: offen gelassen. Der Rang-Weg ruft das Prüfmodell nicht auf, verwirft nichts; kommt mit US6 (Station Wahrscheinlichkeit).
- [x] T047 [US4] Segmentierung (`nkreview/qt/worker.py`, `nkreview/segment.py`) legt Objekte aller Modelle mit `found_by` und `probability` an, Kandidaten-Cache wie heute
  - 2026-12-10: `segment.segment_image`, Worker; Runde 2 als Vorschläge in `_pale.json`, ältere Segmentierung bleibt lesbar, Urteile wandern mit (`objects.carry_over`, Sicherung).
- [ ] T048 [US4] Runden nach Übereinstimmung in `nkreview/review/queue.py` (data-model.md Study.rounds `agree_min`), Sortierung nach Wahrscheinlichkeit; Rundenkopf „n ausgeblendet, zeigen“ in `nkreview/qt/review_mode.py`
  - 2026-12-10: Runden nach Übereinstimmung/Blässe in `rank.py` statt `queue.py`; Sortierung nach Wahrscheinlichkeit und „n ausgeblendet“ kommen mit US6.
- [x] T049 [US4] Referenzsatz `tools/benchmark.py` und `tools/blind_eval.py` laufen lassen; Zahlen in `research_notes/R1m_rangfolge.md` und im Commit (Grundsatz I); bei Verschlechterung nicht übernehmen
  - 2026-12-10: Blind-Studie in `research_notes/R1m_rangfolge.md`: nichts verloren, InstanSeg bringt nichts dazu.
- [ ] T050 [US4] Mockup Station Erkennung mit Rangfolge und Station Kern-Wahrscheinlichkeit, falls nicht schon in T036; Freigabe; UI in `nkreview/qt/stations/`

**Checkpoint**: Mehrere Modelle laufen, nichts wird still verworfen.

---

## Phase 7: User Story 5 – Mehrere Reviewer (Priority: P2)

**Goal**: Pakete hin und zurück, Review-Keys, signierte Studien-Einstellungen, Konfliktrunde, Kappa (spec.md 6, contracts/package.md, contracts/study-file.md).

**Independent Test**: quickstart.md Stufe 5: zwei Reviewer, Pakete zurück, zusammenführen, nichts überschrieben; veränderte Studie wird erkannt; Konfliktrunde zeigt nur strittige.

- [ ] T051 [P] [US5] `tests/test_agreement.py`: Cohen- und Fleiss-Kappa gegen Handrechnung
- [ ] T052 [P] [US5] `tests/test_package.py`: hin, zwei Reviewer urteilen, zurück, zusammenführen; manipulierte `study.json` → „verändert“; veraltete Version → Hinweis; Bilder über Prüfsumme gefunden
- [ ] T053 [P] [US5] Signatur in `nkreview/signing.py` (Ed25519, Owner-Schlüssel `keys/owner.pem`, Review-Keys data-model.md Reviewer.key_id, Reviewer.role, Reviewer.signature), kanonischer JSON-Text nach contracts/study-file.md
- [ ] T054 [P] [US5] Kappa und Konflikte in `nkreview/agreement.py` (research.md R14)
- [ ] T055 [US5] Pakete in `nkreview/package.py` nach contracts/package.md: hin mit Cache, optional Bilder; zurück nur eigene Urteile; zusammenführen pro `key_id`, neue Konturen über IoU ≥ 0,5 (research.md R2), Bild-ID data-model.md ImageRecord.image_id
- [ ] T056 [US5] Studienversion und Schreibschutz: data-model.md Study.version +1 bei Änderung durch Besitzer, Stationsfenster für Reviewer schreibgeschützt mit Kopf „festgelegt von …, Version n“ (`nkreview/qt/stations/`)
- [ ] T057 [US5] Mockup Verschicken, Zurücknehmen, Konfliktrunde hell/dunkel in `docs/mockups/reviewer.html`; Freigabe
- [ ] T058 [US5] Menü File › Send to reviewer … / Import review … und Konfliktrunde `nkreview/qt/conflicts.py`; blind: Reviewer sehen fremde Urteile nicht
- [ ] T059 [US5] Export: Einzelurteile, Endergebnis, Kappa pro Gruppe in `nkreview/export.py`; DE-Texte, Screenshots

**Checkpoint**: Zwei Reviewer arbeiten über Pakete, Besitzer löst Konflikte.

---

## Phase 8: User Story 6 – Lernen in der App (Priority: P3)

**Goal**: „Aus meinen Entscheidungen lernen“ für das Prüfmodell, Vorschlag nach 40 neuen Endergebnissen, Vergleich vor Übernahme (spec.md 5, research.md R8).

**Independent Test**: quickstart.md Stufe 6.

- [ ] T060 [US6] Trainingsdaten nur aus Endergebnissen in `nkreview/adapt/checker_data.py`, zurückgelegte Probanden (20 %)
- [ ] T061 [US6] Lernen als Unterprozess im Rechenteil-Python (`nkreview/adapt/fit_checker.py`), Version mit Modellliste in `nkreview/detection/versions.py`
- [ ] T062 [US6] Mockup Station Kern-Wahrscheinlichkeit mit Lernen, Vergleich alt/neu; Freigabe; UI in `nkreview/qt/stations/` mit Hintergrundaufgabe und Fortschritt
- [ ] T063 [US6] Vorschlag ab data-model.md Study.probability `learn_after` neuen Endergebnissen (Banner), Übernahme nur per Klick, zurückschalten

---

## Phase 9: Polish

- [ ] T064 [P] Hilfe „How the OD Is Measured“ (`nkreview/qt/help.py`) um Messkatalog, Knick und Labels ergänzen
- [ ] T065 [P] CHANGELOG-Eintrag und Version 0.12.0
- [ ] T066 `docs/mockups/app-overview.html` auf den neuen Stand bringen
- [ ] T067 Alle Tests und quickstart.md von vorn bis hinten in der Sandbox; Referenz- und Blind-Lauf; Ergebnis im Commit

---

## Dependencies & Execution Order

- Phase 1 → Phase 2 → US2 → US3 → US4 → US5 → US6 → Polish.
- **US1 hängt nur an Phase 1** und kann sofort starten (vor oder parallel zu Phase 2). T013 nutzt bis Phase 2 die alten Statusfelder, danach `final`.
- US3 braucht US2 (Stationen Labels und Messen zeigen Katalog und Gruppen).
- US4 braucht Phase 2 (Object.found_by) und US3 für die Station Erkennung; Logik T043–T049 geht ohne US3.
- US5 braucht Phase 2 (Urteile pro Reviewer) und US3 (Schreibschutz der Stationen).
- US6 braucht US4 (Prüfmodell mit Modellliste) und US5 (Endergebnisse).
- Innerhalb jeder Story: Test → Logik ohne Qt → Mockup und Freigabe → UI.

## Parallel Example

```text
Phase 1: T002 und T003 parallel.
US1:     T012 (Test) und T013 (Logik) parallel, dann T014–T016.
US2:     T018, T019, T020 parallel; T021–T024 parallel; dann T025 ff.
US5:     T051–T054 parallel, dann T055.
```

## Implementation Strategy

1. **MVP = US1 (Bilder-Leiste)**: sofort spürbar, hängt nicht am Umbau. Danach ausliefern.
2. Phase 2 (Datenmodell, Migration) still im Hintergrund, alte Studien bleiben identisch.
3. US2 und US3 bringen den sichtbaren Umbau (Messen, Labels, Knick, Ablauf).
4. US4 nur mit Referenz- und Blind-Lauf übernehmen.
5. US5 und US6 zuletzt; jede Story ist für sich testbar und auslieferbar.
