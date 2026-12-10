# Contract: Oberfläche (Stationen, Fenster, Bilder-Leiste)

Jede Ansicht bekommt vor dem Bau ein Mockup hell/dunkel und Freigabe (Arbeitsweise).

## Ablauf-Kette
- Sieben Karten in fester Reihenfolge; jede zeigt Name, Zustand aus der Studie (z. B. „ft,
  InstanSeg“, „Fläche, Durchmesser, OD“), Fortschritt aus den Bildern, an/aus.
- Klick öffnet das Stationsfenster (eigenes Fenster, nicht der Inspektor).
- Nach jeder Änderung neu gezeichnet; Voraussetzungen mit „benötigt von …“ markiert.
- Reviewer: Fenster schreibgeschützt, Kopf „festgelegt von <Besitzer>, Version <n>“.

## Einstellungen-Fenster
Nur Lokal (Sprache, Theme, Konturfarben, Panels, Tasten, Bilder-Leiste) und Studie-Allgemein
(Name, Vorlage). Ergebnisrelevantes nur in Stationsfenstern; ⌘K findet beides.

## Inspektor
Ausgewähltes Objekt: Labels pro Gruppe (Regelwert/Urteil, bei blind verdeckt), Messgrößen,
gefunden von, Kern-Wahrscheinlichkeit, für den Besitzer alle Urteile. Keine Einstellungen.

## Bilder-Leiste
- Gruppen nach `group_by` (Standard: Rolle `proband`), Fortschritt pro Gruppe, Status pro Bild
  (offen, fertig, strittig, ausgeblendet ausgegraut).
- `N` / Knopf: nächstes offenes Bild, zuerst im selben Probanden; am Ende eines Probanden
  automatisch weiter mit Hinweis „<Proband> fertig“.
- Pfeil klappt auf einen Streifen mit Proband und Fortschritt.
- Rechtsklick und `Q`: Bildqualität (gut, eingeschränkt, unbrauchbar + Grund).

## Radialprofil und Knick
- Station Messen, Baustein „Radialprofil und Knick“: Erkennungsart (Standard steilste Stelle),
  Schwelle in % pro µm, Leitplanken, Aktion (markieren / kürzen / im Review entscheiden),
  Beispielprofil eines Kerns mit eingezeichnetem Knick.
- Review: innerer Rand gestrichelt; DECIDE bekommt „Trim“ (T); Bestätigen ohne Wahl = behalten;
  Liste: Filter „markierte Konturen“; Inspektor: Profil mit Knick.

## Konfliktrunde
Nur für den Besitzer; nur strittige Objekte; Mehrheitsurteil vorausgewählt; Einzelurteile mit
Reviewer-Namen sichtbar; Tasten wie im Review.
