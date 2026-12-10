# Feature Specification: Pro-Layout mit andockbaren Bereichen, ⌘K-Suche und Workflow im Hauptfenster

**Feature Branch**: `002-pro-layout`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: „Qt (PySide6), Pro-Layout passt. Fensterbereiche verschieben und eigene
Fenster machen ist super, und es soll wieder möglich sein, einen Bereich als Tab zurück ins Fenster
zu holen. Die Suchfunktion mit ⌘K ist mega. Den Workflow mit einbauen. Es soll nicht zu
unübersichtlich werden.“

Grundlage: Live-Demo `docs/mockups/qt_look_demo.py` (gewählt: Layout „Pro“, Stil „Fusion + style.py“)
und das Interview vom 2026-12-09 (Entscheidungen E1–E12 unten).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bereiche frei anordnen und zurückholen (Priority: P1)

Der Reviewer zieht das Bild auf den zweiten Bildschirm, um es groß zu sehen, und behält Bilderliste
und Inspektor im Hauptfenster. Später zieht er das Bild wieder zurück, wo es als Tab neben dem
Workflow einrastet. Beim nächsten Start ist alles dort, wo er es gelassen hat.

**Why this priority**: Das ist der Kern des Wunsches und die Grundlage für US 2 und US 3.

**Independent Test**: Jeden der vier Bereiche herausziehen, als eigenes Fenster benutzen, als Tab
zurückholen, App neu starten, „Layout zurücksetzen“.

**Acceptance Scenarios**:

1. **Given** das Hauptfenster in Grundanordnung, **When** der Reviewer den Tab „Bild“ aus dem
   Fenster zieht, **Then** wird das Bild ein eigenes Fenster (auch in Mission Control sichtbar) und
   nimmt seine Werkzeuge mit (Werkzeugleiste, Ansicht, geteilte Ansicht, Runden, Banner).
2. **Given** ein herausgezogener Bereich, **When** er ihn auf die Mitte des Hauptfensters zieht,
   **Then** rastet er dort als Tab ein.
3. **Given** ein Bereich auf einem zweiten Bildschirm, **When** die App ohne diesen Bildschirm startet,
   **Then** liegt der Bereich wieder sichtbar im Hauptfenster.
4. **Given** eine beliebige Anordnung, **When** „Ansicht → Layout zurücksetzen“, **Then** gilt wieder
   die Grundanordnung.

---

### User Story 2 - Alles per ⌘K finden (Priority: P1)

Der Reviewer drückt ⌘K und tippt „026“, „export“, „durchmesser“ oder ein Wort aus einer Notiz und
springt direkt dorthin.

**Why this priority**: Die schnellste Bedienung für alles, was nicht auf einer Taste liegt; macht die
App mit vielen Funktionen übersichtlich, ohne neue Knöpfe.

**Independent Test**: Für jede der vier Gruppen einen Begriff suchen und das Ziel prüfen, deutsch und
englisch, mit einem Tippfehler.

**Acceptance Scenarios**:

1. **Given** eine geöffnete Studie, **When** ⌘K und „export“, **Then** stehen die Export-Befehle mit
   Tastenkürzel oben; Enter führt den ersten aus.
2. **Given** ⌘K, **When** „durchmesser“ oder „diameter“, **Then** öffnet Enter den Workflow-Tab, wählt
   den Schritt mit dieser Einstellung und setzt den Fokus in ihr Feld.
3. **Given** eine Notiz „Doppelkern?“ an einem Kern in Bild 029, **When** ⌘K und „doppel“, **Then**
   springt Enter zu Bild 029, wählt den Kern und öffnet den Reiter Notes.

---

### User Story 3 - Workflow neben dem Bild bearbeiten (Priority: P2)

Die Forscherin öffnet den Tab „Workflow“, ändert einen Schritt und sieht die Vorschau am
Beispielbild, ohne dass das Review blockiert ist. Erst „Übernehmen“ macht die Änderung gültig.

**Why this priority**: Ersetzt das heutige blockierende Dialogfenster; baut auf US 1 auf.

