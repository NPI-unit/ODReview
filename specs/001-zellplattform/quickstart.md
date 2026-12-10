# Quickstart: Prüfen, ob die Plattform funktioniert

## 1 Erkennung gegen den Referenzsatz

```bash
python tools/benchmark.py --set ~/ODReview-Referenz --detector current
```

Erwartet: Tabelle je Bild und Summe für den Prüfteil; gefunden dunkel ≥ 95 %, blass ≥ 90 %,
höchstens 1 Fehlvorschlag je 4 richtige (SC-001, SC-002). Ergebnis wird an die Erkennungsversion
gehängt.

## 2 Messung unverändert

```bash
python tests/test_core.py
```

Erwartet: OD eines Kerns ist vor und nach dem Einzeichnen weiterer Kerne gleich (SC-004).

## 3 Durchgang in der App

1. App starten, neue Studie aus Vorlage `od_pos_neg`, Ordner `~/Desktop/test`.
2. „Compute“: jedes Bild bekommt Vorschläge.
3. „Review“: Kerne mit 1/2/0 durchgehen, am Ende Ganzbild, einen fehlenden Kern einzeichnen,
   Enter.
4. Export: Tabelle enthält nur bestätigte Kerne, mit Klasse und OD.

## 4 Anpassen

Nach ≥ 500 Entscheidungen „Adapt detection“: neue Version wird auf dem Prüfteil verglichen und
nur übernommen, wenn sie besser ist.
