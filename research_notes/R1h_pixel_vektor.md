# R1h: Pixel-Vektor mit kleinem Klassifikator, Lernkurve über die Zahl markierter Kerne

Stand 09.12.2026. Skript: `tools/pixel_vector.py`. Zwischenstände: `/private/tmp/claude-501/s/757897190278/scratchpad/r1h/` (feat, p, inst_b, score.json, union.json, Logs).

## Frage

Findet ein Klassifikator, der pro Pixel einen Vektor aus vielen Kontrast-Einstellungen und Filtern sieht und nur auf WENIGEN bestätigten Kernen trainiert wurde, Kerne (vor allem blasse) so gut wie das feinabgestimmte Modell (ft)? Wie viele markierte Kerne braucht man (Lernkurve)?

## Daten

Study "ODReview reference", 30 geprüfte Bilder (Wahrheit = bestätigte Kerne), 20x, 0,2929 µm/px, Bildgröße 1200 x 1920.

| Teil | Bilder | Kerne dunkel | Kerne blass |
|---|---|---|---|
| ADAPT (Training und Schwellenwahl) | 14 | 274 | 80 |
| TEST (einmal gezählt) | 16 | 208 | 40 |

Wahrheit, Randabstand (`edge_margin` = 5 px) und ignorierte Flächen wie in `tools/window_study.py` (`drop`), Treffer = IoU >= 0,5 eins zu eins (`match`), blass/dunkel über `pale_ids`. "false" = vorhergesagte Objekte ohne Treffer. Kein Test-Bild wurde für Training oder Schwellenwahl benutzt.

## Merkmale (77 Kanäle pro Pixel, float16)

- 11 Fensterbilder aus `window_images`: nd20, wide, mid, app_c, fine, coarse, od, hem, clahe, gamma, flat_n
- flat, OD roh, R, G, B, Grauwert (6 weitere)
- Filterbank wie bei ilastik auf 3 Basiskarten (grey, wide, app_c), je Sigma 1, 2, 4, 8 px: Gauß, Gradientenbetrag, LoG, größter und kleinster Hesse-Eigenwert (3 x 4 x 5 = 60)

Je Bild gespeichert in `r1h/feat/<stem>.npz` (F, Namen, Wahrheit ohne Rand und Ignoriertes, `truth_any` = Wahrheit ungekürzt, Ignorier-Maske, blasse IDs, Pixelgröße).

## Stichproben für das Training

Nur ADAPT-Bilder. N in {3, 10, 30, 100, alle 354} markierte Kerne, 3 Seeds (0, 1, 2); bei "alle" nur ein Lauf, die Seeds würden sich nur im Pixel-Zufall unterscheiden. Die Auswahl ist unabhängig je Seed (nicht ineinander verschachtelt). Bei N <= 30 geschichtet: Anteil blasser Kerne wie im Pool (23 %), mindestens 1 blasser. Bei N = 100 rein zufällig.

Pro markiertem Kern höchstens 200 Pixel je Klasse:
- Positive: Pixel des Kerns.
- Negative Ring: Pixel im Abstand 3 bis 25 px vom Kern, nicht in irgendeinem Wahrheitskern (auch nicht in nicht markierten Nachbarn), nicht ignoriert.
- Negative Zufall: Pixel in einem 256 x 256 Ausschnitt um den Kern, ebenfalls nicht in Wahrheitskernen (ungekürzte Wahrheit, also auch nicht in Randkernen) und nicht ignoriert.

Das ist optimistisch gegenüber echter Nutzung: dort wären nicht markierte Nachbarkerne im Ring fälschlich negativ. Trainingsgrößen: N3 = 1800 Pixel, N10 = 6000, N30 = 18000, N100 = 60000, alle = 212400.

## Klassifikator

`sklearn.ensemble.HistGradientBoostingClassifier(max_iter=150, max_depth=6, learning_rate=0.1, class_weight="balanced", random_state=0)`. RandomForest wurde nicht probiert (Vorhersage auf 2,3 Mio Pixeln x 26 Modelle wäre zu langsam). Ausgabe p als uint8 (255*p).

## Instanzen

- Variante a: p mit Gauß 1 px glätten, > Schwelle t, kleine Teile (< 60 px) weg, Löcher füllen, Wasserscheide auf der geglätteten Distanzkarte (Gauß 2, Maxima mindestens 8 px auseinander), Fläche 150 bis 6000 px.
- Variante b: InstanSeg auf Grau = 255*(1-p), Pixelgröße = px*0,68 (wie bei den Fensterbildern). Die Schwelle t ist hier ein Filter: Objekt bleibt, wenn mittleres p im Objekt >= t.

