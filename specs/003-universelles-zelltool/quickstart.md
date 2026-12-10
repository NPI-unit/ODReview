# Quickstart: Universelles Zell-Tool prüfen

Voraussetzungen: `.venv` wie bisher; Tests offscreen mit
`QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_x.py`; für die UI-Prüfung eine
Sandbox-Kopie (`HOME=<scratch>/home`), nie die echten Studien. Referenzsatz („ODReview
reference“) und Blind-Satz („Blind P2ME02R2“) für Erkennungsänderungen.

## Stufe 1 Bilder-Leiste
- `tests/test_sidebar.py`: Gruppen nach Proband, nächstes offenes Bild springt im Probanden und
  danach zum nächsten, ausgeblendete Bilder werden übersprungen.
- Von Hand: Leiste einklappen, Filter „nur offene“, N am letzten Bild eines Probanden → Hinweis.
- Ergebnis: Screenshots hell/dunkel.

## Stufe 2 Datenmodell
- `tests/test_migration_v2.py`: alle 7 Review-Dateien des Blind-Satzes (Kopie) und die der
  Referenzstudie umwandeln; Zahlen vorher = nachher (bestätigte Kerne, Klassen, OD).
  Sicherung liegt in `backup-0.11/`.
- `tests/test_measures.py`: Kreis r = 10 px → Fläche ≈ 314, Durchmesser ≈ 20, Rundheit ≈ 1;
  OD-Baustein = `measure_cell` am selben Kern.
- `tests/test_labels.py`: Regel OD ≥ 0,1 → Regelwert; Urteil getrennt; Export hat beide Spalten.
- Export einer Studie vorher/nachher: gleiche Zeilen, neue Spalten.

- `tests/test_rim.py`: synthetischer Kern mit Hintergrundsaum 2 µm → Knick bei 2 µm, gekürzte
  Fläche passt; weicher Rand ohne Saum → kein Knick; Saum > 40 % → kein Knick. Einstellung von
  „markieren“ auf „kürzen“ umstellen → Export ändert die gezählte Fassung, Einzelentscheidungen
  bleiben.
- Blind-Satz: Anzahl markierter Kerne mit den Standardwerten, Stichprobe gegen Finns Urteil.

## Stufe 3 Ablauf-Kette
- `tests/test_chain.py`: Graph ↔ Stationen hin und zurück ohne Verlust; OD einschalten schaltet
  I₀ ein; Regel auf Fläche schaltet Fläche ein.
- Von Hand: Modell umstellen → Karte Erkennung zeigt es sofort; Reviewer-Modus → schreibgeschützt.

## Stufe 4 Erkennung
- `tests/test_merge_rank.py`: ein Modell → identisch mit heute; zwei Modelle → Kontur vom
  ranghöheren, `found_by` vollständig.
- `tools/benchmark.py` (Referenz, Prüfteil) und `tools/blind_eval.py`: gefundene Kerne dürfen
  nicht sinken (Grundsatz I); Runde 1 ≈ dunkle, Runde 2 ≈ blasse Kerne (vgl. research R6).
- Ausgeblendete Objekte: Anzahl im Rundenkopf, „zeigen“ holt sie zurück.

## Stufe 5 Mehrere Reviewer
- `tests/test_package.py`: Paket hin, Urteile als zweiter Reviewer, Paket zurück, zusammenführen
  → beide Urteile da, nichts überschrieben; manipulierte `study.json` → „verändert“.
- `tests/test_agreement.py`: Kappa gegen Handrechnung (Beispiel aus Lehrbuch, 2 und 3 Reviewer).
- Von Hand: Konfliktrunde zeigt nur strittige Objekte mit Mehrheitsvorschlag.

## Stufe 6 Lernen
- Knopf erscheint ab 40 neuen Endergebnissen; Lernen auf Blind-Satz; Vergleich alt/neu auf
  zurückgelegten Probanden; Übernahme nur per Klick; zurückschalten möglich.
