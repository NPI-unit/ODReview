# Research: ODReview als Zellplattform

Grundlage: Tests vom 03. und 04.12.2026 an den Bildern in `~/Desktop/test` (C2C12 Ki67, 20×),
Vergleich mit ErysReview 18.5.0-beta4. Zahlen aus Bild 013 mit 67 von Hand markierten blassen
Kernen; ein Bild, daher nur Richtwerte.

## R1 Erkennung blasser Kerne

- **Decision**: Zwei Stufen. Stufe 1: Kontrastverstärkung „entrauscht und lokal angepasst“
  (Hintergrund abziehen, dunkle Objekte ausklammern, auf lokale Streuung normieren, Rauschen
  glätten), dann mehrere Vorschlagsgeber: Cellpose 3 `nuclei` auf dem invertierten Bild, InstanSeg,
  optional `cyto3` und `cpdino-vitb`. Vorschläge werden über ihre Überlappung zusammengeführt.
  Stufe 2: ein Prüfmodell (Entscheidungsbäume auf Form-, Helligkeits- und Randmerkmalen plus der
  Zahl übereinstimmender Modelle) sortiert Fehlvorschläge aus.
- **Rationale**: `nuclei` allein mit fester Verstärkung: 58/67 gefunden, 30 andere; lokal angepasst:
  66/67, 54 andere; entrauscht und lokal angepasst mit Prüfmodell: 62/67, 29 andere; Prüfmodell auf
  Vorschlägen von 5 Modellen: 56/67, 15 andere. Ohne Verstärkung findet `cpsam_v2` nur 2/67.
- **Alternatives considered**: nur InstanSeg (41/67); Hough-Kreise, LoG, Radial-Symmetrie (viele
  Fehlvorschläge, keine Konturen); CLAHE (66/67, aber 94 andere); `cpdino-vitb` allein (50/67,
  braucht viel Speicher); eigenes Modell von null (zu viele Annotationen nötig).
- **Grenze**: In dünn besiedelten Bildern verstärkt jede Anpassung vor allem das Rauschen. Die
  Plattform soll das nicht verstecken: Unsicherheit anzeigen, Review entscheidet.

## R2 Anpassen aus Zeichnungen

- **Decision**: Cellpose 3 `nuclei` nachtrainieren (im Rechenteil, auf dem Laborrechner), Eingabe
  ist dieselbe Kontrastverstärkung wie in der Erkennung; das Prüfmodell wird aus allen
  Review-Entscheidungen neu gelernt. Übernahme nur nach Vergleich auf zurückgehaltenen Bildern.
- **Rationale**: Test vom 04.12.: 100 Epochen auf 50–85 Kernen dauerten ~2 min auf einem M3;
  Fehlvorschläge sanken von 31 auf 12 bei 54 statt 58 gefundenen. Das Prüfmodell braucht keine
  Grafikkarte.
- **Alternatives considered**: `cpsam`/`cpdino` nachtrainieren (8 GB reichen nicht, gemietete GPU
  nötig); nur Prüfmodell ohne Nachtraining (schwächer bei Kernen, die kein Modell vorschlägt).

## R3 Referenzsatz

- **Decision**: 12–15 Bilder aus mindestens 3 Experimenttagen, Mischung aus dicht und dünn
  besiedelt; jeder Kern von Hand umrandet (Kontrastansicht + Zeichenwerkzeug), getrennt in
  Anpassungsteil (2/3) und Prüfteil (1/3). Der Prüfteil wird nie zum Einstellen benutzt.
- **Rationale**: Grundsatz I; die bisherige Annotation (Mittelpunkte in einem Bild) war nach dem
  Ansehen von Ergebnissen entstanden und daher voreingenommen.
- **Aufwand**: geschätzt 3–4 Stunden Zeichnen.

## R4 Geteilte Basis mit ErysReview

- **Decision**: Eigenes privates Repo `labbase` mit Theme, Stil, Icons, Bildanpassung,
  Einstellungsspeicher, Hintergrundaufgaben, Start- und „What's new“-Fenster, Lizenz, Updater,
  Update-Installation, Deinstallation und Rechenteil-Loader. Per `git subtree` als
  `nkreview/base/` bzw. `erysreview/base/` übernommen. App-spezifisch per Konfiguration: Name,
  Release-Repo, Schlüssel, Texte.
