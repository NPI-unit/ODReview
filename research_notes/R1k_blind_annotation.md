# R1k Blind eingezeichnet: wie gut ist ft?

Datum: 10.12.2026. Skript: `tools/blind_eval.py`, Rohdaten `blind/blind_eval.json` im Scratchpad.

## Vorgehen
- Studie „Blind P2ME02R2“, Ordner `Desktop/test`, 7 Bilder (P2ME02R2 013 bis 019).
  Eingezeichnet ohne jeden Vorschlag: keine Konturen, keine Kandidaten.
- Gezeichnete Kerne mit „nucleus“ sind die Wahrheit. Kerne, die als „unsure“ markiert sind,
  zählen weder als Treffer noch als verpasst. Ein Vorhersageobjekt auf einem unsicheren Kern
  zählt nicht als Fehlvorschlag.
- ft (Cellpose 3 nuclei, nachtrainiert) lief im Scratchpad, nicht im Cache der Bilder.
  Zum Vergleich: die alte InstanSeg-Segmentierung, die schon im Ordner lag (App vor ft).
- Zählung wie im Referenzsatz: IoU ≥ 0,5, Randabstand der Studie, blass = weniger als
  15 Grauwerte dunkler als der lokale Hintergrund.
- Gruppen: **neu** = 014, 016, 019, von ft nie gesehen. **adapt** = 013, 015, 017, dort
  hat ft trainiert. **Prüfteil** = 018, schon im Referenz-Prüfteil.

## Ergebnis

| Gruppe | sichere Kerne (dunkel/blass) | unsicher | ft gefunden (dunkel/blass) | ft falsch | InstanSeg gefunden (dunkel/blass) | InstanSeg falsch |
|---|---|---|---|---|---|---|
| neu | 15 (12/3) | 8 | 13 (12/1) | 17 | 12 (12/0) | 25 |
| adapt | 89 (37/52) | 4 | 82 (37/45) | 36 | 37 (37/0) | 41 |
| Prüfteil | 3 (2/1) | 2 | 2 (2/0) | 4 | 2 (2/0) | 11 |
| alle | 107 (51/56) | 14 | 97 (51/46) | 57 | 51 (51/0) | 77 |

Von den unsicheren Kernen trifft ft 6 von 14, InstanSeg 2.

## Deutung
- **Dunkle Kerne:** Beide Modelle finden alle 51.
- **Blasse Kerne:** Hier liegt der ganze Unterschied. ft findet 46 von 56, InstanSeg keinen.
  Allerdings stammen 45 der 46 aus den Bildern, auf denen ft trainiert hat.
- **Bilder, die ft nie gesehen hat (neu):** Dort gibt es nur 3 blasse sichere Kerne, ft findet 1.
  Das ist zu wenig, um etwas über blasse Kerne auf neuen Bildern zu sagen.
- **Fehlvorschläge:** ft macht weniger als InstanSeg (57 statt 77), aber immer noch mehr,
  als es Kerne findet, wenn man nur die neuen Bilder nimmt (17 falsche bei 13 gefundenen).
  Ob ein Teil davon Kerne sind, die beim Einzeichnen fehlen, ist nicht geprüft.

## Grenzen
- Kleine Stichprobe: auf den neuen Bildern 15 sichere Kerne, davon 3 blass.
- Eine Person, ein Durchgang, kein Abgleich mit der Referenz-Wahrheit derselben Bilder
  (013, 015, 017, 018 sind auch im Referenzsatz eingezeichnet).
- Stand der Review-Dateien um 13:25; danach Gezeichnetes ist nicht enthalten.

## Wiederholen
```bash
.venv/bin/python tools/blind_eval.py
```

## Nachprüfen in der App (10.12.2026)
`tools/blind_to_review.py` hat die 57 Fehlvorschläge von ft als Kandidaten der Runde 2 in die Studie
gelegt (2 davon am Rand, ausgeblendet) und die 10 verpassten Kerne mit einem Kommentarkreis
„ft missed this nucleus (blind check)“ markiert. Sicherung der Review-Dateien vorher und die ft-Masken:
`/Volumes/INTENSO/01_UNI/05_Boyi/ODReview_Forschung/R1k_blind_backup/`.
Ein bestätigter Kandidat wird ein gezeichneter Kern; danach `tools/blind_eval.py` erneut laufen
lassen, dann zählt er als gefunden statt als falsch.

