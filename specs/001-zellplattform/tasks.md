# Tasks: ODReview als Zellplattform

**Input**: spec.md, plan.md, research.md, data-model.md, contracts/
**Reihenfolge**: Risiko zuerst. Die Erkennung (US1) entscheidet, ob die Plattform taugt; alles,
was nur Oberfläche ist, kommt danach. Jede Oberflächenaufgabe beginnt mit einem Mockup
(Artifact, hell + dunkel, echte Bilder) und wartet auf ein Go.

**Format**: `[ID] [P?] [Story] Beschreibung` — `[P]` = parallel möglich (andere Dateien, keine
offene Abhängigkeit).

---

## Phase 1: Setup

- [ ] T001 Laufende Änderungen auf `odreview-0.11` sichern (Commit durch Finn), Branch `001-zellplattform` davon abzweigen
- [ ] T002 ODReview-Repo auf privat stellen (Finn, GitHub-Einstellungen) — Voraussetzung für Lizenz (research R5)
- [X] T003 [P] Referenzsatz ist eine normale Studie; Bilder in einem Ordner `adapt` = Anpassungsteil, alle anderen = Prüfteil (keine eigene Einstellung nötig)
- [X] T004 [P] Testskelette `tests/test_pipeline.py`, `tests/test_detection.py`, `tests/test_review.py` im Stil von `tests/test_core.py`

---

## Phase 2: Grundlage (blockiert alle Stories)

**Ziel**: Annotieren können, messen können, Ablauf als Daten.

- [X] T005 Mockup Kontrastansicht + Zeichenwerkzeug finalisieren (Artifact „ODReview Kontrastansicht“ besteht, Go fehlt)
- [X] T006 `nkreview/detection/contrast.py`: Hintergrund abziehen, lokal angepasste Verstärkung, Entrauschen (aus Testskripten übernehmen) + Test
- [X] T007 Kontrastansicht in `nkreview/qt/view.py` einbauen (Taste K), nur Anzeige — Messung unverändert
- [X] T008 I₀-Felder beim ersten Rechnen speichern, beim Einzeichnen nicht neu setzen, in `nkreview/od.py` + `nkreview/state.py`; Test „OD bleibt gleich“ in `tests/test_core.py` (research R8)
- [ ] T009 **Referenzsatz annotieren** (Finn, 12–15 Bilder, 3–4 h) mit T007 und vorhandenem Zeichnen; Aufteilung Anpassen/Prüfen festschreiben
- [X] T010 [P] `tools/benchmark.py`: Konturen gegen Annotation abgleichen (IoU ≥ 0,5), dunkel/blass getrennt, Ergebnis als JSON (nutzt `tools/match_f1`, `tools/truth_masks`)
- [X] T011 [P] `nkreview/pipeline/graph.py`, `registry.py`, `runner.py` mit Cache-Schlüssel nach contracts/node-contract.md + Tests
- [X] T012 Bestehende Schritte als Bausteine kapseln: import, measure, export (`nkreview/pipeline/nodes/`), Ergebnis identisch zu heute (Test)
- [X] T013 Studien-Migration Schema 1 → 2 mit Sicherung in `nkreview/study.py`, Test `tests/test_migration.py`

**Checkpoint**: Benchmark läuft und zeigt die heutige Erkennung als Ausgangswert.

---

## Phase 3: US1 — Alle Kerne finden, auch blasse (P1) 🎯

**Ziel**: SC-001/SC-002 auf dem Prüfteil.
**Test**: `python tools/benchmark.py` nach jeder Aufgabe; nur übernehmen, wenn nicht schlechter.

- [X] T014 [US1] `nkreview/detection/proposers.py`: Cellpose 3 `nuclei` (invertiert, d≈34) über den Rechenteil-Nebenordner
- [X] T015 [P] [US1] InstanSeg als zweiter Vorschlagsgeber (vorhanden in `nkreview/qt/cellpanel.py` → in `proposers.py` ohne Qt)
- [X] T016 [US1] `nkreview/detection/merge.py`: Vorschläge über Überlappung vereinen, Zählung übereinstimmender Modelle
- [X] T017 [US1] Merkmale je Vorschlag (Form, Helligkeit, Rand, Übereinstimmung) + `nkreview/detection/checker.py` (Vorhersage aus exportierter Baumdatei, ohne sklearn in der App)
- [X] T018 [US1] `nkreview/adapt/train_checker.py` im Rechenteil (sklearn), Export als JSON-Bäume wie ErysReviews subtype_model
- [X] T019 [US1] Bausteine preprocess, detect, check in `nkreview/pipeline/nodes/`; Vorlage `od_pos_neg`
- [X] T020 [US1] Benchmark-Runde: Parameter nur am Anpassungsteil einstellen, Ergebnis Prüfteil dokumentieren in `specs/001-zellplattform/research.md`
- [ ] T021 [P] [US1] Optional, wenn T020 die Ziele verfehlt: cyto3 und cpdino-vitb als weitere Vorschlagsgeber (Stapelgröße 1)
- [X] T022 [US1] `nkreview/detection/versions.py`: Erkennungsversion mit Prüfsummen und Benchmark-Ergebnis speichern

