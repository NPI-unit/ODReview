# R1i: Mehrkanal-Nachtraining von Cellpose 3 'nuclei'

Stand: 2026-12-10. Experiment ohne Eingriff in die App (nkreview/, tools/, specs/ unberuehrt).

## Frage

In CT werden mehrere Intensitaetsfenster als Kanaele in ein Netz gegeben. Schlaegt ein Nachtraining von Cellpose 3 'nuclei'
mit ZWEI Kontrastfenstern als den zwei Eingangskanaelen das bestehende Ein-Kanal-Modell "ft" (c_wide, invertiert),
vor allem bei blassen Kernen?

Ergebnis vorweg: Nein. Beide Zwei-Kanal-Varianten liegen innerhalb des Rauschens von ft (gesamt) und bei blassen Kernen
im Test eher darunter (27/40 gegen 30/40). Es gibt keinen Grund, ft zu ersetzen.

## Daten und Aufteilung

Studie "ODReview reference" (Sandbox-Studie, 30 fertige Bilder, Ki67/C2C12, 20x), Wahrheit = bestaetigte Zellen (truth_raw fuers Training,
truth ohne Randkerne und ignorierte Bereiche fuers Zaehlen). Aufteilung wie bei ft, unveraendert:

- adapt: 14 Bilder (12 mit mindestens 5 Kernen fuers Training, 367 Kerne inklusive Rand). Drei Folds in
  `models/folds.json` (5, 5, 4 Bilder). Bewertung nur an den im Fold zurueckgehaltenen Bildern ("held-out"): 354 Kerne, davon 80 blass.
- test: 16 Bilder, 247 Kerne, davon 40 blass. Pro Variante genau einmal gezaehlt, mit dem Modell, das auf allen adapt-Bildern trainiert wurde.

Zaehlung wie bisher: IoU >= 0.5, Randabstand 5 px, "unsicher"/"offen" ignoriert (`models/evalmini.py`). Auswertung mit
Durchmesser 40, Flow-Schwelle 0.4, cellprob in {-1, 0, 1}.

## Kanaele

Alle Kanaele uint8, Kerne dunkel, fuers Netz invertiert (255 - x), je Bild in `models/prep/`.

| Datei | Definition |
|---|---|
| `<stem>_c_wide.npy` | `nkreview.detection.contrast.contrast_wide(rgb)`: lokaler Kontrast, Clip -80..6, nicht entrauscht, `255*clip((z+8)/10)` |
| `<stem>_app_c.npy` | `tools/window_study.window_images(rgb)["app_c"]`: lokaler Kontrast wie in der App angezeigt (Clip -20, entrauscht) |
| `<stem>_gamma.npy` | `window_images(rgb)["gamma"]`: Grau, gestreckt p1..p99.5, dann ^2.5 (spreizt das helle Ende) |

Varianten:

- A: Kanal 1 = 255 - c_wide, Kanal 2 = 255 - app_c
- B: Kanal 1 = 255 - c_wide, Kanal 2 = 255 - gamma
- C (Kontrolle): ein Kanal 255 - c_wide, also ft noch einmal mit demselben Skript auf allen adapt-Bildern

Pruefung c_wide: `contrast_wide` stimmt mit `window_images["wide"]` ueberein (mittlere Abweichung ca. 5e-6 Grauwerte, nur
Rundung). Wichtiger: das bestehende ft-Modell (App-Ordner der Sandbox) liefert auf diesen c_wide-Bildern im Test exakt die
Referenz 205/247 (dark 175/207, pale 30/40, false 79).

## Trainingsprotokoll

Wie `models/finetune.py` (ft): Start von den vortrainierten 'nuclei'-Gewichten, `train_seg` mit 200 Epochen, lr 0.005,
weight_decay 1e-5, nimg_per_epoch 40, min_train_masks 5, normalize True, Bilder mit weniger als 5 Kernen ausgelassen.
Einziger Unterschied bei A und B: Bild HxWx2 und `channels=[1,2]` (Cellpose-3-Netze haben 2 Eingangskanaele; Bewertung ebenfalls
`channels=[1,2]`). C und ft: HxW, `channels=[0,0]`. Pro Variante 3 Fold-Modelle + 1 Modell auf allen adapt-Bildern.
cellprob wird nur auf den adapt-Held-out-Folds gewaehlt (bester F1 aus -1, 0, 1), danach einmal Test.
GPU: M3, MPS. Ein Modell dauert 10 bis 12 Minuten.