**Independent Test**: Workflow ändern, Bild-Tab weiter benutzen, Übernehmen bzw. Verwerfen, App mit
offenem Entwurf schließen, Absturz simulieren.

**Acceptance Scenarios**:

1. **Given** ungespeicherte Änderungen im Workflow, **When** der Reviewer im Bild-Tab arbeitet,
   **Then** gilt dort weiter der alte Workflow, und der Workflow-Tab zeigt „n Änderungen nicht
   übernommen“ mit Übernehmen und Verwerfen.
2. **Given** ein offener Entwurf, **When** Studie wechseln oder App schließen, **Then** fragt die App
   „Übernehmen / Verwerfen / Abbrechen“.
3. **Given** ein Absturz mit offenem Entwurf, **When** die Studie wieder geöffnet wird, **Then** bietet
   der Workflow-Tab „Wiederherstellen / Verwerfen“ an.

---

### User Story 4 - Einmal gerechnet ist fest (Priority: P2)

Wie in ErysReview: Ein Bild wird einmal gerechnet, und das Ergebnis bleibt, auch wenn sich der
Workflow später ändert. Neu gerechnet wird nur auf ausdrücklichen Wunsch.

**Independent Test**: Workflow übernehmen und prüfen, dass fertige Bilder unverändert bleiben und
nur ⟲ zeigen; ein bearbeitetes Bild neu rechnen und Warnung, Zurücksetzen und Sicherung prüfen.

**Acceptance Scenarios**:

1. **Given** ein übernommener neuer Workflow, **When** die Studie weiterläuft, **Then** werden nur
   noch nie gerechnete Bilder mit dem neuen Workflow gerechnet; fertige Bilder ändern sich nicht und
   zeigen still ⟲.
2. **Given** ein Bild mit Entscheidungen, **When** „Neu rechnen“ im Rechtsklick-Menü (einzeln oder für
   eine Auswahl), **Then** warnt die App mit der Zahl der Entscheidungen und Notizen, setzt nach
   Bestätigung Entscheidungen, Kern-Notizen und Runden zurück, behält Bild-Notiz und
   Kommentar-Kreise und legt die alte Review-Datei als Sicherung ab.

### Edge Cases

- QtAds fehlt oder lässt sich nicht laden → die App startet mit QDockWidget (gleiche vier Bereiche,
  herausgezogene Bereiche sind dann Hilfsfenster).
- Gespeicherte Anordnung gehört zu einer älteren App-Version oder ist kaputt → Grundanordnung.
- Workflow-Tab herausgezogen und Hauptfenster geschlossen → App schließt mit der Entwurfsfrage.
- ⌘K ohne geöffnete Studie → nur Befehle.
- Neu rechnen einer Auswahl mit fertigen und offenen Bildern → eine Warnung für alle mit Entscheidungen.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001** Genau vier Bereiche: Bild, Workflow, Bilderliste, Inspektor (E1). Cell, List und Notes
  bleiben Reiter im Inspektor und werden keine eigenen Bereiche.
- **FR-002** Jeder Bereich lässt sich herausziehen (eigenes Fenster), an andere Kanten andocken und
  als Tab zu einem anderen Bereich legen; Bild und Workflow liegen anfangs als Tabs in der Mitte (E1, E5).
- **FR-003** Andocken mit Qt Advanced Docking System (PySide6-QtAds), fest gepaart mit der
  PySide6-Version; Rückfall auf QDockWidget, wenn QtAds fehlt (E5, E11).
- **FR-004** Eine Anordnung für die ganze App, gespeichert beim Schließen, wiederhergestellt beim
  Start; Bereiche außerhalb aller Bildschirme kommen zurück ins Hauptfenster; „Layout zurücksetzen“ (E4).
- **FR-005** Obere Leiste: Studie und Bild, ⌘K-Suche, „Confirm image“, Einstellungen. Statusleiste:
  Fortschritt der Studie, Kerne und Bestätigte, Zoom (E6).
- **FR-006** Was nur das Bild betrifft, liegt im Bild-Bereich und wandert mit ihm (E6).
- **FR-007** Der Inspektor gehört nur zum Bild. Der Workflow hat seinen eigenen Schritt-Inspektor im
  eigenen Bereich; eingebettete Einstellungsseiten sind einspaltig und scrollen (E7).