- **Rationale**: Ein installiertes Paket würde wegen der Paketprüfung des Updaters jede neue
  Basis-Version zur Neuinstallation machen. Theme ist heute schon zeilengleich; Stil und
  Bildanpassung sind auseinandergelaufen.
- **Alternatives considered**: Kopieren ohne gemeinsames Repo (läuft wieder auseinander);
  ODReview als Modus in ErysReview (zwei Fachgebiete in einer App, schwer zu testen).

## R5 Lizenz

- **Decision**: Gleicher Code wie ErysReview, eigenes Ed25519-Schlüsselpaar und eigenes Präfix für
  ODReview; ErysLizenz verwaltet beide Apps.
- **Rationale**: Der Key enthält keinen App-Namen; mit gemeinsamem Schlüssel würde eine Lizenz beide
  Apps freischalten. Ein eigenes Schlüsselpaar braucht keine Formatänderung, ältere ErysReview-
  Versionen bleiben unberührt.
- **Voraussetzung**: Das ODReview-Repo ist heute öffentlich; vor der ersten lizenzierten Version
  muss es privat sein.

## R6 Ablauf als Bausteine (n8n-artig)

- **Decision**: Ab Phase 2 speichert jede Studie einen Ablauf (geordnete Liste von Bausteinen mit
  Typ, Version und Parametern). Der Läufer rechnet Baustein für Baustein und speichert Zwischen-
  ergebnisse mit einem Schlüssel aus Eingabe und Parametern; ein geänderter Baustein macht nur die
  folgenden ungültig. Der sichtbare Editor (verbundene Kacheln, Parameter rechts, Vorschau am
  Beispielbild) kommt zuletzt, auf QGraphicsScene wie die Bildansicht.
- **Rationale**: Der Ablauf als Datenmodell kostet wenig und macht Vorlagen, Neurechnen und den
  Editor später einfach; der Editor selbst ist viel Oberfläche ohne Einfluss auf die
  Erkennungsqualität.
- **Alternatives considered**: frei verzweigter Graph wie n8n (für die bekannten Studien nicht
  nötig); feste Pipeline ohne Bausteinmodell (Editor später nur mit Umbau möglich).

## R7 Review wie Rayyan

- **Decision**: Warteschlange pro Bild (Reihenfolge wählbar: unsichere zuerst, räumlich, zufällig),
  große Kernansicht mit Original und Kontrast nebeneinander, Entscheidung per Zifferntaste nach
  Klassenschema plus „kein Kern“, „unsicher“, Zurück, Rückgängig; nach dem letzten Kern das
  Ganzbild mit Zeichenwerkzeug; Fortschritt in der Review-Datei.
- **Rationale**: Der heutige Bestätigen-Ablauf (Taste C, nächster offener Kern) ist der Kern davon
  und kann weiterverwendet werden.

## R8 Messung und I₀

- **Decision**: I₀-Felder werden beim ersten Rechnen pro Bild gespeichert und danach nur auf
  ausdrücklichen Wunsch neu gesetzt; das Einzeichnen ändert sie nicht.
- **Rationale**: Test vom 03.12.: I₀ fiel durch 12 neue Konturen von 217,9 auf 211,6, die OD aller
  Kerne stieg um ~0,013, mehr als die Positiv-Schwelle von 0,01.
- **Offen für die Studie**: Die OD-Schwelle für positiv/negativ muss an einer Negativkontrolle
  festgelegt werden; 9 von 12 blassen Kernen lagen über 0,01.

## R1a Erste Benchmark-Runde (07.12.2026, Phase 3)

Referenzsatz „ODReview reference“: 5 Bilder abgeschlossen (Anpassen: 1g6j, 1oa5, 013;
Prüfen: 9fj2, v7e5). 1g6j ist unvollständig annotiert (10 Kerne markiert, ~30–40 sichtbar)
und wurde fürs Training ausgelassen. Das Prüfmodell ist damit praktisch nur an Bild 013 gelernt.

| Erkennung | Prüfteil dunkel | Prüfteil Fehlvorschläge | Anpassen blass (013) |
|---|---|---|---|
| heute (InstanSeg auf DAB) | 81 % (25/31) | 29 | 0/52 |
| zwei Stufen, Prüfmodell filtert alles | 39–55 % | 8–11 | – |
| zwei Stufen, heutige Vorschläge bleiben immer | **90 % (28/31)** | 38 | 46/52 (in-sample) |