## Befehle (Wiederholung)

Alles in `/private/tmp/claude-501/s/757897190278/scratchpad/models` (nicht im Scratchpad-Wurzelordner starten), Python = `.venv/bin/python` der Repo.

```
# 1. Kanaele (Sandbox-HOME, damit die Studie "ODReview reference" gefunden wird)
HOME=/private/tmp/claude-501/s/757897190278/scratchpad/home .venv/bin/python ft2_prep.py        # app_c, gamma (schreibt auch ein c_wide, siehe Stolperstein)
HOME=... .venv/bin/python ft2_prep_cwide.py                                                       # c_wide korrekt, ueberschreibt das aus Schritt 1
# 2. Training und Auswertung je Variante (Cellpose 3 per PYTHONPATH, im Skript gesetzt)
./ft2_run.sh A c_wide,app_c
./ft2_run.sh B c_wide,gamma
./ft2_run.sh C c_wide nofolds        # nur das Modell auf allen adapt-Bildern, cellprob -1 wie ft
# 3. Tabelle
python3 ft2_summary.py               # liest ft2.jsonl
```

Skripte (alle neu, in `models/`): `ft2_prep.py`, `ft2_prep_cwide.py`, `finetune2.py` (Training, Aufruf
`finetune2.py <ch1,ch2> <epochen> <ordner> <name> [fold=K]`), `ft2_eval.py` (Auswertung), `ft2_run.sh` (Ablauf je Variante),
`ft2_summary.py` (Tabelle, `pick <tag>` waehlt cellprob). Rohdaten: `models/ft2.jsonl` (eine Zeile pro Bild und cellprob).
Modelle: `models/ft2/<A|B|C>/models/<tag>_fold0..2` und `<tag>_all`. Nicht in den Modellordner der App kopiert.

## Ergebnisse

Gefunden / Wahrheit, cellprob je Variante auf adapt gewaehlt (bei A, B jeweils -1; C und ft: -1 wie im ft-Rezept).

| Modell | adapt held-out gefunden | dunkel | blass | falsch | Test gefunden | dunkel | blass | falsch |
|---|---|---|---|---|---|---|---|---|
| ft (Referenz, Ein-Kanal) | 270/354 | 237/274 | 33/80 | 55 | 205/247 | 175/207 | 30/40 | 79 |
| A: c_wide + app_c | 273/354 | 239/274 | 34/80 | 56 | 205/247 | 178/207 | 27/40 | 75 |
| B: c_wide + gamma | 269/354 | 239/274 | 30/80 | 51 | 203/247 | 176/207 | 27/40 | 80 |
| C: Kontrolle, Ein-Kanal neu trainiert | nicht gerechnet | | | | 205/247 | 175/207 | 30/40 | 79 |
| Stock nuclei, gleicher Input | 272/354 | 226/274 | 46/80 | 210 | 180/247 | | 29/40 | 173 |

F1 (2*gefunden / (Wahrheit + Vorhersagen)): ft adapt 0.795, A 0.799, B 0.798; Test ft 0.772, A 0.778, B 0.766, C 0.772.

cellprob (adapt held-out, gefunden / falsch):

| cellprob | A | B |
|---|---|---|
| -1 | 273 / 56 | 269 / 51 |
| 0 | 263 / 53 | 261 / 48 |
| 1 | 255 / 43 | 247 / 32 |

Je Fold bei cellprob -1 (gefunden/Wahrheit, falsch): ft 150/182 (13), 94/133 (16), 26/39 (26); A 147/182 (17), 95/133 (17), 31/39 (22);
B 147/182 (14), 90/133 (17), 32/39 (20). Fold 2 (nur 39 Kerne) hat das groesste Gewicht der Unterschiede.

Trainingszeiten (aus Zeitstempeln der gespeicherten Modelle, je Modell): A etwa 12, 11, 11, 11 Minuten (Folds 0 bis 2, alle), B
etwa 11, 10, 11, 12, C etwa 11. Gesamt ca. 1 h 40.