- **FR-008** ⌘K öffnet eine Suche über Befehle, Bilder, Einstellungen und Notizen (Kern-Notizen,
  Bild-Notiz, Kommentar-Kreise), gruppiert, deutsch und englisch, unscharf, zuletzt benutzte oben (E3).
- **FR-009** Workflow-Änderungen sind ein Entwurf mit Übernehmen/Verwerfen; Frage beim Wechseln und
  Schließen; Sicherung nur zur Rettung nach Absturz (E2, E8).
- **FR-010** Einmal gerechnet ist fest; ein neuer Workflow gilt nur für noch nie gerechnete Bilder und
  ausdrücklich neu gerechnete; ⟲ und der Filter „Outdated“ bleiben als stiller Hinweis (E9).
- **FR-011** Neu rechnen (einzeln oder Auswahl) setzt nach Warnung Entscheidungen, Kern-Notizen und
  Runden zurück, behält Bild-Notiz und Kommentar-Kreise und sichert die alte Review-Datei (E10).
- **FR-012** Alle neuen Texte über `tr()` mit deutschem Eintrag; Farben nur aus `style.py`; jede
  Ansicht hell und dunkel geprüft; kein „ · “ als Trenner.

### Key Entities

- **Layout**: gespeicherter Zustand der Bereiche (QtAds-State + Version), app-weit.
- **Workflow-Entwurf**: Kopie der Pipeline und der eingebetteten Einstellungen, Zahl der Änderungen,
  Rettungsdatei neben der Studie.
- **Suchtreffer**: Gruppe, Text (DE/EN), Ziel (Aktion, Bild, Schritt + Feld, Bild + Kern/Kreis).

## Success Criteria *(mandatory)*

- **SC-001** Jeder Bereich lässt sich in höchstens zwei Handgriffen herausziehen und als Tab zurückholen.
- **SC-002** ⌘K bis zum Ziel in unter 3 Sekunden für die Beispiele aus US 2, auch mit einem Tippfehler.
- **SC-003** Ein Workflow-Wechsel verändert kein fertiges Bild (Test: Review-Dateien vor und nach
  „Übernehmen“ bytegleich).
- **SC-004** Ohne QtAds startet die App und alle Tests laufen.
- **SC-005** Nach „Layout zurücksetzen“ sieht das Fenster aus wie die Grundanordnung im Entwurf.

## Decisions (Interview 2026-12-09)

| # | Entscheidung |
|---|---|
| E1 | Vier Bereiche: Bild, Workflow, Bilderliste, Inspektor |
| E2 | Workflow-Änderungen als Entwurf mit Übernehmen/Verwerfen |
| E3 | ⌘K: Befehle, Bilder, Einstellungen, Notizen |
| E4 | Eine Anordnung für die App, kein Layout pro Studie, keine benannten Layouts |
| E5 | QtAds statt QDockWidget |
| E6 | Bild-Werkzeuge wandern mit dem Bild-Bereich; obere Leiste nur für Allgemeines |
| E7 | Workflow mit eigenem Schritt-Inspektor; Inspektor-Bereich nur fürs Bild |
| E8 | Offener Entwurf: Frage beim Schließen, Rettung nur nach Absturz |
| E9 | Einmal gerechnet ist fest (wie ErysReview); Neu rechnen nur ausdrücklich |
| E10 | Neu rechnen setzt zurück, mit Warnung und Sicherung |
| E11 | PySide6 und QtAds fest gepaart (6.11.2 ↔ QtAds 5.1.1), Rückfall QDockWidget |
| E12 | Eigenes Feature 002; Reihenfolge: Entwurf → Gerüst → ⌘K → Workflow-Tab → Neu rechnen |

## Assumptions

- Herausgezogene Bereiche öffnen auf dem Bildschirm, auf dem sie losgelassen werden.
- Die Grundanordnung entspricht dem Entwurf im Canvas (Seite „Pro layout“).
- Tastenkürzel bleiben wie heute; ⌘K ist neu und frei (K allein bleibt Kontrastansicht).
