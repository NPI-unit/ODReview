# Feature Specification: ODReview als Zellplattform

**Feature Branch**: `001-zellplattform`

**Created**: 2026-12-07

**Status**: Draft

**Input**: User description: „Die App umbauen: dieselbe Struktur und dasselbe Backend wie ErysReview
(Update, Installer, Lizenz, Beta …), aber für einen anderen Zweck. Manche zählen Zellen und
klassifizieren sie positiv/negativ, andere feiner, dazu OD. Bilder wie im Ordner `test`. Eine Studie
wird wie bei n8n als Ablauf aufgebaut (Import, Rechnen …). Plattform, auf der Zellen erkannt,
gezählt, gemessen und gelabelt werden, mit Ansichtsfunktionen, Installer, Update und sauberem
Setup. Im Kern eine saubere Erkennung der Kerne, auch der optisch hellen. Review wie bei Rayyan:
Kern für Kern durchgehen und bewerten, am Ende eines Bildes das ganze Bild sehen und fehlende
ergänzen, dann weiter. Zu Beginn selbst Kerne oder Zellen einzeichnen, und der Algorithmus passt
sich daran an.“

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Alle Kerne werden gefunden, auch die blassen (Priority: P1)

Eine Forscherin öffnet eine Studie mit Hellfeldbildern wie in `test` (C2C12, Ki67, 20×). Die App
schlägt für jedes Bild die Kerne vor: dunkle Ki67-positive ebenso wie blasse, ungefärbte. Zu jedem
Vorschlag sieht sie, wie sicher die App ist.

**Why this priority**: Ohne vollständige Erkennung ist jeder Positiv-Anteil falsch, weil der Nenner
fehlt. Alles andere baut darauf auf.

**Independent Test**: Den Referenzsatz durch die Erkennung schicken und gefundene Kerne sowie
falsche Vorschläge mit den Handannotationen vergleichen, ohne Oberfläche.

**Acceptance Scenarios**:

1. **Given** ein annotiertes Referenzbild, **When** die Erkennung läuft, **Then** werden mindestens
   so viele annotierte Kerne gefunden wie in SC-001 festgelegt, getrennt ausgewiesen für dunkle und
   blasse Kerne.
2. **Given** ein Bild mit Schmutz, Zelltrümmern und dichten Zellhaufen, **When** die Erkennung läuft,
   **Then** liegt die Zahl falscher Vorschläge unter der Grenze aus SC-002.
3. **Given** ein Bild ohne Zellen, **When** die Erkennung läuft, **Then** gibt es keinen oder fast
   keinen Vorschlag, und die App meldet das Bild als leer.

---

### User Story 2 - Review Kern für Kern, dann das ganze Bild (Priority: P1)

Der Reviewer geht die Vorschläge eines Bildes einzeln durch, ähnlich wie Abstracts in Rayyan: Ein
Kern steht groß und vergrößert in der Mitte, daneben das Original und die Kontrastansicht, darunter
die Entscheidung per Taste (z. B. positiv, negativ, kein Kern, unsicher). Nach dem letzten Kern
zeigt die App das ganze Bild mit allen Entscheidungen; dort zeichnet er übersehene Kerne nach oder
korrigiert Konturen. Danach geht es zum nächsten Bild.

**Why this priority**: Im Review entstehen die verlässlichen Daten und zugleich die Trainingsbeispiele
für US 4. Ohne schnellen Review bleibt die Erkennung ein Vorschlag ohne Ergebnis.

**Independent Test**: Ein Bild mit vorhandenen Vorschlägen vollständig reviewen, nur mit der
Tastatur, und prüfen, dass jede Entscheidung gespeichert ist und die Ganzbild-Ansicht folgt.

**Acceptance Scenarios**:

1. **Given** ein Bild mit Vorschlägen, **When** der Reviewer eine Entscheidungstaste drückt, **Then**
   wird die Entscheidung gespeichert und der nächste Kern erscheint.
2. **Given** der letzte Kern eines Bildes ist entschieden, **When** er weitergeht, **Then** erscheint
   das ganze Bild mit allen Entscheidungen und einer Aufforderung, fehlende Kerne einzuzeichnen.
3. **Given** ein irrtümlich entschiedener Kern, **When** er „zurück“ wählt, **Then** kann er die
   Entscheidung ändern, ohne andere zu verlieren.