- Vorschlagsgeber in Vertrauensreihenfolge: heutige Segmentierung (`dab`), InstanSeg auf dem
  Original, Cellpose 3 `nuclei` auf dem invertierten Kontrastbild, InstanSeg auf dem Kontrastbild.
- Prüfmodell: Gradient-Boosting, 150 Bäume, Schwelle 0,1 (Vorrang Trefferquote, räumliche
  Kreuzvalidierung am Anpassungsteil: 90/103 gefunden, 36 falsch).
- Ein nur an einer Bildserie gelerntes Prüfmodell überträgt sich nicht auf die anderen
  Serien. Deshalb Regel: was die heutige Segmentierung vorschlägt, bleibt immer.
- Der Prüfteil wurde für diese Runde zweimal ausgewertet (vor und nach der Regel). Er enthält
  noch keinen blassen Kern; die Blass-Trefferquote ist daher noch nicht unabhängig gemessen.
- Nächster Hebel ist Annotation, nicht Code: 1g6j vervollständigen, weitere Anpassungsbilder
  der Serien 08-27 und „Straining ok“, Prüfbilder mit blassen Kernen (FE02R3_014, 018).

## R1b Neu trainiert (07.12.2026, 4 Anpassungsbilder)

1g6j vervollständigt (50 Kerne), 015 dazu. 678 Kandidaten, 144 davon Kerne.
Je ein Bild zurückgehalten (an drei lernen, am vierten prüfen):

| Regel | Schwelle | gefunden (von 144 vorgeschlagenen) | Fehlvorschläge durchgelassen (von 534) |
|---|---|---|---|
| Prüfmodell entscheidet alles | 0,1 | 96 | 37 |
| heutige Vorschläge bleiben | 0,05 | **124** | **61** |

Gewählt: Regel bleibt, Schwelle 0,05 (Version 20261207-165816). Prüfteil: dunkel 28/31 (heute 25/31),
39 Fehlvorschläge (heute 29). Größte Lücke sind jetzt die Vorschläge selbst: in 015 (dünn, blass)
schlagen die Modelle nur 7 von 28 Kernen vor; das Prüfmodell kann nichts behalten, was keiner vorschlägt.
Zwei-Runden-Erkennung (dunkle Bereiche ausblenden, dann blass suchen) brachte am Anpassungsteil
nichts (013: dunkel 43 statt 45, blass 48 statt 46); die Idee geht stattdessen ins Review (R7).

## R1c Eingabe-Suche und Nachtraining (08.12.2026)

(Als „R4“ bestellt; R4 ist schon vergeben, daher in der R1-Reihe.) Feste Bildliste zu Beginn:
14 abgeschlossene Anpassungsbilder (354 Kerne nach Rand/Ausgeklammert, davon 80 blass), 16
abgeschlossene Prüfbilder (247 Kerne, 40 blass). Gezählt: IoU ≥ 0,5, Rand 5 px, unsichere und
offene Kerne weder Treffer noch Fehler. Prüfteil dreimal ausgewertet: Prüfmodell alt/neu, die
Finalisten der Eingabe-Suche (ein Lauf), das nachtrainierte Modell.

Neue Eingabe `c_wide`: lokaler Kontrast wie contrast.py, aber ohne Rauschglättung und ohne die
dunkle Kappung (CLIP −80 statt −20, Abbildung (z+8)/10): dunkle Kerne behalten ihre Form, blasse
werden trotzdem angehoben. `hem`: Hämatoxylin-OD (Studien-Farbvektoren), p99,5 normiert.

