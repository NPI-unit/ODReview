# Research: Universelles Zell-Tool (Phase 0)

Stand 10.12.2026. Jede offene Frage aus Spec und Technical Context mit Entscheidung, Begründung
und verworfenen Alternativen. Befunde aus dem Code sind mit Datei angegeben.

## R1 Wo das neue Datenmodell gespeichert wird
- **Entscheidung:** Die Review-Datei pro Bild bleibt der Speicherort und bekommt `schema: 2`
  mit `objects`, `labels`, `image_labels`, `reviewers`. Felder von schema 1 werden beim ersten
  Öffnen umgewandelt; das Original wird nach `.nk_cache/backup-0.11/` kopiert.
- **Begründung:** Alles pro Bild liegt schon dort (`state.Review`); Pakete, `move_image` und der
  Cache-Abgleich kennen die Datei. Eine Datenbank wäre eine zweite Wahrheit.
- **Verworfen:** SQLite pro Studie (schlecht in Paketen zu verschicken und zusammenzuführen);
  eine Datei pro Reviewer und Bild (verdoppelt Konturen, Zusammenführen schwerer).

## R2 Objekt-Identität über Modelle, Neurechnen und Reviewer
- **Entscheidung:** Objekt-IDs sind stabil pro Bild. Konturen aus der Segmentierung behalten die
  heutigen IDs (1..n), gezeichnete die heutige `MANUAL_ID_BASE`-Reihe, Kandidaten bekommen beim
  Bestätigen eine ID wie heute. Neurechnen ordnet über IoU ≥ 0,5 zu. Zeichnen zwei Reviewer
  dasselbe Objekt neu, gelten Konturen mit IoU ≥ 0,5 als dasselbe Objekt (Spec „Offen“).
- **Begründung:** IoU 0,5 ist die Zuordnungsregel der ganzen Auswertung (`detection/evaluate.py`).
- **Verworfen:** UUID pro Objekt (bricht alle Review-Dateien und den Export ohne Gewinn).

## R3 Messbausteine
- **Entscheidung:** `nkreview/measures/` mit einer Registry. Ein Baustein ist eine Klasse mit
  `key`, `label`, `unit` (px- und µm-Fassung), `needs` (Teilmenge von `contour`, `original`,
  `i0`, `stain`, `pixel_size`), `columns` und `compute(ctx, mask) -> dict`. Form aus
  `skimage.measure.regionprops`, OD über das vorhandene `measure.measure_cell` (I₀-Felder fest).
- **Begründung:** Spec 2 (fester Katalog, intern Module). Vorhandener OD-Code bleibt unverändert,
  Grundsatz II.
- **Verworfen:** Formeln (Spec: nicht gewollt); Plugins aus Dateien (für Anwender nicht nutzbar).

## R4 Zusammenführen nach Rangfolge
- **Entscheidung:** `detection/merge.py` bekommt die Modellliste in Rangfolge. Objekte mit
  IoU ≥ 0,3 (heute `SAME_IOU`) gelten als dasselbe; Kontur vom ranghöchsten Modell; `found_by`
  = Liste aller Modelle. Objekt, das zu > 50 % in einem ranghöheren liegt, ohne es zu treffen,
  wird verworfen (heutige Regel). `nuclei_ft` kommt in die Registry der Vorschlagsgeber.
- **Begründung:** Spec 4. Mit einem Modell ist das Ergebnis identisch mit heute (Test).
- **Verworfen:** STAPLE/Mehrheit als Wahrheit (R1j: schlechter als ft allein).

## R5 Prüfmodell: Merkmale und Übergang
- **Entscheidung:** Merkmal `by_<modell>` und `votes` beziehen sich auf die Namen der
  eingeschalteten Modelle; das Prüfmodell speichert, für welche Modellliste es gelernt hat. Passt
  die Liste der Studie nicht, ist es aus („noch nicht gelernt“) und es wird nur nach Runde
  sortiert. Die heutige Version `20261207-165816` (Merkmal „dab“ = alte Segmentierung) wird nicht
  übernommen.
- **Begründung:** Heute bedeutet `by_dab` ft, beim Training die alte Segmentierung (Übersicht,
  Schwachstelle 1). Weil das Prüfmodell nur noch sortiert, kostet das Abschalten keine Kerne.
- **Verworfen:** Altes Modell weiterverwenden (falsche Merkmalsbedeutung).

## R6 Runden nach Übereinstimmung
- **Entscheidung:** `review/queue.py`: Runde 1 = `len(found_by) >= N` (N pro Studie, Standard
  2, bei einem Modell 1), Runde 2 = Rest, Runde 3 = ganzes Bild. Innerhalb einer Runde nach
  Kern-Wahrscheinlichkeit, sonst Lesereihenfolge (heutige Sortierung).
- **Befund:** Blind-Satz R1k: beide Modelle → 58 dunkle Kerne, nur ft → 59 blasse; die Runden
  behalten also ihre Bedeutung „dunkel/blass“.

## R7 Sichtbares Ausblenden
- **Entscheidung:** Objekte mit Wahrscheinlichkeit unter der Schwelle haben Status `hidden`, im
  Rundenkopf „n ausgeblendet, zeigen“. Sie zählen als offen, bis sie entschieden sind, und gehen
  nicht in Zählungen.
- **Verworfen:** stilles Verwerfen (heute, `detect.keep`), Spec 4.

## R8 Lernen in der App
- **Entscheidung:** Merkmale sammelt die App (`adapt/checker_data.py`), trainiert wird im
  Rechenteil-Python per Unterprozess (`adapt/fit_checker.py`, scikit-learn ist dort, nicht in der
  App-Umgebung). Vorschlag ab 40 neuen Endergebnissen seit dem letzten Lernen (einstellbar).
  Zurückgelegt werden 20 % der Bilder, nach Proband getrennt.