4. **Given** ein Review wird unterbrochen, **When** die Studie später geöffnet wird, **Then** geht
   es beim ersten offenen Kern weiter.

---

### User Story 3 - Zählen, klassifizieren und OD messen (Priority: P1)

Für jeden bestätigten Kern misst die App die OD und schlägt eine Klasse vor. Die Studie legt das
Klassenschema fest: zweistufig (positiv/negativ) oder feiner (z. B. 0, 1+, 2+, 3+ oder eigene
Klassen). Der Export enthält pro Kern Klasse, OD und Herkunft (automatisch oder geändert) sowie pro
Bild, Proband und Gruppe die Zählungen und Anteile.

**Why this priority**: Das ist das Ergebnis, für das die Plattform gebraucht wird.

**Independent Test**: Für einen Satz bestätigter Kerne Export erzeugen und Zählungen, Anteile und OD
gegen eine Handrechnung prüfen.

**Acceptance Scenarios**:

1. **Given** eine Studie mit Schema positiv/negativ und OD-Schwelle, **When** Kerne bestätigt sind,
   **Then** zeigt die Zusammenfassung Anzahl, Positiv-Anteil und mittlere OD pro Gruppe.
2. **Given** ein feineres Schema mit vier Klassen, **When** der Reviewer Klassen vergibt, **Then**
   erscheinen alle vier Klassen in Export und Zusammenfassung.
3. **Given** ein Kern wird nachträglich gezeichnet, **When** die OD berechnet wird, **Then** ändern
   sich die OD-Werte anderer Kerne desselben Bildes nicht.

---

### User Story 4 - Die Erkennung lernt aus eigenen Zeichnungen (Priority: P2)

Zu Beginn einer neuen Bildart (andere Zelllinie, Färbung, Vergrößerung) zeichnet die Forscherin auf
einigen Bildern Kerne oder Zellen selbst ein oder korrigiert Vorschläge. Die App passt die Erkennung
daran an und zeigt vorher und nachher, wie viele Kerne auf zurückgehaltenen Bildern gefunden werden.
Sie entscheidet, ob die angepasste Version für die Studie gilt.

**Why this priority**: Macht die Plattform für neue Bildarten nutzbar, setzt aber Review (US 2) und
Referenzmessung (US 1) voraus.

**Independent Test**: Mit Annotationen aus einem Teil der Bilder anpassen und auf zurückgehaltenen
Bildern messen, ob die Erkennung besser wird.

**Acceptance Scenarios**:

1. **Given** mindestens die in den Annahmen genannte Zahl eingezeichneter Kerne, **When** die
   Anpassung startet, **Then** läuft sie auf dem Laborrechner durch und meldet die Dauer vorab.
2. **Given** eine fertige Anpassung, **When** sie auf zurückgehaltenen Bildern schlechter abschneidet
   als die bisherige Erkennung, **Then** schlägt die App vor, die bisherige zu behalten.
3. **Given** eine übernommene Anpassung, **When** exportiert wird, **Then** nennt der Export, welche
   Erkennungsversion jeden Kern gefunden hat.

---

### User Story 5 - Installieren, aktualisieren, lizenzieren wie ErysReview (Priority: P2)

Ein Labor installiert die App per Doppelklick von einem Stick oder Download, mit Lizenzdatei. Neue
Versionen erscheinen als Hinweis, werden nach Klick geladen, geprüft und beim nächsten Start
eingesetzt. Labore mit Beta-Lizenz können Betas erhalten. Eine abgelaufene Lizenz lässt Ansehen und
Export weiter zu.

**Why this priority**: Nötig, sobald andere Labore die App nutzen; für die eigene Arbeit nicht
zuerst.

**Independent Test**: Auf einem frischen Rechner installieren, eine Testversion als Update anbieten
und prüfen, dass Studien und Einstellungen danach unverändert sind.

**Acceptance Scenarios**:

1. **Given** ein Rechner ohne Python-Umgebung, **When** der Installer läuft, **Then** startet die App
   danach ohne weitere Schritte.
2. **Given** eine neuere Version im Release-Kanal, **When** das Labor „Install now“ wählt, **Then**
   wird sie geprüft (Signatur) und beim nächsten Start eingesetzt; bei einem Fehler startet die alte.