| Ansatz | Eingabe, Parameter | Anpassen gefunden (dunkel/blass) | falsch | Prüfen gefunden (dunkel/blass) | falsch | s/Bild |
|---|---|---|---|---|---|---|
| App heute (InstanSeg, Cache) | RGB, 0,293 µm/px | 237/354 (235/2) | 70 | 154/247 (152/2) | 112 | – |
| zwei Stufen, Prüfmodell 165816 | wie R1b | 307 (248/59)¹ | 190¹ | 213 (185/28) | 172 | ~18 |
| zwei Stufen, Prüfmodell neu (202402) | 14 Bilder, Schwelle 0,05 | 299 (248/51)² | 168² | 210 (183/27) | 179 | ~18 |
| InstanSeg | RGB, 0,2 µm/px | 240 (237/3) | 64 | 155 (151/4) | 92 | 0,4 |
| InstanSeg | c_wide, 0,18 µm/px | 280 (239/41) | 164 | 177 (159/18) | 183 | 0,4 |
| Cellpose 3 nuclei | hem inv., Ø 46, cellprob 0 | 227 (212/15) | 86 | 115 (111/4) | 124 | 0,6 |
| Cellpose 3 nuclei | c_wide inv., Ø 40, cellprob −1 | 272 (226/46) | 210 | 180 (151/29) | 173 | 0,7 |
| Cellpose 3 cyto3 | hem inv., Ø 34, cellprob 1 | 248 (240/8) | 55 | 155 (151/4) | 123 | 1,8 |
| Cellpose 3 cyto3 | c_wide inv., Ø 34, cellprob 1 | 264 (229/35) | 182 | 183 (161/22) | 262 | 1,8 |
| Cellpose-SAM cpsam_v2 | hem, Ø auto | 149 (131/18) | 152 | 88 (84/4) | 141 | 36 |
| **nuclei nachtrainiert** | c_wide inv., Ø 40, cellprob −1 | **270 (237/33)**³ | **55**³ | **205 (175/30)** | **79** | 0,9 |

¹ in-sample auf 4 der 14 Bilder; auf den 10 ungesehenen 173 gefunden / 127 falsch.
² ein Bild zurückgehalten (14 Durchgänge); auf den 10 Bildern oben: 174 / 110.
³ 3 Bildgruppen, je an zwei gelernt, an der dritten gezählt; unverändertes nuclei mit gleicher Eingabe dort 272 / 210.

- Eingabe entscheidet mehr als Modellparameter: auf dem Original oder `hem` finden alle Modelle
  dunkle Kerne gut und blasse fast nie (≤ 15/80); auf contrast.py-Bildern (Kappung bei −20) kippt
  es um: blass 55–57/80, aber dunkel nur ~110/274, da dunkle Kerne zu flachen Flecken werden.
  `c_wide` holt beides, kostet aber viele Fehlvorschläge. Rauschglättung und MIN_SD 0,3–1,5
  änderten wenig (MIN_SD ↑ = weniger blasse Treffer); kleinere Fenster (30/20) verdoppeln die Fehler.
- InstanSeg will eine kleinere Pixelgröße als die echte (0,2 statt 0,293): weniger Fehler, gleich
  viele Treffer. Cellpose-Ø: nuclei am besten bei 40–46 px (Median-Fläche → Ø 39 px), cyto3 bei 34.
- cpsam_v2 ist für diese Kerne ungeeignet (bestes F1 0,46; 36–73 s pro Bild).
- Nachtraining (200 Epochen, ~12 min auf dem M3) ist der größte Hebel: Fehlvorschläge −75 %
  gegenüber demselben Modell unverändert, Treffer gleich, im Prüfteil 205/247 bei 79 falsch –
  mehr Treffer als die App heute (154) bei weniger Fehlern (112). Blass sinkt am Anpassungsteil
  (46 → 33/80), im Prüfteil nicht (29 → 30/40).
- Neues Prüfmodell bringt nichts Messbares (Prüfteil 210/179 gegen 213/172); Version 202402 ist
  gespeichert, nicht aktiv.
- Grenzen: 14 Lernbilder, 3 Bildserien überwiegen; das nachtrainierte Modell ist noch nicht in der
  App verdrahtet und nicht mit dem Prüfmodell kombiniert gemessen.

## R1d Mehrere Kontrastfenster, Merkmalsvektor (09.12.2026)