**Checkpoint**: Erkennung erreicht die Zielwerte oder die Lücke ist benannt — erst dann Phase 4.

---

## Phase 4: US2 — Review wie Rayyan (P1)

- [X] T023 [US2] Mockup Review-Modus und Ganzbild (Artifact, hell + dunkel, Bild 013) → Go abwarten
- [X] T024 [P] [US2] `nkreview/review/queue.py`: Reihenfolgen (unsicher zuerst, räumlich, zufällig), Fortschritt + Tests
- [X] T025 [P] [US2] `nkreview/review/decisions.py`: Entscheidungen sofort in Review-Datei, rückgängig, Herkunft + Tests
- [X] T026 [US2] `nkreview/qt/review_mode.py` mit Tasten nach contracts/review-keys.md (Werkzeugleiste, drei Runden, Entscheidungsleiste am Kern; Runde 2 sucht blasse Kerne im Hintergrund: `nkreview/review/pale.py`)
- [X] T027 [US2] Ganzbild als Runde 3 im Hauptfenster (statt eigener `image_overview.py`): Kontrastansicht, Stift aktiv, offene Kandidaten orange, Enter schließt ab
- [ ] T028 [US2] Zeitmessung SC-003 (60 Kerne < 4 min) mit Finn an echten Bildern

---

## Phase 5: US3 — Zählen, klassifizieren, OD (P1)

- [X] T029 [US3] Klassenschema in `nkreview/study.py` (Vorlagen `pos_neg`, `ki67_4`) + Baustein classify mit Regel — erledigt: `nkreview/classes.py`, Schritt `classify`, Spalten class/n_<Klasse>/share_<Klasse>; Ki67-Grenzen 0,1/0,2/0,3 Platzhalter bis T031
- [X] T030 [US3] Zählung nur bestätigter Kerne in `nkreview/analysis.py`; Export je Kern und je Bild/Gruppe in `nkreview/export.py` — erledigt: `images.csv` (eine Zeile pro Bild, auch 0 Kerne), origin/decision je Kern, n_pale/n_drawn in summary.csv
- [ ] T031 [US3] OD-Schwelle positiv/negativ an Negativkontrolle festlegen (Finn liefert Kontrollbilder)

---

## Phase 6: US4 — Anpassen aus Zeichnungen (P2)

- [ ] T032 [US4] `nkreview/adapt/dataset.py`: bestätigte + gezeichnete Kerne → Trainingsbilder (verstärkt) + Masken
- [ ] T033 [US4] `nkreview/adapt/finetune.py`: Cellpose 3 `train_seg` im Nebenprozess, Fortschritt, Abbruch
- [ ] T034 [US4] `nkreview/adapt/compare.py`: neue gegen alte Version auf dem Prüfteil, nur besser übernehmen
- [ ] T035 [US4] Mockup + `nkreview/qt/adapt_dialog.py`

---

## Phase 7: US5 — Installer, Update, Lizenz wie ErysReview (P2)

- [ ] T036 [US5] Privates Repo `labbase` aus ErysReview-Dateien anlegen (theme, style, icons, display_adjust, settings_store, tasks, splash, whats_new, license, updater, update_*, uninstall, engine)
- [ ] T037 [US5] Per `git subtree` als `nkreview/base/` einbinden, App-Konfiguration (Name, Release-Repo, Schlüssel, Texte)
- [ ] T038 [US5] Eigenes Ed25519-Schlüsselpaar, ErysLizenz um ODReview erweitern
- [ ] T039 [US5] `tools/build_release.py`, `tools/publish_release.py`, Release-Repo, Installer macOS + Windows
- [ ] T040 [US5] Rechenteil-Paket für ODReview (PyTorch, Cellpose 3 + 4, InstanSeg, sklearn) mit Sperrdatei `tools/make_lock.py`
- [ ] T041 [US5] Durchlauf auf frischem Rechner: Installation < 20 min, Update < 2 min (SC-005)