3. **Given** eine ErysReview-Lizenz, **When** sie in ODReview eingegeben wird, **Then** wird sie
   abgelehnt (und umgekehrt).

---

### User Story 6 - Studie als Ablauf einrichten, wie in n8n (Priority: P2)

Beim Anlegen oder Ändern einer Studie sieht die Forscherin den Ablauf als verbundene Schritte mit
Abzweigen, z. B. Images → Objective → Contrast → drei Vorschlagsgeber parallel → Merge → Check →
Review → I₀ fields → Measure OD → zwei Exporte. Der Ablauf dient nur dem **Einrichten**: verarbeitet
wird weiter im Review-Fenster. Sie wählt eine Vorlage, fügt über das „+“ an einem Ausgang Schritte
oder Abzweige hinzu, stellt jeden Schritt rechts im Inspektor ein und prüft rechenintensive
Schritte mit „Vorschau am Beispielbild“. Was im Ablauf steht, steht nicht mehr in den
Einstellungen; dort bleiben nur Name, Sprache, Vorlage, Gruppen, Sidebar und Anzeige.
Mockup: Artifact „ODReview Studie als Workflow“ (freigegeben am 07.12.2026).

**Why this priority**: Macht die Plattform für andere Projekte nutzbar (z. B. Treg FoxP3 mit
Zellen statt Kernen) und ersetzt die verstreuten Einstellungsseiten.

**Independent Test**: Eine Studie nur über den Ablauf anlegen, einen Abzweig hinzufügen, an einem
Schritt die Vorschau am Beispielbild laufen lassen und prüfen, dass Review und Export dem Ablauf
folgen.

**Acceptance Scenarios**:

1. **Given** eine Vorlage „Ki67 positiv/negativ“, **When** die Studie angelegt wird, **Then** ist der
   Ablauf vollständig, ohne einen Parameter anzufassen.
2. **Given** ein Schritt mit fehlender Eingabe, **When** die Studie geöffnet werden soll, **Then**
   markiert die App den Schritt und öffnet die Studie nicht.
3. **Given** ein geänderter Ablauf in einer Studie mit fertigen Ergebnissen, **When** gespeichert
   wird, **Then** zeigt die App, welche Bilder neu gerechnet werden müssen, und behält die
   bisherigen Review-Entscheidungen.
4. **Given** der Schritt Contrast ist gewählt, **When** „Vorschau am Beispielbild“ gedrückt wird,
   **Then** rechnet die App nur dieses eine Bild, zeigt Fortschritt und Abbruch und danach das
   Ergebnis unten im Ablauf; keine Studie wird verarbeitet.

---

### User Story 8 - Studie als Paket weitergeben (Priority: P3)

Die Forscherin exportiert eine Studie als eine Datei (Ablauf, Einstellungen, Reviews, Erkennungs-
version und Modelle, wahlweise die Bilder, Namen wahlweise anonymisiert) und eine Kollegin
importiert sie: sie sieht vorher den Inhalt, verknüpft fehlende Bilder neu und wählt bei einer
schon vorhandenen Studie „beide behalten“, „ersetzen“ oder „Reviews zusammenführen“.

**Independent Test**: Referenzstudie ohne Bilder exportieren, auf einem zweiten Benutzerkonto
importieren, Bilder neu verknüpfen und prüfen, dass Review-Stand und Export gleich sind.

---

### User Story 9 - Mehrere Reviewer (Priority: P3)