Idee: dasselbe Bild in mehreren Kontrasteinstellungen erkennen lassen, Funde mit IoU ≥ 0,3 als
denselben Kern zusammenführen, und dann aus dem Vektor „wie sieht der Kandidat in jedem Fenster
aus“ (gefunden ja/nein, IoU, Kontrast innen/Ring je Fenster, Form) lernen, was ein Kern ist.
`tools/window_study.py`, gleiche 30 Bilder und Zählregeln wie R1c. 9 Fenster: App heute, ft
(nachtrainiertes nuclei), InstanSeg auf RGB, c_wide, Kappung −40, App-Kontrast, Nachbarschaft
20 / 80 px, OD gegen lokalen Hintergrund. 1991 zusammengeführte Kandidaten. Klassifikator
Gradient-Boosting, ein Anpassungsbild zurückgehalten; Prüfteil einmal gezählt.

| Ansatz | Anpassen gefunden (dunkel/blass) / falsch | Prüfen gefunden (dunkel/blass) / falsch |
|---|---|---|
| bestes Einzelfenster ohne Training (InstanSeg RGB) | 238 (236/2) / 64 | 155 (151/4) / 98 |
| ft allein | 332 (263/69) / 33 | 205 (175/30) / 79 |
| alle Fenster vereinigt (Obergrenze) | 337 (265/72) / 808 | 227 (195/32) / 619 |
| Stimmen ≥ 2 | 321 (256/65) / 264 | 218 (189/29) / 284 |
| **Vektor ohne ft, Schwelle 0,1** | 318 (255/63) / 60 | **205 (181/24) / 91** |
| Vektor ohne ft, Schwelle 0,3 | 305 (245/60) / 45 | 193 (169/24) / 56 |
| Vektor mit ft, Schwelle 0,5 | 315 (258/57) / 34 | 202 (173/29) / 66 |

- Die Idee trägt, aber über den Vektor, nicht über Stimmenzählen: Stimmen allein bringen viele
  Fehlvorschläge (ein falscher Fleck wird oft in mehreren Fenstern gefunden). Der gelernte Vektor
  aus untrainierten InstanSeg-Fenstern erreicht so viele Treffer wie das nachtrainierte Modell
  (205 im Prüfteil) und ist bei Schwelle 0,3 mit 56 Fehlern sogar sauberer (ft: 79).
- Mit ft im Vektor dominiert ft (82 % der Wichtigkeit); der Gewinn über ft allein ist klein
  (202/66 statt 205/79).
- Die Vereinigung aller Fenster deckt 227 von 248 Prüfkernen ab: 22 mehr als jedes Einzelverfahren,
  aber der Klassifikator kann sie noch nicht von den Fehlvorschlägen trennen.
- Blass bleibt der schwache Teil (Prüfen 24–30/40). Grenzen: 14 Lernbilder, ~40 s pro Bild für alle
  Fenster, nicht in der App verdrahtet.

## R1e Fensterkombinationen für blasse Kerne (09.12.2026)

Acht Fenster mehr (`tools/window_study.py`): Hämatoxylin (rgb2hed), CLAHE, Gamma 2,5 auf dem
hellen Ende, Grau minus Hintergrund (Fenster −25..3), App-Kontrast ungeglättet, c_wide und RGB mit
kleinerer/größerer Pixelgröße. Suche (`tools/window_search.py`): Fenster für Fenster dazu, gewählt
nur am Anpassungsteil (ein Bild zurückgehalten), Ziel 2 × blass + dunkel − 0,5 × falsch;
Prüfteil einmal gezählt.

- Kein neues Fenster erreicht neue blasse Kerne: alle 17 Fenster zusammen treffen im Prüfteil
  32/40 blasse (wie mit 9 Fenstern), am Anpassungsteil 73/80 (vorher 72). Die Obergrenze liegt
  bei den Modellen, nicht beim Kontrast. Hämatoxylin und CLAHE finden fast keine blassen Kerne.
- Beste untrainierte Kombination: c_wide mit Pixelgröße × 0,8, App-Kontrast, Gamma.
  Prüfteil: **28/40 blass**, 173/208 dunkel, 73 falsch (Vektor aus 9 Fenstern R1d: 24/40,
  181/208, 91). Drei InstanSeg-Läufe statt sieben.
- Mit dem nachtrainierten Modell im Topf wählt die Suche nur dieses (Prüfteil 30/40 blass,
  176/208, 81 falsch); kein weiteres Fenster verbessert das Ziel am Anpassungsteil.
- Grenzen: 80/40 blasse Kerne, Unterschiede von 2–4 Kernen sind Rauschen; Gierige Suche, keine
  erschöpfende.