## Nach dem Labeln (10.12.2026, Stand 13:40 ff.)
Gelabelt wurden die Kandidaten von 014 (5 Kern, 2 kein Kern, 4 unsicher) und 018 (2 kein Kern,
2 unsicher). 015, 016, 017, 019 sind noch offen (19 Kandidaten), sie zählen weiter als falsch.
013: Die Kandidaten und Kreise wurden von der laufenden App überschrieben (das Bild war offen,
als sie geschrieben wurden); dort sind stattdessen 10 Kerne von Hand dazugekommen (7 Kern, 3 unsicher).
Als „unsicher“ gelabelte Kandidaten zählen jetzt wie gezeichnete unsichere Kerne.

| Gruppe | sicher (dunkel/blass) | unsicher | ft (dunkel/blass) | ft falsch | InstanSeg (dunkel/blass) | InstanSeg falsch |
|---|---|---|---|---|---|---|
| neu (014, 016, 019) | 20 (13/7) | 11 | 18 (13/5) | 8 | 13 (13/0) | 24 |
| adapt (013, 015, 017) | 96 (39/57) | 7 | 86 (39/47) | 29 | 39 (39/0) | 39 |
| Prüfteil (018) | 2 (2/0) | 5 | 2 (2/0) | 2 | 2 (2/0) | 10 |
| alle | 118 (54/64) | 23 | 106 (54/52) | 39 | 54 (54/0) | 73 |

Vorsicht: Ein bestätigter Kandidat trägt die Kontur von ft und passt deshalb immer zu ft.
Das zählt richtig als „ft hat ihn gefunden“, die Kontur selbst ist damit aber nicht geprüft.

## Stand nach dem zweiten Labeln (10.12.2026)
Gelabelt: 013 (neu eingespielt: 6 Kern, 10 unsicher), 014, 016, 018. Noch offen: 015 (9), 017 (4),
019 (2) Kandidaten; sie zählen als falsch, sind aber nicht geprüft.

| Gruppe | sicher (dunkel/blass) | unsicher | ft (dunkel/blass) | ft falsch (davon abgelehnt/offen) | InstanSeg (dunkel/blass) | InstanSeg falsch |
|---|---|---|---|---|---|---|
| neu (014, 016, 019) | 22 (14/8) | 12 | 20 (14/6) | 5 (3/2) | 14 (14/0) | 23 |
| adapt (013, 015, 017) | 102 (42/60) | 17 | 92 (42/50) | 13 (0/13) | 41 (41/0) | 34 |
| Prüfteil (018) | 2 (2/0) | 5 | 2 (2/0) | 2 (2/0) | 2 (2/0) | 10 |
| alle | 126 (58/68) | 34 | 114 (58/56) | 20 (5/15) | 57 (57/0) | 67 |

Von ft durch Labeln bestätigt, als Kern gefunden: 13 Kandidaten. Als sicher geprüfter Fehlvorschlag
bleiben nur 5. Auf den neuen Bildern: ft 6 von 8 blassen Kernen, InstanSeg 0.

## Stand nach dem dritten Labeln (10.12.2026)
Alle Kandidaten gelabelt außer 017 (4) und 019 (2). „Unsicher“ ist ein eigenes Label (Finn):
es zählt weder als Treffer noch als Fehler und wird in einer eigenen Spalte geführt.

| Gruppe | sicher (dunkel/blass) | unsicher | ft (dunkel/blass) | ft trifft unsicher | ft falsch (abgelehnt/offen) | InstanSeg (dunkel/blass) | InstanSeg trifft unsicher | InstanSeg falsch (ungeprüft) |
|---|---|---|---|---|---|---|---|---|
| neu (014, 016, 019) | 22 (14/8) | 12 | 20 (14/6) | 8 | 5 (3/2) | 14 (14/0) | 2 | 23 |
| adapt (013, 015, 017) | 105 (41/64) | 22 | 95 (41/54) | 20 | 5 (0/4) | 41 (40/1) | 3 | 34 |
| Prüfteil (018) | 3 (2/1) | 4 | 2 (2/0) | 3 | 2 (2/0) | 2 (2/0) | 1 | 10 |
| alle | 130 (57/73) | 38 | 117 (57/60) | 31 | 12 (5/6) | 57 (56/1) | 6 | 67 |

Ein Fehlvorschlag in „adapt“ hat keinen Kandidaten (Zeichnung danach geändert); er zählt als falsch.
