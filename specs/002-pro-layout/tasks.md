# Tasks: 002 Pro-Layout

Reihenfolge nach E12. Jeder Schritt einzeln benutzbar; danach alle Tests und Screenshots hell und dunkel.

## Schritt 0: Entwurf

- [X] T201 Entwurf im Canvas, Seite „Pro layout“ (Grundanordnung, Bild auf Bildschirm 2, ⌘K, Neu rechnen; hell und dunkel)

## Schritt 1: Gerüst (US 1)

- [X] T202 PySide6-QtAds 5.1.1 installiert, in `requirements.txt` und `requirements-lock-macos.txt` gepinnt (E11)
- [X] T203 `nkreview/qt/docking.py`: vier Bereiche, QtAds oder Rückfall QDockWidget, Anordnung speichern, zurücksetzen, verlorene Fenster zurückholen
- [X] T204 `app.py`: Bild, Ablauf, Bilder, Inspektor als Bereiche; obere Leiste (Studie, Image reviewed, Settings); Statusleiste (Status, Zoom); Ansicht-Menü mit Bereichen und „Reset Layout“; Anordnung in app.json
- [X] T205 `style.py`: Farben für QtAds-Tabs, Titelleisten, Trenner und die Rückfall-Docks
- [X] T206 `tests/test_docking.py`: herausziehen, zurücksetzen, wiederherstellen, mit und ohne QtAds
  - Hinweis: Der Ablauf-Bereich enthält bis Schritt 3 nur einen Knopf „Open Workflow…“, der den bisherigen Editor öffnet.
  - Offen: Im Rückfall-Modus ohne QtAds ist der Bildbereich im Dunkelmodus zu dunkel hinterlegt.

## Schritt 2: ⌘K-Suche (US 2)

- [X] T207 Suchfenster mit Gruppen Befehle, Bilder, Einstellungen, Notizen; DE/EN, unscharf, zuletzt benutzte oben
- [X] T208 Notizen aller Bilder einlesen (vorerst bei jedem ⌘K; bei sehr großen Studien zwischenspeichern)
- [X] T209 Ziele: Befehl ausführen, Bild öffnen, Schritt + Feld im Ablauf, Bild + Kern/Kreis + Reiter Notes

  - Felder: Beschriftungen der Einstellungsseiten; ausgeblendete Felder (z. B. Cellpose-Werte bei InstanSeg) öffnen nur die Seite.

## Schritt 3: Ablauf als Bereich (US 3)

- [X] T210 PipelineEditor vom Dialog zum Bereich; eigener Schritt-Inspektor; Einstellungsseiten einspaltig
- [X] T211 Entwurfsleiste „n changes not applied“ mit Apply/Discard; Bild-Bereich nutzt bis Apply den alten Ablauf
- [X] T212 Frage beim Studienwechsel und Schließen; Rettungsdatei nach Absturz
  - Ablauf-Bereich: Editor eingebettet, Schritt-Inspektor per Trenner verbreiterbar; Einstellungsseiten einspaltig (Formulare mit Beschriftung über dem Feld, Objektiv-Bild über den Kacheln).
  - Offen: Die Seiten Bilder, Objektiv und I₀ sind bei 360 px noch breiter als der Inspektor (lange Auswahltexte, Dateinamen-Teile) und scrollen seitlich, bis man ihn breiter zieht.
  - Rettungsdatei: `workflow_draft.json` im App-Ordner, nach Apply oder Discard gelöscht.

## Schritt 4: Neu rechnen (US 4)

- [ ] T213 Einmal gerechnet ist fest; neuer Ablauf nur für nie gerechnete Bilder
- [ ] T214 Rechtsklick „Re-run with current workflow…“ für ein Bild oder eine Auswahl, Warnung, Zurücksetzen, Sicherung