## Beobachtungen

1. Zwei Kanaele bringen insgesamt nichts: adapt +3 (A) und -1 (B) gegen ft, Test 0 (A) und -2 (B). Das liegt bei 354 bzw. 247 Kernen
   im Rauschen (Unterschiede von 2 bis 4 sind nicht von Zufall zu trennen).
2. Blasse Kerne: kein Gewinn. Adapt 34/80 (A) und 30/80 (B) gegen 33/80 (ft), im Test 27/40 bei beiden gegen 30/40. Der
   Unterschied von 3 Kernen im Test ist klein, geht aber in keinem Fall zu Gunsten der Zwei-Kanal-Modelle. Der Stock-Detektor
   findet im adapt-Teil weiterhin die meisten blassen Kerne (46/80), mit 210 falschen Treffern.
3. Falsche Treffer: A und B im Test 75 und 80 gegen 79, also gleich. B hat auf adapt etwas weniger falsche (51 gegen 55), A gleich viele.
4. cellprob -1 ist bei beiden Varianten der beste Wert (wie bei ft). Hoehere Werte tauschen gefundene gegen weniger falsche Kerne
   (cellprob 1: B 247 gefunden bei 32 falsch), schlagen ft aber nicht im F1.
5. Kontrolle C reproduziert ft bis auf die Zaehlung genau (205/247, 175/207, 30/40, 79 falsch). Das Training ist auf dieser Maschine
   also deterministisch (fester Seed). C misst deshalb KEIN Lauf-zu-Lauf-Rauschen; es zeigt nur, dass Skript und Daten ft
   sauber nachbilden. Das echte Trainingsrauschen (anderer Seed) ist nicht gemessen und wird auf 2 bis 4 Kerne geschaetzt.

## Stolperstein (ein erster Durchlauf ist verworfen)

`models/prep/` enthielt beim Start nur noch die `*_truth.npz`, die Eingabebilder fehlten. `prep.wide()` ergibt mit dem heutigen
`nkreview/detection/contrast.py` ein falsches c_wide: `local_contrast(rgb, denoise, clip=CLIP)` bindet den Standardwert beim
Import (Clip -20), das spaetere Setzen von `C.CLIP` in `prep.wide()` greift nicht mehr. Mit diesem c_wide fand das alte ft-Modell
nur 110/247 im Test, und der erste Durchlauf von A (167/247) und C (169/247) war entsprechend schlecht. Danach wurde c_wide mit
`contrast_wide()` neu erzeugt (Test des alten ft-Modells wieder 205/247) und alles neu trainiert. Die verworfenen Rohdaten liegen unter
`models/old_bad_cwide/`. Wer `prep.py` heute erneut laufen laesst, bekommt dasselbe falsche c_wide.

## Grenzen

- Nur 40 blasse Test-Kerne und 80 blasse adapt-Kerne; ein Unterschied von 3 Kernen (27 gegen 30) ist nicht belastbar.
- 12 Trainingsbilder aus einer Studie; die Folds sind klein (Fold 2: 39 Kerne).
- Je Variante ein Training pro Modell, ein Seed; Seed-Streuung nicht gemessen (siehe Beobachtung 5).
- Nur zwei Fensterpaare getestet (app_c, gamma als zweiter Kanal); andere Fenster (mid, coarse, od) oder drei Kanaele nicht.
- cellprob nur in {-1, 0, 1} und Durchmesser 40 fest, wie bei ft.
- Das dritte Eingangsfeld von Cellpose 3 (Kern-Kanal) ist hier der zweite Kanal; die Netze wurden fuer Zytoplasma plus Kern
  vortrainiert, die 'nuclei'-Gewichte kennen einen zweiten Kanal kaum. Das koennte erklaeren, warum er wenig bringt.

## Folgerung

ft bleibt. Zwei Kontrastfenster als Kanaele helfen bei blassen Kernen nicht. Wenn blasse Kerne das Ziel sind, bleibt der Weg ueber
mehrere unabhaengige Detektoren mit Zusammenfuehrung (R1d, R1e) oder mehr blasse Trainingskerne statt weiterer Eingangskanaele.