Schwelle t aus {0,3, 0,5, 0,7, 0,8, 0,9, 0,95, 0,98}, gewählt je Variante und Konfiguration auf ADAPT nach bestem F1 (2TP / (2TP + false + verpasste)) über alle ADAPT-Bilder, wobei die Trainingskerne herausgenommen sind (aus der Wahrheit gelöscht und als "ignoriert" markiert, damit Treffer auf ihnen weder zählen noch als false). Bei N = alle gibt es nichts Ausgelassenes: dort ist die Schwelle in-sample gewählt. Dann TEST einmal mit dieser Schwelle gezählt. Das Raster hatte zuerst nur bis 0,8; weil a oft an der Kante lag, wurde es auf 0,98 erweitert (Neulauf nur auf ADAPT-Basis, TEST wurde bei der Wahl nicht angesehen, aber der erste TEST-Lauf mit dem kurzen Raster war einsehbar: das ist eine kleine Unsauberkeit).

## Befehle zum Wiederholen

```
cd /Users/finndreisigacker/Desktop/Apps/NKReview
export HOME=/private/tmp/claude-501/s/757897190278/scratchpad/home
.venv/bin/python tools/pixel_vector.py feat                 # 4 Prozesse, ca. 45 s je Bild
/Users/finndreisigacker/Desktop/Apps/ErysTrainer/.venv/bin/python -I tools/pixel_vector.py fit   # sklearn, ohne nkreview
.venv/bin/python -W ignore tools/pixel_vector.py instanseg  # Variante b, Karten p -> Labels
.venv/bin/python -W ignore tools/pixel_vector.py score      # Schwelle auf ADAPT, einmal TEST -> score.json
.venv/bin/python -W ignore tools/pixel_vector.py union      # Bonus: ft zuerst, dann Pixel-Vektor
.venv/bin/python tools/pixel_vector.py summary              # Mittel und Spanne
```

Speicherbedarf der Zwischenstände ca. 14 GB (feat 10 GB). `fit` ist wiederaufnehmbar.

## Ergebnisse (TEST, 248 Kerne = 208 dunkel + 40 blass)

Mittel über 3 Seeds, in Klammern kleinster bis größter Wert. "gefunden" = dunkel + blass.

| Zeile | dunkel | blass | gefunden | false | Schwelle |
|---|---|---|---|---|---|
| Referenz ft (hier nachgerechnet) | 175 | 30 | 205 | 79 | |
| Referenz App heute | 152 | 2 | 154 | 112 | |
| Referenz 9 Fenster + Klassifikator auf Objekten | 181 | 24 | 205 | 91 | |
| Referenz bestes untrainiertes 3er-Fenster | 173 | 28 | 201 | 73 | |
| a, N=3 | 106 (66..131) | 6 (2..10) | 112 | 450 (313..649) | 0,98 |
| a, N=10 | 109 (95..134) | 2 (0..5) | 111 | 304 (169..512) | 0,8 / 0,98 |
| a, N=30 | 100 (80..120) | 5 (3..10) | 105 | 363 (237..440) | 0,9 / 0,98 |
| a, N=100 | 115 (100..136) | 6 (2..10) | 121 | 347 (306..408) | 0,9 / 0,95 |
| a, N=alle (354) | 152 | 10 | 162 | 413 | 0,9 |
| b, N=3 | 79 (50..101) | 2 (0..4) | 81 | 150 (48..234) | 0,8 / 0,9 |
| b, N=10 | 107 (98..122) | 5 (2..8) | 112 | 110 (94..134) | 0,8 |
| b, N=30 | 112 (102..120) | 11 (7..15) | 123 | 124 (109..151) | 0,8 |
| b, N=100 | 131 (127..134) | 14 (13..15) | 145 | 148 (142..155) | 0,8 |
| b, N=alle (354) | 144 | 17 | 161 | 183 | 0,8 |

Bonus: ft zuerst, dann Pixel-Vektor-Objekte auf freiem Grund (`nkreview.detection.merge.merge`, gleiche Schwellen wie oben):

