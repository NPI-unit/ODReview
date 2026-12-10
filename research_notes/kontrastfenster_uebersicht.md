# Kontrastfenster und Merkmalsvektor: Übersicht der Versuche (Dezember 2026)

Frage dahinter: Findet man Kerne, vor allem blasse, besser, wenn man dasselbe Bild in mehreren
Kontrasteinstellungen betrachtet, ähnlich wie bei MRT/CT mit mehreren Fenstern? Die Ergebnisse
stehen zusätzlich, knapper, in `specs/001-*/research.md` (Abschnitte R1d bis R1g).

## Gemeinsame Grundlage

| | |
|---|---|
| Referenzstudie | „ODReview reference“, 30 abgeschlossene Bilder: 14 Anpassen (lernen, einstellen), 16 Prüfen (nur zählen) |
| Wahrheit | bestätigte (C) plus gezeichnete Kerne, nur Bilder mit Enter abgeschlossen (`evaluate.truth_labels`) |
| Anpassen | 354 Kerne, davon 80 blass |
| Prüfen | 248 Kerne, davon 40 blass |
| blass | weniger als 15 Grauwerte dunkler als der lokale Hintergrund (`evaluate.pale_ids`) |
| Treffer | Überlappung (IoU) ≥ 0,5, eins zu eins (`evaluate.match`) |
| ausgenommen | 5 px Bildrand, unsichere und offen gelassene Kerne zählen weder als Treffer noch als Fehler |
| Fehlvorschlag | vorgeschlagenes Objekt ohne passenden Kern |

Regel: Auswahl und Einstellungen nur am Anpassungsteil, der Prüfteil wird je Ansatz einmal gezählt.
Bei 40 blassen Prüfkernen sind Unterschiede von 2 bis 4 Kernen Zufall.

Vergleichswerte im Prüfteil (aus R1c):

| Ansatz | gefunden (dunkel/blass) | Fehlvorschläge |
|---|---|---|
| App heute (InstanSeg auf DAB) | 154 (152/2) | 112 |
| nachtrainiertes Cellpose 3 „nuclei“ auf c_wide („ft“) | 205 (175/30) | 79 |

## Fenster

`tools/window_study.py`, `WINDOWS`. Jedes Fenster ist ein Bild plus ein Modell; InstanSeg bekommt
die Pixelgröße × Faktor (InstanSeg will kleiner als echt, R1c).

| Name | Bild | Modell |
|---|---|---|
| app | Segmentierung der Studie (Cache) | InstanSeg auf DAB |
| ft | c_wide, invertiert | Cellpose 3 nuclei, nachtrainiert |
| rgb, rgb_s | Original-RGB | InstanSeg × 0,68 / × 0,5 |
| wide, wide_s, wide_l | lokaler Kontrast, Kappung −80, Fenster −8..2 | InstanSeg × 0,61 / 0,5 / 0,8 |
| mid | lokaler Kontrast, Kappung −40 | InstanSeg × 0,68 |
| app_c | lokaler Kontrast wie in der App (−20, geglättet) | InstanSeg × 0,68 |
| nd20 | wie app_c, ungeglättet | InstanSeg × 0,68 |
| fine, coarse | Kappung −40, Nachbarschaft 20 / 80 px | InstanSeg × 0,68 |
| od | optische Dichte gegen lokalen Hintergrund | InstanSeg × 0,68 |
| hem | Hämatoxylin (skimage rgb2hed) | InstanSeg × 0,68 |
| clahe | Grau mit CLAHE | InstanSeg × 0,68 |
| gamma | Grau p1..p99,5 gestreckt, hoch 2,5 | InstanSeg × 0,68 |
| flat_n | Grau minus Hintergrund, Fenster −25..3 | InstanSeg × 0,68 |

## Versuche

### R1d Vektor aus 9 Fenstern
Funde aller Fenster zusammengeführt (Überlappung ≥ 0,3 = derselbe Kern, Vertrauensreihenfolge wie
oben), je Kandidat ein Vektor: in welchem Fenster gefunden, IoU je Fenster, Form, Kontrast innen
und im Ring je Kontrastkarte. Gradient-Boosting, ein Anpassungsbild zurückgehalten.
Ergebnis Prüfteil: Vektor ohne ft 205 (181/24), 91 falsch; Stimmen zählen allein ist schlecht
(≥ 2 Stimmen: 284 falsch).

### R1e Acht Fenster mehr, Kombinationssuche
`tools/window_search.py`: Fenster für Fenster dazunehmen, Ziel 2 × blass + dunkel − 0,5 × falsch,
gewählt am Anpassungsteil. Beste untrainierte Kombination wide_l, app_c, gamma: Prüfteil
201 (173/28), 73 falsch. Kein neues Fenster macht neue blasse Kerne erreichbar (32/40).
Galerie der 15 nicht gefundenen blassen Kerne: `docs/mockups/missed_pale.html`
(Erzeuger: Scratchpad `lab/missed_pale.py`). Drei Gruppen: 4 beim Zusammenführen verloren,
5 fast unsichtbar (P2ME02R2, Handzählung prüfen), 5 bis 6 echt übersehen in dichtem Plasma.

