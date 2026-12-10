# Contract: Messbaustein

```python
class Measure:
    key: str            # "area", "od_mean"
    label: str          # tr()-Text für die Oberfläche
    unit_px: str        # "px²"
    unit_um: str        # "µm²"
    needs: frozenset    # ⊆ {"contour", "original", "i0", "stain", "pixel_size"}
    columns: tuple      # Exportspalten, z. B. ("area_um2",)
    def compute(self, ctx, mask) -> dict[str, float]: ...
```

- `ctx`: Originalbild (nie das Kontrastbild), Pixelgröße oder None, I₀ des Objekts, Färbung.
- `mask`: bool-Maske des Objekts im Ausschnitt plus Versatz.
- Ohne `pixel_size` liefert ein Baustein Pixelwerte und die Spalte endet auf `_px`.
- Fehlt eine Voraussetzung, wirft der Baustein nicht, sondern die Registry meldet sie vorher
  (`missing(study) -> list[str]`).
- Gleiche Eingabe, gleiches Ergebnis (Grundsatz II); Test pro Baustein an synthetischen Masken
  (Kreis mit bekanntem Radius, Ellipse) und für OD gegen `measure.measure_cell`.

Sonderfall `radial_rim`: liefert neben Spalten (`rim_um`, `rim_flag`, `od_mean_trimmed`, …) die
gekürzte Maske; die Registry gibt sie an alle anderen Bausteine weiter, wenn die Kontur gekürzt
gilt (Einstellung `trim` oder Entscheidung `trim`). Ganz/gekürzt stehen beide im Export.

Start-Katalog: `area`, `perimeter`, `diameter_eq`, `radius_eq`, `axis_major`, `axis_minor`,
`circularity`, `solidity`, `intensity_<kanal>`, `od_mean`, `od_sum`, `radial_rim`.
