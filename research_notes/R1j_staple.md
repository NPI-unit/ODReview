# R1j Fenster nach Zuverlässigkeit gewichten (STAPLE-Prinzip)

Datum: 10.12.2026. Skript: `tools/staple.py`, Eingabe `candidates.npz` und `images.json` aus
`tools/window_study.py` (R1d/R1e, Vertrauens-Zusammenführung). Ergebnisse: `r1d/staple.json` im Scratchpad.

## Frage
Die 17 Fenster-Detektoren sind "Bewerter". STAPLE (Warfield 2004) schätzt ohne Wahrheit, wie oft jedes
Fenster einen echten Kern meldet (Sensitivität p) und einen falschen auslässt (Spezifität q), und
daraus für jeden Kandidaten die Wahrscheinlichkeit W, dass er echt ist. Hilft diese Gewichtung,
besonders bei blassen Kernen?

## Vorgehen
- Kandidaten: die zusammengeführten Objekte aller Fenster (Umriss vom ersten vertrauten Fenster).
  Stimmen: Spalten `found_<fenster>`.
- **staple:** EM je Bild, keine Wahrheit (Start p = q = 0,9).
- **bayes:** p und q aus der Wahrheit der Anpassungsbilder gezählt (gewichtete Abstimmung).
  Anpassung: ein Bild ausgelassen; Prüfteil: p, q aus allen Anpassungsbildern.
- Fenstersätze: alle 17; ft + wide_l + app_c + gamma (beste Kombination aus R1e).
- Schwelle auf W auf den Anpassungsbildern gewählt (Ziel 2 mal blass + dunkel − 0,5 mal falsch wie R1e);
  der Prüfteil wird einmal gezählt.

## Ergebnis (Prüfteil, 208 dunkel, 40 blass)

| Verfahren | Schwelle | gefunden (dunkel/blass) | falsch |
|---|---|---|---|
| ft allein | | 206 (176/30) | 81 |
| App heute | | 154 (152/2) | 112 |
| staple, alle 17 | 0,9 | 192 (172/20) | 123 |
| bayes, alle 17 | 0,05 | 205 (182/23) | 126 |
| staple, 4 Fenster | 0,1 | 217 (188/29) | 307 |
| bayes, 4 Fenster | 0,2 | 210 (180/30) | 107 |

Erreichbar wären im Prüfteil höchstens 227 (195/32): so viele Kerne decken die Kandidaten aller
Fenster überhaupt ab.

## Deutung
- **STAPLE ohne Wahrheit** sieht die vielen ähnlichen Kontrastfenster als unabhängige Bewerter.
  Weil sie dieselben Fehler machen, bekommen sie zu viel Gewicht. ft gilt dann nur als mittelgut
  (p 0,81 bei allen 17), app_c als fast nutzlos. Ergebnis: weniger blasse Kerne, mehr Fehlvorschläge.
- **Mit Wahrheit gezählt** bekommt ft fast alles Gewicht (p 0,97, q 0,96). Die Abstimmung wird
  damit praktisch "ft plus ein paar Zusatzkerne": 4 dunkle mehr, 26 Fehlvorschläge mehr, blass gleich.
- **Einschränkung:** ft ist auf den Anpassungsbildern trainiert. Dort sieht es zu gut aus
  (329/354), deshalb sind die gezählten Gewichte für ft zu hoch. Mit Held-out-ft (R1i: 270/354)
  wäre ft etwas schwächer gewichtet. Am Ergebnis "kein Gewinn bei blassen Kernen" ändert das wenig,
  weil die Kandidaten nur 2 blasse mehr abdecken als ft.

## Fazit
Gewichtetes Zusammenführen bringt nichts. ft allein bleibt am besten. Der Engpass sind nicht die
Gewichte, sondern dass kein Fenster die fehlenden blassen Kerne überhaupt vorschlägt.

## Wiederholen
```bash
.venv/bin/python tools/staple.py /private/tmp/claude-501/s/757897190278/scratchpad/r1d
```