## R1f Drei eingezeichnete blasse Kerne als Vorlage (09.12.2026)

Frage: Findet man über 3 bestätigte blasse Kerne die Einstellung, die auch die übrigen der Serie
findet? `tools/few_shot.py`: je Serie 3 blasse Kerne (Bild mit den meisten, Größe nahe dem
Median), 240 Einstellungen (Kappung −10…−80, Nachbarschaft 20/40/80 px, Fenster, InstanSeg-
Pixelgröße × 0,5–1,0) nur auf 256-px-Ausschnitten um die Beispiele, gewählt nach Treffern und
mittlerer IoU. Dann auf alle Bilder der Serie, ohne die 3 Beispiele gezählt.

| Serie | Beispiele getroffen (IoU) | gewählte Einstellung blass / dunkel / falsch | ft | App-Kontrast |
|---|---|---|---|---|
| 08-27 Ki67 | 3/3 (0,83) | 8/15, 6/8, 101 | 10/15, 5/8, 5 | 12/15, 3/8, 334 |
| P2ME02R2 | 3/3 (0,80) | 30/68, 43/48, 147 | 58/68¹, 45/48, 18 | 55/68, 41/48, 331 |
| Control positive | 2/3 (0,52) | 7/10, 19/129, 83 | 8/10, 107/129, 42 | 5/10, 19/129, 58 |
| 1g6j | 1/3 (0,29) | 4/6, 78/114, 57 | 6/6, 107/114, 25 | 5/6, 21/114, 125 |

¹ ft hat am Anpassungsteil dieser Serie gelernt (in-sample).

- Die Beispiele lassen sich treffen, wenn sie überhaupt erreichbar sind (08-27, P2ME02R2: 3/3,
  IoU ~0,8; viele Einstellungen fast gleich gut). Die Einstellung überträgt sich aber nicht: sie
  findet nur die Hälfte der übrigen blassen Kerne und macht 2–20× so viele Fehlvorschläge wie ft.
- In 1g6j und Control positive findet keine der 240 Einstellungen alle Beispiele; dort sind es die
  in dichtem Plasma liegenden Kerne aus der Galerie (missed_pale.html Nr. 8, 9, 13–15).
- Ziel kannte nur die Umrisse der 3 Beispiele, keine Fehlvorschläge; drei Beispiele legen die
  Einstellung nicht fest. Ergebnis gilt für InstanSeg; nachtrainieren (ft) bleibt klar vorn.

## R1g Zusammenführung nach Übereinstimmung statt Vertrauensreihenfolge (09.12.2026)

Anlass: in der Galerie (R1e) fanden 4 blasse Kerne ein Fenster mit IoU ≥ 0,5, verloren aber beim
Zusammenführen gegen einen schlechteren Umriss eines vertrauteren Fensters. Versuch
(`consensus_merge` in tools/window_study.py): es gewinnt der Umriss mit der größten Übereinstimmung
(Summe IoU ≥ 0,3) mit den anderen Fenstern.

| | erreichbar blass (Anp./Prüf.) | erreichbar dunkel (Anp./Prüf.) |
|---|---|---|
| Vertrauensreihenfolge | 73/80, 32/40 | 265/274, 199/208 |
| Übereinstimmung | 72/80, 32/40 | 248/274, 183/208 |

Schlechter: blass gleich, dunkel −16. Die meisten Fenster sind Kontrastbilder, die dunkle Kerne zu
ähnlich verformten Flecken machen (R1c); die Mehrheit stimmt also für den schlechteren Umriss.
Auch die Kombinationssuche wird schlechter (untrainiert Prüfteil 26/166/113 statt 28/173/73).
Zurück auf Vertrauensreihenfolge (`MERGE = "trust"`).

## R1h Pixel-Vektor mit wenigen markierten Kernen (10.12.2026)

Details: `research_notes/R1h_pixel_vektor.md`, Skript `tools/pixel_vector.py`, Zwischenstände auf
INTENSO (`01_UNI/05_Boyi/ODReview_Forschung/R1h_pixel_vektor/`). 77 Merkmale je Pixel,
Gradient-Boosting aus N markierten Anpassungskernen, InstanSeg auf der Wahrscheinlichkeitskarte.