| Zeile | dunkel | blass | gefunden | false |
|---|---|---|---|---|
| ft allein | 175 | 30 | 205 | 79 |
| ft + a, N=3 | 180 (177..182) | 32 (31..33) | 212 | 399 (285..574) |
| ft + a, N=30 | 180 (179..182) | 32 (30..33) | 212 | 284 (171..352) |
| ft + a, N=alle | 183 | 33 | 216 | 361 |
| ft + b, N=3 | 179 (177..180) | 32 (30..33) | 211 | 194 (101..280) |
| ft + b, N=10 | 180 (179..182) | 31 (31..32) | 211 | 149 (133..162) |
| ft + b, N=30 | 181 (180..182) | 32 (31..33) | 213 | 158 (142..183) |
| ft + b, N=100 | 181 (180..182) | 32 (32..32) | 213 | 174 (173..175) |
| ft + b, N=alle | 182 | 33 | 215 | 196 |

Laufzeit: Merkmale ca. 45 s je Bild (4 Prozesse parallel, 30 Bilder in ca. 6 min), Training 13 Modelle zusammen ca. 2 min, Vorhersage ca. 3 s je Modell und Bild (32 bis 43 s je Bild für alle 13 Modelle), InstanSeg ca. 0,6 s je Bild, Variante a ca. 1 s je Bild und Schwelle. Gesamt etwa 60 min inklusive eines Neustarts von `fit` (RAM-Mangel durch einen anderen Prozess auf dem Rechner, danach Vorhersage in Blöcken).

## Beobachtungen

- Lernkurve: Variante b steigt klar mit N (gefunden 81, 112, 123, 145, 161 bei N = 3, 10, 30, 100, alle), blasse 2, 5, 11, 14, 17 von 40. Die blassen Kerne bleiben aber auch mit allen 354 Kernen bei 17 von 40 (ft: 30). Von N = 10 auf 30 gewinnt vor allem "blass" (5 auf 11).
- Selbst mit allen ADAPT-Kernen bleibt der Pixel-Vektor deutlich unter ft (161 gegen 205 gefunden, false 183 gegen 79). Variante a ist noch schlechter, vor allem wegen der Menge an false (300 bis 650): außerhalb der Trainingsausschnitte feuert der Klassifikator auf Zellkörper und Schmutz, die nie als Negativ gesehen wurden.
- Die Negative stammen nur aus der Nähe markierter Kerne. Das ist das realistische Szenario, aber der Klassifikator sieht zu wenig "normalen" Hintergrund. Schwellenwahl nach F1 landet bei hohen Schwellen (0,8 bis 0,98) und springt zwischen Seeds: bei a sind Spannen wie 66..131 gefundene dunkle bei N = 3 Rauschen aus der Kernauswahl.
- Streuung zwischen Seeds ist bei kleinem N groß (N = 3: dunkel 50 bis 101 bei b), also entscheidet die Auswahl der ersten Kerne.
- Der Bonus "ft + Pixel-Vektor" bringt 6 bis 8 gefundene Kerne dazu (etwa +5 dunkel, +1 bis +3 blass), kostet aber 70 bis 120 (b) bzw. 200 bis 500 (a) zusätzliche false. Die blassen Kerne sind dabei kaum mehr (30 auf 32 bis 33), liegen also fast alle schon in ft.
- Variante b (InstanSeg auf 1-p) ist in jedem Punkt besser als a, vor allem bei false.

## Grenzen

- 40 blasse Testkerne: Unterschiede von 2 bis 4 sind Rauschen. 3 Seeds reichen nur für eine grobe Spanne.
- Seeds ziehen die Kerne unabhängig, N-Stufen sind nicht verschachtelt.
- Schwellenwahl nach F1 auf ADAPT mit herausgenommenen Trainingskernen; bei N = alle in-sample. Das Raster wurde nach Blick auf einen TEST-Lauf erweitert (s. oben).
- Hyperparameter des Klassifikators und der Instanzschritte (min_distance 8, Flächen 150 bis 6000 px) wurden nicht abgestimmt; Variante a hat dadurch vermutlich Reserve, die false-Menge ist aber eher ein Merkmals- und Trainingsproblem.
- Negativ-Ring schließt nicht markierte Nachbarkerne aus (optimistisch). Es gibt keine Negative aus "leerem" Hintergrund fern der Kerne.
- Ein Klassifikator (HistGradientBoosting); RandomForest, mehr Negative aus ganzen Bildern oder Nachbarschaftsmerkmale wurden nicht getestet.
- Alle Bilder stammen aus einer Studie; Übertragbarkeit auf andere Färbungen offen.