---

## Phase 8: US6 — Studie als Ablauf einrichten, wie n8n (P2)

Mockup freigegeben 07.12.2026: Artifact „ODReview Studie als Workflow“
(https://claude.ai/artifact/UUctzaBZDjdHiMq8waYW4q). Reihenfolge: Datenmodell → Sprache → Editor →
Schritte → Einstellungen ausdünnen.

- [X] T042 [US6] Mockup Editor (Abzweige, Inspektor, Vorschau am Beispielbild, DE/EN, Treg-Ablauf) → Go
- [X] T051 [US6] `nkreview/pipeline/graph.py`: `edges`, Prüfung ohne Kreise und Pflicht-Eingaben, Migration Kette → Graph (Schema 3, Sicherung) + Tests in `tests/test_pipeline.py`
- [X] T052 [P] [US6] `contracts/node-contract.md` um objective, propose, merge, review, i0, unmix, Ein-/Ausgänge und „schnell / Vorschau“ ergänzen
- [X] T053 [P] [US6] Sprache: `nkreview/i18n.py` (Wörterbuch EN/DE, `tr()`, Wahl app-weit in app.json) + Test
- [X] T053b [US6] Schalter „Language“ in den ausgedünnten Einstellungen (mit T056); neue Fenster nutzen `tr()`, bestehende nach und nach
- [X] T054 [US6] Schritte als Knoten in `nkreview/pipeline/nodes/steps.py`: `objective` (Größengrenzen je Vergrößerung), `propose` (Parameter `model`: dab, instanseg_rgb, nuclei, instanseg), `merge` (Vertrauensreihenfolge unabhängig von der Zweigreihenfolge), `review` (Runden, Randabstand), `i0` (Vorschau setzt die Felder aufs Beispielbild; leer/−1 = wie in der Studie). Vorlage `two_stage` mit vier parallelen Vorschlägen. Referenzsatz: 013 und 016 geben mit `propose`×4 + `merge` + `check` dieselben Kandidaten, Merkmale und Kerne wie `detect` (276/131, 213/7); `measure` nach objective/review/i0 gleich `analyze()` (Test). `detect` bleibt für alte Studien, im Editor nicht mehr anbietbar
- [X] T054b [US6] Nachtrainiertes Cellpose-3-nuclei (Eingabe c_wide) als Modellwahl `nuclei_ft` im Schritt Propose; Messung Testteil: dab + nuclei_ft 186/207 dunkel, 30/40 blass, 163 falsch (two_stage heute 185, 28, 172). Nächster Schritt: Prüfmodell auf dab + nuclei_ft neu trainieren
- [X] T055 [US6] Vorschau am Beispielbild: `run(..., upto=)` in `nkreview/pipeline/runner.py` rechnet einen Knoten samt fehlender Vorgänger für ein Bild, mit Abbruch; Cache je Knoten und Parametern; jeder Schritt sieht nur seine Vorgänger, `ctx.all()` für parallele Zweige (Hintergrund-Thread kommt mit dem Editor T043)
- [X] T043 [US6] `nkreview/qt/pipeline_editor.py` auf QGraphicsScene: Knoten mit Anzahlen auf den Verbindungen, „+“ am Ausgang mit Suchliste, Inspektor rechts, Ausgabe unten, kein „Run all“, oben „Study setup“ mit „Done“ (offen: Parameter-Namen und Schritt-Beschreibungen noch englisch; Paletten-Leiste links aus dem Mockup fehlt, Hinzufügen nur über „+“)
- [X] T056 [US6] Einstellungen nach Mockup gegliedert: Studie (Allgemein mit Name, Sprache, Gruppen, Klassifizierung; Sidebar; Vorlagen), App (Darstellung), „Zieht in Studie einrichten um“ (Bilder und Namen, Segmentierung, I₀, Auswertung, je mit Ziel-Schritt)
- [X] T056b [US6] Die vier Umzugsseiten in die Inspektoren der Schritte Images, Objective/Propose, I₀ fields, Measure/Export verlegen und aus den Einstellungen löschen (mit T054) — erledigt: Seiten eingebettet, Einstellungen zeigen nur Allgemein, Seitenleiste, Vorlagen, Darstellung; Done speichert Ablauf und Einstellungen; Randabstand aus Review wirkt in der App. Offen: Texte der Seiten noch englisch
- [X] T057 [US6] Review-Runden aus dem Review-Knoten lesen (Runde 2 abschaltbar) in `nkreview/qt/app.py`: `rounds: 2` blendet Runde 2 aus, sucht keine blassen Kandidaten, Enter geht von Runde 1 zu Runde 3; ohne Review-Schritt 3 Runden wie bisher
- [X] T058 [US6] „Veraltet“: Ablaufänderung markiert betroffene Bilder, Review-Entscheidungen bleiben (FR-020) — erledigt: `Pipeline.fingerprint()`, `Review.workflow`, ⟲ in der Seitenleiste, Filter Outdated. Offen: Änderungen an Studien-Einstellungen (z. B. Kern-Ø) markieren nicht
- [ ] T044 [US6] Neue Studie aus Vorlage im Editor < 5 min (SC-007), Screenshots hell/dunkel, EN/DE

---

## Phase 8b: Treg FoxP3 auf derselben Plattform (P3)

- [ ] T059 Knoten `unmix`: Farbvektoren pro Studie, FoxP3-OD und Sprenkel-Kontrolle als Exportspalten, Haupt-OD Grau oder DAB (offene Prüfungen siehe Notiz „FoxP3 unmixing“)
- [ ] T060 Vorlage „Treg DAB FoxP3“ als Ablauf: Zellen, eine Review-Runde, I₀-Ring pro Zelle
- [ ] T061 Eigener Referenzsatz Treg (Finn annotiert) und Prüfmodell pro Studie (FR-027) — erst nach T062

---

## Phase 8c: Weitergabe, Reviewer, Prüfmodell pro Studie (P3)

- [ ] T062 [US6] Erkennungsversion pro Studie (`study.detector`), Zurückschalten auf eingebaut; Check-Inspektor zeigt sie; „Train for this study“ als „Coming soon“
- [ ] T063 [US8] `nkreview/package.py`: Export `.odrpkg` (Manifest, Auswahl, Anonymisieren) + Tests
- [ ] T064 [US8] Import: Vorschau, Versionsprüfung, Bilder neu verknüpfen, beide behalten / ersetzen / Reviews zusammenführen, nie still überschreiben + Tests
- [ ] T065 [US8] Paket-Dialoge nach Mockup
- [ ] T066 [US9] Entscheidungen pro Person in `nkreview/review/decisions.py` (`decisions_by`), Migration der bisherigen Liste + Tests
- [ ] T067 [US9] Reviewer-Liste, Prüfende pro Bild, Blindmodus, Verteilung; Reviewer beim Start wählen
- [ ] T068 [US9] Später: Übereinstimmung (κ), Abweichungsliste, Klärungsrunde der Leitung
- [ ] T069 Später: „Train for this study“ aus der Oberfläche (Stufe 1 + 2 als Knopf, Regeln: Mindestzahl fertiger Bilder, Warnung bei kleinem Testteil)

---

## Phase 9: US7 — Ansichten (P3)

- [ ] T045 [US7] Mockup Ansichten (Overlay nach Klasse, Heatmap OD, Galerie je Klasse, Vergleich Gruppen)
- [ ] T046 [P] [US7] Galerie je Klasse
- [ ] T047 [P] [US7] OD-Heatmap und Klassen-Overlay in `nkreview/qt/view.py`

---

## Phase 10: Abschluss

- [ ] T048 [P] Hilfe und „What's new“ (EN) in `nkreview/qt/help.py`
- [ ] T049 [P] Hell/Dunkel-Screenshots aller neuen Fenster
- [ ] T050 quickstart.md komplett durchspielen, Version 1.0.0

---

## Abhängigkeiten und Abarbeitung

- **Kritischer Pfad**: T001 → T006/T007 → T009 (Finn annotiert) → T010 → T014–T020 → T023–T027.
- Während Finn annotiert (T009), parallel: T011–T013 (Ablauf), T024/T025 (Review ohne Oberfläche), T036 (labbase).
- US5 (Installer) ist unabhängig von der Erkennung und kann jederzeit dazwischen laufen, sobald T002 erledigt ist.
- US6 (Ablauf) jetzt nach dem freigegebenen Mockup: T051 → T054 → T055 → T043 → T056; T052/T053 parallel.
- Phase 8b und 8c nach US6; T068 und T069 bewusst später.
- US7 erst, wenn US1–US3 im Alltag benutzt werden.

**MVP** = Phase 1–5: blasse Kerne werden gefunden, im Review bestätigt, gezählt und gemessen.