Eine Studie hat eine Liste von Reviewern mit Rolle (Reviewer, Leitung). Einstellbar: wie viele
Reviewer jedes Bild prüfen, Blindmodus (die Entscheidungen der anderen sind nicht sichtbar) und
Verteilung (Bilder aufteilen oder alle prüfen alles). Jede Person hat ihre eigenen Entscheidungen.
Übereinstimmung (Cohens/Fleiss' κ), Liste der Abweichungen und Klärungsrunde der Leitung kommen
**später**.

**Independent Test**: Zwei Reviewer prüfen dasselbe Bild blind; beide Entscheidungslisten bleiben
getrennt erhalten, keine überschreibt die andere.

---

### User Story 7 - Ansichten zum Prüfen (Priority: P3)

Zum Prüfen gibt es Ansichten: Original, Kontrastansicht (lokal angepasst), OD-Karte, DAB-Kanal,
Konturen und Klassen ein-/ausblendbar, Helligkeit und Kontrast der Anzeige.

**Why this priority**: Teile davon (Kontrastansicht) werden schon für US 2 und US 4 gebraucht und
dort mitgebaut; der Rest ist Komfort.

**Independent Test**: Jede Ansicht auf einem Testbild öffnen und prüfen, dass Messwerte gleich bleiben.

**Acceptance Scenarios**:

1. **Given** die Kontrastansicht ist an, **When** ein Kern gemessen wird, **Then** ist seine OD
   dieselbe wie in der Originalansicht.

---

### Edge Cases

- Sehr dunkle Kerne direkt neben blassen: Die dunklen dürfen die Kontrastverstärkung der blassen
  nicht überdecken.
- Dünn besiedelte Bilder, deren Hintergrund nur Rauschen ist: Kontrastverstärkung darf dort keine
  Scheinkerne erzeugen.
- Sich berührende oder überlappende Kerne, Mitosen, Zelltrümmer, Kristalle, Kratzer.
- Bilder mit anderer Vergrößerung oder Pixelgröße in derselben Studie (Objektiv steht in der Datei).
- Ein Bild ganz ohne Kerne; ein unscharfes oder überbelichtetes Bild.
- Abbruch mitten in einer Berechnung oder einem Review; Studienordner auf externem Laufwerk, das
  getrennt wird.
- Studien und Review-Dateien aus ODReview 0.11 und älter.

## Requirements *(mandatory)*

### Functional Requirements

**Erkennung**
- **FR-001**: Die App MUSS in Hellfeldbildern Kerne vorschlagen, dunkle (gefärbte) und blasse
  (ungefärbte) in einem Lauf.
- **FR-002**: Die App MUSS zu jedem Vorschlag einen Sicherheitswert führen und Vorschläge unter einer
  einstellbaren Grenze als „unsicher“ kennzeichnen.
- **FR-003**: Die App MUSS die Erkennung gegen einen annotierten Referenzsatz auswerten können und
  dabei gefundene Kerne, falsche Vorschläge und Konturgüte getrennt für dunkle und blasse Kerne
  ausgeben.
- **FR-004**: Die App MUSS Kontrastverstärkung nur für Erkennung und Anzeige verwenden, nie für
  Messwerte.

**Review**
- **FR-005**: Die App MUSS einen Review-Modus bieten, der Vorschläge eines Bildes einzeln zeigt
  (vergrößert, Original und Kontrastansicht) und Entscheidungen per Taste annimmt.
- **FR-006**: Die Entscheidungen MÜSSEN mindestens „Klasse des Schemas“, „kein Kern“ und „unsicher“
  umfassen; „zurück“ und Rückgängig MÜSSEN möglich sein.
- **FR-007**: Nach dem letzten Vorschlag eines Bildes MUSS die App das ganze Bild mit allen
  Entscheidungen zeigen und das Einzeichnen fehlender Kerne sowie das Korrigieren von Konturen
  erlauben, bevor es zum nächsten Bild geht.
- **FR-008**: Die App MUSS den Review-Fortschritt pro Bild und Studie speichern und an der
  Unterbrechungsstelle fortsetzen.
- **FR-009**: Die Reihenfolge der Vorschläge im Review MUSS wählbar sein (z. B. unsichere zuerst,
  räumlich, zufällig).

**Zählen, Klassifizieren, Messen**
- **FR-010**: Jede Studie MUSS ein Klassenschema haben (Vorlage zweistufig, Vorlage vierstufig, eigene
  Klassen mit Namen, Taste und Farbe).
- **FR-011**: Die App MUSS für jeden Kern die OD am Originalbild bestimmen, mit festen I₀-Feldern pro
  Bild oder Zelle, und eine Klasse vorschlagen (z. B. über OD-Schwellen).
- **FR-012**: Nur bestätigte Kerne DÜRFEN in Zählungen und Zusammenfassungen eingehen.
- **FR-013**: Der Export MUSS pro Kern Klasse, Herkunft der Klasse (vorgeschlagen, bestätigt,
  geändert), OD-Werte, Kontur, Erkennungsversion und Ablauf enthalten, dazu Zusammenfassungen pro
  Bild, Proband, Gruppe und Zeitpunkt.

**Anpassen aus Zeichnungen**
- **FR-014**: Die App MUSS aus eingezeichneten, bestätigten und verworfenen Kernen eine angepasste
  Erkennung erzeugen können, auf dem Laborrechner ohne Internet.
- **FR-015**: Vor Übernahme MUSS die App die angepasste mit der bisherigen Erkennung auf
  zurückgehaltenen Bildern vergleichen und das Ergebnis zeigen.
- **FR-016**: Angepasste Erkennungen MÜSSEN versioniert und zur bisherigen zurückschaltbar sein.

**Studie als Ablauf**
- **FR-017**: Eine Studie MUSS als Ablauf aus Schritten mit Verbindungen gespeichert sein (Graph,
  Abzweige und Zusammenführungen erlaubt, keine Kreise), jeder Schritt mit Typ, Version und
  Parametern.
- **FR-018**: Die App MUSS Ablauf-Vorlagen mitbringen (mindestens Ki67 positiv/negativ für Kerne und
  OD ganzer Zellen wie bisher) und eigene Vorlagen speichern lassen.
- **FR-019**: Ein Ablauf-Editor MUSS die Schritte mit Verbindungen und Anzahlen zeigen, Schritte
  und Abzweige über das „+“ an einem Ausgang hinzufügen, einstellen und entfernen lassen.
  Schnelle Schritte (Images, Objective, Merge) aktualisieren sich sofort und haben keinen Knopf;
  rechenintensive (Contrast, Vorschlagsgeber, Check, I₀ fields, Measure, Export) bieten
  „Vorschau am Beispielbild“ mit Fortschritt und Abbruch. Der Editor verarbeitet nie die ganze
  Studie (kein „Run all“).
- **FR-019a**: Was im Ablauf eingestellt wird (Ordner, Dateinamen, Vergrößerungen, Erkennung,
  Review-Runden, Randabstand, I₀, Messung, Export), DARF NICHT zusätzlich in den Einstellungen
  stehen. Die Einstellungen der Studie enthalten nur Name, Sprache, Vorlage, Gruppen, Sidebar und
  Anzeige.
- **FR-019b**: Review-Runden MÜSSEN pro Studie wählbar sein (z. B. Treg: eine Runde, ohne Runde
  für blasse Kerne).
- **FR-019c**: Ein Schritt „Unmix“ MUSS Farbvektoren pro Studie trennen (z. B. FoxP3 türkis von
  DAB) und weitere OD-Spalten liefern, ohne die Haupt-OD zu ändern.
- **FR-020**: Ändert sich ein Ablauf, MUSS die App betroffene Ergebnisse als veraltet markieren und
  Review-Entscheidungen behalten.

**Verteilung und Betrieb**
- **FR-021**: Installation, Update (mit Signaturprüfung und Rückfall), Beta-Kanal, Lizenz mit
  Nur-Lesen nach Ablauf und Deinstallation MÜSSEN sich wie in ErysReview verhalten.
- **FR-022**: Lizenzen von ODReview und ErysReview DÜRFEN einander nicht freischalten.
- **FR-023**: Die App MUSS Studien und Review-Dateien von ODReview 0.11 lesen und migrieren, mit
  Sicherung vorher.
- **FR-024**: Die App MUSS hell und dunkel nutzbar sein. Die Oberfläche MUSS zwischen Englisch
  (Standard) und Deutsch umschaltbar sein; alle Oberflächentexte kommen aus einem Wörterbuch.

**Weitergabe, Reviewer, eigene Prüfmodelle**
- **FR-025**: Eine Studie MUSS sich als eine Paketdatei exportieren lassen (Ablauf und
  Einstellungen immer; Reviews, Erkennungsversion und Modelle, Bilder wählbar; Reviewer-Namen
  wahlweise anonymisiert) und importieren lassen (Inhalt vorher zeigen, fehlende Bilder neu
  verknüpfen, Versionsprüfung, bei vorhandener Studie: beide behalten, ersetzen oder Reviews
  zusammenführen). Beim Import wird nie etwas ohne Rückfrage überschrieben.
- **FR-026**: Eine Studie MUSS mehrere Reviewer mit Rolle haben können; Entscheidungen MÜSSEN pro
  Person gespeichert werden und dürfen einander nicht überschreiben. Prüfende pro Bild, Blindmodus
  und Verteilung MÜSSEN einstellbar sein. Übereinstimmungsmaße und Klärungsrunde: später.
- **FR-027**: Jede Studie MUSS ihre eigene Erkennungsversion (Prüfmodell) haben können, mit
  Zurückschalten auf die eingebaute. „Für diese Studie trainieren“ (aus fertigen Bildern, Vergleich
  auf Testbildern, Übernahme nur wenn besser) wird im Editor gezeigt und als „Bald verfügbar“
  markiert, bis es gebaut ist.

### Key Entities *(include if feature involves data)*

- **Studie**: Name, Sprache, Ablauf, Klassenschema, Gruppen, Reviewer, Erkennungsversion; besitzt
  Bilder (Ordner und Dateinamen-Schema stehen im Schritt Images).
- **Ablauf**: Schritte mit Typ, Version und Parametern plus Verbindungen (Graph ohne Kreise); aus
  Vorlage oder eigen.
- **Reviewer**: Name, Rolle (Reviewer, Leitung); eigene Entscheidungsliste je Bild.
- **Paket**: eine Datei mit Manifest (App-Version, Inhalt), Studie, wahlweise Reviews, Modelle,
  Bilder.
- **Bild**: Datei, Metadaten aus Name und Datei (Proband, Gruppe, Zeitpunkt, Objektiv, Pixelgröße),
  Status (neu, gerechnet, im Review, fertig).
- **Kern (Objekt)**: Kontur, Herkunft (Modell, gezeichnet), Sicherheitswert, Messwerte, Klasse,
  Entscheidung mit Zeitpunkt und Person.
- **Klassenschema**: Klassen mit Name, Taste, Farbe und optionaler OD-Regel.
- **Erkennungsversion**: Modelle, Vorverarbeitung, Prüfstufe, Herkunft der Trainingsdaten, Ergebnis
  am Referenzsatz.
- **Referenzsatz**: Bilder mit vollständigen Handannotationen, getrennt nach Zweck (Anpassen,
  Prüfen).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Auf dem Prüfteil des Referenzsatzes werden mindestens 95 % der dunklen und 90 % der
  blassen Kerne vorgeschlagen.
- **SC-002**: Höchstens 1 falscher Vorschlag auf 4 echte Kerne, gemittelt über den Prüfteil.
- **SC-003**: Ein Bild mit 60 Vorschlägen ist im Review-Modus in unter 4 Minuten vollständig
  entschieden (Median über erfahrene Nutzer).
- **SC-004**: Gleiche Bilder und Einstellungen liefern bei zwei Läufen identische OD-Werte; das
  Einzeichnen eines Kerns ändert keine OD anderer Kerne.
- **SC-005**: Nach dem Einzeichnen von etwa 500 Kernen einer neuen Bildart werden auf
  zurückgehaltenen Bildern mehr Kerne gefunden als vorher, bei nicht mehr falschen Vorschlägen.
- **SC-006**: Installation auf einem frischen Rechner in unter 20 Minuten ohne Hilfe; ein Update ohne
  neue Pakete in unter 2 Minuten, ohne Verlust von Studien oder Einstellungen.
- **SC-007**: Eine neue Studie aus einer Vorlage ist in unter 5 Minuten angelegt und läuft.

## Assumptions

- ODReview wird im bestehenden Repository umgebaut, nicht neu angelegt; der Name bleibt.
- Die geteilte Basis mit ErysReview wird als Ordner in beide Apps übernommen (Vorschlag vom
  04.12.2026), nicht als installiertes Paket.
- Der Ablauf darf Abzweige haben (Entscheidung 07.12.2026 nach dem Mockup); er dient nur dem
  Einrichten, verarbeitet wird im Review-Fenster.
- Zum Anpassen reichen anfangs etwa 500 Kerne aus 8–10 Bildern (Test vom 04.12.2026: 50–85 Kerne
  brachten bereits weniger Fehlvorschläge).
- Grundlage der Erkennung sind die am 03./04.12.2026 getesteten Bausteine: lokal angepasste
  Kontrastverstärkung, Cellpose `nuclei` und weitere Modelle als Vorschläge, ein Prüfmodell als
  zweite Stufe.
- Mehrere Reviewer pro Bild werden gespeichert (US9); Übereinstimmungsmaße wie in ErysReview
  kommen später.
- Windows wird unterstützt wie in ErysReview.