- **Begründung:** Spec 5; App-Umgebung bleibt schlank (Grundsatz V).
- **Verworfen:** scikit-learn in die App (≈ 40 MB für eine selten genutzte Funktion).

## R9 Signatur und Review-Keys
- **Entscheidung:** `cryptography` Ed25519 wie `ErysReview/erysreview/license.py`. Beim ersten
  Verschicken erzeugt die App einen Owner-Schlüssel (`keys/owner.pem`, nur lokal). Signiert wird
  der kanonische JSON-Text der Studien-Einstellungen (sortierte Schlüssel). Review-Key = kurzer
  Datensatz {Name, ID `R-XXXX`, Studie, Version}, vom Owner signiert. Jede Entscheidung trägt die
  Key-ID.
- **Begründung:** Spec 6 B (erkennen, nicht verhindern); Technik bekannt (Grundsatz IV).
- **Verworfen:** HMAC mit geteiltem Geheimnis (Reviewer hätte das Geheimnis).

## R10 Ablauf-Kette und Graph
- **Entscheidung:** Die Studie speichert weiter `pipeline` (Graph, `pipeline/graph.py`). Die
  sieben Stationen sind feste Gruppen von Knotentypen: Bilder = import+objective, Erkennung =
  propose×n+merge, Kern-Wahrscheinlichkeit = check, Review = review, Labels = classify,
  Messen = i0+measure, Export = export. `chain.py` liest und schreibt nur über diese Abbildung.
  Vorlagen `od_today` und `two_stage` werden beim Laden in die Kette übersetzt.
- **Begründung:** Spec 8; Runner und Fingerabdruck (`Review.workflow`) bleiben gültig.
- **Verworfen:** Graph abschaffen (bricht Runner, Spec 001 FR-017).

## R11 Abhängigkeiten zwischen Stationen
- **Entscheidung:** Jeder Messbaustein und jede Regel melden `needs`. Die Kette schaltet
  Voraussetzungen selbst ein (OD → I₀-Felder und Färbung unter Messen; Regel auf Fläche →
  Baustein Fläche) und zeigt „von OD benötigt“. Abschalten einer benötigten Sache fragt nach.
- **Begründung:** Spec 8 (Finn: der Ablauf legt fest, was gebraucht wird).

## R12 Zwei Einstellungsbereiche
- **Entscheidung:** Lokal in `app.json` (vorhanden, `_recall`): Sprache, Theme, Konturfarben,
  Panels, Bilder-Leiste, Bildpfade pro Studie, Modellpfade. Studie in der Studien-JSON: alles, was
  die Stationen festlegen, Name, Vorlage, Rollen, Version, Besitzer. Ordnerpfade wandern von der
  Studie nach lokal (`folders` bleibt in der Studie als Vorschlag für den Besitzer).
- **Begründung:** Spec 6 und 8 (Pfade sind rechnerabhängig).

## R13 Bilder erkennen
- **Entscheidung:** Bild-ID = Dateiname + SHA-256 der Datei. Beim Öffnen eines Pakets sucht die
  App im gewählten Ordner nach passenden Prüfsummen. Pakete enthalten die Bilder nur, wenn man es
  beim Verschicken ankreuzt (Standard aus: TIFFs sind 10–30 MB).
- **Verworfen:** Pfad als ID (rechnerabhängig); nur Name (Namen wiederholen sich zwischen Tagen).

## R14 Übereinstimmung zwischen Reviewern
- **Entscheidung:** Cohen-Kappa bei 2 Reviewern, Fleiss-Kappa ab 3, pro Label-Gruppe und für die
  Existenz; eigene Umsetzung mit numpy in `agreement.py` (wenige Zeilen, Test gegen Handrechnung).
- **Verworfen:** statsmodels (große Abhängigkeit für eine Formel).

## R15 Radialprofil und Knick
- **Entscheidung:** Profil über die Distanztransformation der Maske vom Rand nach innen in
  Schritten von 0,5 µm (1 px ohne Pixelgröße), Mittel der Pixel-OD pro Schritt, leicht geglättet
  (gleitendes Mittel über 3 Schritte). Kernmitte = Mittel der innersten 30 % des Radius.
  Steilste Stelle (B): größter Abfall pro µm, relativ zur Kernmitte; Knick, wenn > Schwelle und der
  Saum außen davon 1 µm bis 40 % des Radius breit ist. Kürzen = Maske mit der Distanz > Saumbreite
  (Erosion um den Saum), Form bleibt.
- **Begründung:** Distanz vom Rand ist genau die Größe, um die gekürzt wird; die heutige
  `measure.radial_profile` nutzt dieselbe Distanztransformation, nur relativ.
- **Verworfen:** Kreis um die Mitte (verliert Form, Spec); absolute Steigung (färbungsabhängig).
- **Offen bis zur Prüfung:** Standardwerte 30 %/µm, 1 µm, 40 % am Blind-Satz gegen Finns Urteil
  „Kontur zu groß“ prüfen, bevor sie feststehen.

## Offene Punkte aus der Spec, hier entschieden
- Nächste Anwendung außer Ki67-OD: unbekannt; der Katalog startet mit Form-Bausteinen und OD,
  weil beide vorhandenen Code nutzen.
- „Genug neue Entscheidungen“: 40, einstellbar (R8).
- Pakete mit oder ohne Bilder: ohne, Häkchen beim Verschicken (R13).
- Kontur-Vergleich zwischen Reviewern: IoU ≥ 0,5 (R2).
