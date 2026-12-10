# Contract: Studien-Datei und Signatur

`studien/<name>.json` (Felder: `data-model.md`, Study) und `studien/<name>.sig`.

## Signatur
- Signiert wird `json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))`
  von allem außer `reviewers[*].issued_at` und lokalen Feldern.
- `.sig` = {"key_id", "version", "signature": base64(Ed25519)}.
- Prüfung beim Öffnen eines Pakets und beim Zurückkommen: ok / „verändert, nicht vom Besitzer“ /
  „unsigniert (vor 0.12)“. Ergebnis wird angezeigt, nie blockiert (Spec 6 B).

## Stationen ↔ Graph (research R10)
| Station | Knotentypen | Felder der Studie |
|---|---|---|
| Bilder | import, objective | roles, Vergrößerungen |
| Erkennung | propose × n, merge | models |
| Kern-Wahrscheinlichkeit | check | probability |
| Review | review | rounds, blind |
| Labels | classify | label_groups, image_quality, blind |
| Messen | i0, measure | measures, i0, stain |
| Export | export | Spalten aus measures und label_groups |

Abgeschaltete Station = Knoten `enabled: false`. Reviewer: Stationen schreibgeschützt.
