# R1l Knick im Radialprofil: Standardwerte am Blind-Satz (spec 003, T026)

Stand 10.12.2026. Werkzeug: `tools/rim_check.py`, Blind-Satz P2ME02R2 (7 Bilder, 20×,
0,25 µm/px), Konturen des Feinabgestimmten Kernmodells (ft), 165 Kerne.
I₀ für die Prüfung: 95. Perzentil des Grauwerts abseits aller Kerne (nicht die I₀-Felder der Studie).

## Ergebnis

| Schwelle (%/µm) | Saum ≤ 30 % | ≤ 40 % | ≤ 50 % |
|---|---|---|---|
| 20 | 8 | 8 | 8 |
| **30 (Standard)** | 6 | **6** | 6 |
| 40 | 1 | 1 | 1 |
| 60 | 0 | 0 | 0 |

- Steilster Abfall: Median 21 %/µm, 90. Perzentil 37 %/µm.
- 126 der 165 Kerne haben ihn im äußersten Schritt (0,5 µm): normale Randunschärfe, die
  Untergrenze 1 µm schließt sie aus (39 davon lägen sonst über 30 %/µm).
- Die Obergrenze (40 % des Radius) ändert hier fast nichts.

## Offen

Galerie `R1l_knick_galerie.png`: die 6 Kerne mit Knick, steilster zuerst; grün die ganze Kontur,
magenta gestrichelt die gekürzte. Finn beurteilt, ob die Kontur dort wirklich zu groß ist.
Bis dahin bleiben die Standardwerte (30 %/µm, 1 µm, 40 %).