| N markierte Kerne | Prüfteil gefunden (dunkel/blass) | falsch |
|---|---|---|
| 3 | 81 (79/2) | 150 |
| 30 | 123 (112/11) | 124 |
| alle 354 | 161 (144/17) | 183 |
| ft (Vergleich) | 205 (175/30) | 79 |

Zusammen mit ft 1 bis 3 blasse mehr bei doppelt so vielen Fehlvorschlägen. Verworfen.

## R1i Mehrere Fenster als Kanäle beim Nachtrainieren (10.12.2026)

Details: `research_notes/R1i_mehrkanal_nachtraining.md`. Cellpose3 nuclei mit zwei Kanälen, drei
Folds auf adapt plus Modell auf allen 14 Bildern, cellprob -1.

| Modell | adapt held-out (dunkel/blass), falsch | Prüfteil (dunkel/blass), falsch |
|---|---|---|
| ft | 270 (237/33), 55 | 205 (175/30), 79 |
| A: c_wide + app_c | 273 (239/34), 56 | 205 (178/27), 75 |
| B: c_wide + gamma | 269 (239/30), 51 | 203 (176/27), 80 |
| C: ein Kanal neu | | 205 (175/30), 79 |

C gibt ft exakt wieder (Training deterministisch). Zweiter Kanal bringt nichts. ft bleibt.

## R1j Fenster nach Zuverlässigkeit gewichten, STAPLE (10.12.2026)

Details: `research_notes/R1j_staple.md`, Skript `tools/staple.py`. Schwelle auf adapt gewählt.

| Verfahren | Prüfteil (dunkel/blass) | falsch |
|---|---|---|
| ft allein | 206 (176/30) | 81 |
| STAPLE, alle 17 Fenster | 192 (172/20) | 123 |
| gezählte Gewichte, 4 Fenster | 210 (180/30) | 107 |

Kein Gewinn bei blassen Kernen. ft bleibt.

## R1k Blind eingezeichnet (10.12.2026)

Details: `research_notes/R1k_blind_annotation.md`. 7 Bilder P2ME02R2 ohne Vorschlag eingezeichnet,
„unsure“ zählt weder als Treffer noch als Fehler.

| Gruppe | sicher (dunkel/blass) | ft (dunkel/blass), falsch | InstanSeg (dunkel/blass), falsch |
|---|---|---|---|
| neu (014, 016, 019) | 15 (12/3) | 13 (12/1), 17 | 12 (12/0), 25 |
| alle 7 | 107 (51/56) | 97 (51/46), 57 | 51 (51/0), 77 |

Nach dem Labeln der ft-Fehlvorschläge (014 und 018 gelabelt, 015, 016, 017, 019 offen):

| Gruppe | sicher (dunkel/blass) | ft (dunkel/blass), falsch | InstanSeg (dunkel/blass), falsch |
|---|---|---|---|
| neu (014, 016, 019) | 20 (13/7) | 18 (13/5), 8 | 13 (13/0), 24 |
| alle 7 | 118 (54/64) | 106 (54/52), 39 | 54 (54/0), 73 |

Stand nach dem zweiten Labeln (013, 014, 016, 018 gelabelt; 015, 017, 019 mit 15 offenen Kandidaten):

| Gruppe | sicher (dunkel/blass) | ft (dunkel/blass), falsch (abgelehnt/offen) | InstanSeg (dunkel/blass), falsch |
|---|---|---|---|
| neu (014, 016, 019) | 22 (14/8) | 20 (14/6), 5 (3/2) | 14 (14/0), 23 |
| alle 7 | 126 (58/68) | 114 (58/56), 20 (5/15) | 57 (57/0), 67 |

Stand nach dem dritten Labeln (offen nur 017: 4, 019: 2 Kandidaten; „unsicher“ ist ein eigenes Label):

| Gruppe | sicher (dunkel/blass) | unsicher | ft (dunkel/blass), trifft unsicher, falsch | InstanSeg (dunkel/blass), trifft unsicher, falsch |
|---|---|---|---|---|
| neu (014, 016, 019) | 22 (14/8) | 12 | 20 (14/6), 8, 5 | 14 (14/0), 2, 23 |
| alle 7 | 130 (57/73) | 38 | 117 (57/60), 31, 12 | 57 (56/1), 6, 67 |