### R1f Drei eingezeichnete Kerne als Vorlage
`tools/few_shot.py`: je Serie 3 blasse Kerne, 240 Einstellungen nur um diese, beste auf die Serie.
Die Vorlagen werden getroffen (IoU ~0,8), die Einstellung überträgt sich nicht: halb so viele blasse,
2 bis 20 × so viele Fehlvorschläge wie ft.

### R1g Zusammenführen nach Übereinstimmung
`consensus_merge` in `tools/window_study.py`. Erreichbar dunkel im Prüfteil 183 statt 199, blass
gleich: die vielen ähnlichen Kontrastfenster überstimmen den besseren Umriss. Verworfen,
`MERGE = "trust"`.

### R1h Pixel-Vektor mit wenigen markierten Kernen
Ausführlich in `research_notes/R1h_pixel_vektor.md`, Skript `tools/pixel_vector.py`. 77 Merkmale je
Pixel (Fensterbilder plus Filterbank wie ilastik), Gradient-Boosting aus N markierten Anpassungskernen.
Beste Variante (InstanSeg auf der Wahrscheinlichkeitskarte), Prüfteil: N = 3: 81 (79/2), 150 falsch;
N = 30: 123 (112/11), 124; alle 354: 161 (144/17), 183. Lernkurve steigt, erreicht ft (205, 30 blass,
79 falsch) aber nicht. Zusammen mit ft: 3 blasse mehr, doppelt so viele Fehlvorschläge. Verworfen.

### R1i Mehrere Fenster als Kanäle beim Nachtrainieren
Ausführlich in `research_notes/R1i_mehrkanal_nachtraining.md`. Cellpose3 mit zwei Eingabekanälen
nachtrainiert, gleiche Einstellungen wie ft. Prüfteil: A (c_wide + app_c) 205 (178/27), 75 falsch;
B (c_wide + gamma) 203 (176/27), 80 falsch; ft 205 (175/30), 79 falsch. Kontrolle C (ein Kanal neu
trainiert) gibt ft exakt wieder. Die Unterschiede liegen im Rauschen, blass eher 3 weniger. Verworfen.
Falle: das alte Scratch-Skript `models/prep.py` setzt `C.CLIP` zur Laufzeit, `local_contrast` liest
aber den beim Import gebundenen Standardwert, c_wide wird falsch. Die App ruft `contrast_wide()` mit
`WIDE_CLIP` auf und ist nicht betroffen.

### R1j Fenster nach Zuverlässigkeit gewichten (STAPLE)
Ausführlich in `research_notes/R1j_staple.md`, Skript `tools/staple.py`. Prüfteil: STAPLE ohne Wahrheit
192 (172/20), 123 falsch; mit aus der Wahrheit gezählten Gewichten (4 Fenster) 210 (180/30), 107 falsch;
ft allein 206 (176/30), 81. Ähnliche Fenster machen dieselben Fehler und werden überbewertet; mit
Wahrheit fällt fast alles Gewicht auf ft. Verworfen.

### R1k Blind eingezeichnet (P2ME02R2 013 bis 019)
Ausführlich in `research_notes/R1k_blind_annotation.md`. Alle 7 Bilder: 107 sichere Kerne (51 dunkel,
56 blass), 14 unsicher. ft findet 97 (alle dunklen, 46 blasse), 57 Fehlvorschläge; die alte InstanSeg
51 (keinen blassen), 77. Auf den 3 Bildern, die ft nie gesehen hat, nur 15 sichere Kerne (3 blass):
ft 13 (1 blass), 17 falsch.

## Wiederholen

Alle Befehle aus dem Repo-Ordner; `S` ist der Scratchpad-Ordner der Sitzung, `HOME` zeigt auf die
Sandbox mit der Referenzstudie. scikit-learn ist nur im Python von ErysTrainer installiert.

```bash
S=/private/tmp/claude-501/s/757897190278/scratchpad
HOME=$S/home .venv/bin/python tools/window_study.py "ODReview reference" $S/r1d    # Modelle je Fenster (Cache je Bild), Kandidaten
~/Desktop/Apps/ErysTrainer/.venv/bin/python -I tools/window_study.py --fit $S/r1d  # R1d: Fenster, Stimmen, Klassifikator
~/Desktop/Apps/ErysTrainer/.venv/bin/python -I tools/window_search.py $S/r1d       # R1e: Kombinationssuche
HOME=$S/home .venv/bin/python tools/few_shot.py "ODReview reference" $S/r1d       # R1f
```

R1g: in `tools/window_study.py` `MERGE = "consensus"` setzen, die ersten beiden Befehle wiederholen.
Ergebnisse liegen in `$S/r1d/` (`report.json`, `search.json`, `few_shot.json`); der Scratchpad ist
nicht dauerhaft.

## Ablage der Zwischenstände

R1h (Merkmale, Modelle, Wahrscheinlichkeitskarten, score.json, union.json; 820 Dateien, 15 GB): `/Volumes/INTENSO/01_UNI/05_Boyi/ODReview_Forschung/R1h_pixel_vektor/`, dort auch eine Kopie der R1h-Doku. Im Scratchpad gelöscht, nachdem Anzahl und Größe aller Dateien geprüft waren. Zum Wiederholen dorthin als `r1h` zurückkopieren oder neu rechnen.
