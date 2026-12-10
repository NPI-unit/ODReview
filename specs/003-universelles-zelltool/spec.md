# 003 Universelles Zell-Tool: Anforderungen

Stand 10.12.2026. Ergebnis des Brainstormings mit Finn (Fragen 1 bis 16). Baut auf
`specs/001-zellplattform/spec.md` auf und ersetzt dort, wo es widerspricht. Was mit **Vorschlag**
markiert ist, hat Claude festgelegt und Finn noch nicht ausdrücklich bestätigt.

## Ziel

ODReview wird vom OD-Messgerät zu einem allgemeinen Werkzeug für Zellbilder: Objekte finden (ein
oder mehrere Modelle), labeln (frei oder an Messwerte gekoppelt), messen (Form, Größe, OD als ein
Baustein unter mehreren), mit mehreren Reviewern, verständlichen Einstellungen und einer
Feedback-Schleife, die aus den eigenen Entscheidungen lernt.

**Warum:** Bisher wurde subjektiv entschieden (positiv/negativ). Misst man zugleich die OD, lassen
sich subjektive Urteile mit echten Zahlen vergleichen und Schwellen begründen. Das Werkzeug soll
viele Varianten durchspielen können, ohne für jede neu programmiert zu werden.

**Nicht-Ziele:** Erythrozyten (eigene App ErysReview). Server, Konten oder Cloud. Eigene Formeln
für Messgrößen. Nachtrainieren von Erkennungsmodellen in der App (nur vorbereitet).

**Daran wäre es gescheitert:** Einstellungen, die man ohne Erklärung nicht versteht. Ein Ablauf,
der nicht zeigt, was wirklich läuft. Still verworfene Objekte. Reviewer, die einander
überschreiben.

## Entscheidungen

### 1 Objekte
- Ein Objekttyp pro Studie, heute nur **Kern**.
- Datenmodell: jedes Objekt hat einen **Typ** und optional **gehört zu** (Elternobjekt), damit
  Kern + Zelle verknüpft später ohne Umbau der Daten möglich ist. Die Oberfläche zeigt vorerst
  einen Typ.
- **Bilder sind auch Objekte** (Typ „Bild“) und können Labels tragen (siehe 7).

### 2 Messgrößen
- Fester **Katalog von Messbausteinen**, pro Studie ein- und ausschaltbar. Keine eigenen Formeln.
- Aus der Kontur: Fläche, Umfang, Durchmesser (flächengleicher Kreis), Radius, lange und kurze
  Achse, Rundheit, Solidity. Mit Bild: OD (mittel, summiert; braucht I₀ und Färbung),
  Helligkeit pro Kanal.
- Intern ist jeder Baustein ein Modul mit derselben Schnittstelle: Name, Einheit, was er braucht
  (Kontur, Bild, I₀, Vergrößerung), Rechenfunktion. Neue Größe = wenige Zeilen.
- Einheiten in µm/µm², sobald die Vergrößerung bekannt ist, sonst Pixel mit Hinweis.
- Fehlt einem Baustein eine Voraussetzung, sagt er es (z. B. „OD braucht I₀-Felder“).

### 2a Radialprofil und Knick (Nachtrag 10.12.2026)
- Messbaustein **„Radialprofil und Knick“**: OD-Profil vom Rand nach innen in festen Schritten
  (0,5 µm, ohne Vergrößerung 1 px); die bisherigen 5 relativen Ringe bleiben für die Anzeige.
- **Knick** = krasser Abfall der Kurve nach außen; der Teil innerhalb ist der innere Kreis.
  Ziel: Segmentierungsfehler erkennen (Kontur mit Hintergrundsaum).
- Erkennungsart in den Einstellungen wählbar, **Standard: steilste Stelle** (B); weiter: Abfall
  unter einen Anteil der Kernmitte (A), A mit Mindestbreite (C).
- Schwelle **relativ**: „Abfall um mehr als X % der OD der Kernmitte pro µm“, Standard 30 %.
  Leitplanken für alle Arten: Außensaum ≥ 1 µm und ≤ 40 % des Radius, sonst kein Knick.
  Standardwerte werden vor Festlegung am Blind-Satz geprüft.
- Was bei Knick passiert, ist eine Einstellung: **nur markieren**, **automatisch kürzen** oder
  **im Review entscheiden**. Jederzeit änderbar, auch nach dem Labeln; der Export rechnet neu.
  Eine Einzelentscheidung im Review geht der Einstellung vor.
- **Kürzen = Kontur gleichmäßig nach innen schrumpfen** um die Breite des Saums (Form bleibt),
  kein Kreis. Alle Messbausteine rechnen dann mit der gekürzten Kontur.
- Review: markierte Kerne in den normalen Runden, innerer Rand gestrichelt, Profil mit Knick im
  Inspektor; Entscheidung „kürzen“ (Taste T, unter DECIDE) oder „Kontur behalten“ (gilt beim
  Bestätigen ohne Wahl); Filter „markierte Konturen“ in der Liste.
- Export: beide Fassungen (OD und Form ganz / gekürzt), welche zählt und warum (Einstellung oder
  Entscheidung), Saumbreite.
- I₀-Felder bleiben, wo sie sind; Kürzen verschiebt sie nicht (Grundsatz II).

### 3 Labels
- Immer und getrennt: **Existenz** (Kern / kein Kern / unsicher). Sie entscheidet, was gezählt wird.
- Darüber **Label-Gruppen** (z. B. „Ki67: positiv/negativ“, „0/1+/2+/3+“). Datenmodell: mehrere
  Gruppen pro Studie; Oberfläche: eine Gruppe als Standard, weitere in den Einstellungen.
- Eine Gruppe kann an eine Messgröße gekoppelt sein (**Regel**, z. B. positiv wenn OD ≥ 0,1).
- Pro Gruppe und Objekt werden **Regelwert und Urteil getrennt** gespeichert; der Export enthält
  beide und ihre Übereinstimmung. Zweck: Schwellen aus subjektiven Urteilen ableiten.
- Schalter **„Blind labeln“ pro Studie**: Regelwert und Messwerte sind beim Labeln ausgeblendet und
  erst nach dem Abschließen sichtbar.

### 4 Modelle und Review
- Beliebig viele Erkennungsmodelle einschaltbar, in einer **Rangfolge**. Mit einem Modell verhält
  sich alles wie heute.
- **Zusammenführen nach Rangfolge:** überlappende Objekte werden ein Objekt, die Kontur kommt vom
  ranghöchsten Modell; jedes Objekt merkt sich, welche Modelle es gefunden haben.
- **Runden nach Übereinstimmung:** Runde 1 = gefunden von ≥ N Modellen (N einstellbar, Standard 2),
  Runde 2 = nur von einem Modell (Kontrastbild als Anzeige), Runde 3 = ganzes Bild mit Stift. Mit
  einem Modell entfällt Runde 2. Anzahl der Runden einstellbar.
- Befund aus der Blind-Prüfung (R1k): Übereinstimmung trennt dunkel von blass, nicht richtig von
  falsch (nur ft: 59 blasse Kerne; nur InstanSeg: 60 Objekte, alle falsch). Deshalb:
- **Prüfmodell nur bewertend:** Kern-Wahrscheinlichkeit pro Objekt, sortiert innerhalb der Runden.
  Nichts wird still verworfen; unter einer Schwelle höchstens **sichtbar ausgeblendet**
  („60 ausgeblendet, zeigen“). In der Oberfläche heißt es „Kern-Wahrscheinlichkeit, gelernt aus
  deinen Entscheidungen“, mit Datum und Anzahl Kerne des letzten Lernens.
- Die Merkmale des Prüfmodells beziehen sich auf die eingeschalteten Modelle mit Namen, nicht auf
  „die Studien-Segmentierung“ (heute meint „dab“ inzwischen ft).

### 5 Feedback-Schleife
- In der App lernt zunächst nur das **Prüfmodell**: Knopf „Aus meinen Entscheidungen lernen“ an
  der Station Kern-Wahrscheinlichkeit; die App schlägt es nach genug neuen Entscheidungen vor
  („40 neue Entscheidungen seit dem letzten Lernen“).
- Vor Übernahme Vergleich alt gegen neu auf zurückgelegten Bildern; Übernahme nur per Klick;
  Versionen zurückschaltbar (001: FR-014 bis FR-016).
- Gelernt wird nur aus **Endergebnissen** (nach Konfliktrunde), nie aus strittigen Einzelurteilen.
- **Vorbereitet, nicht gebaut:** Nachtrainieren von Erkennungsmodellen (wie ft). Datenmodell und
  Export der Trainingsdaten so, dass es später ein weiterer Schalter wird.

### 6 Mehrere Reviewer und Pakete
- Rollen: **Besitzer** (legt die Studie fest, verschickt, führt zusammen, lässt lernen) und
  **Reviewer** (labelt, zeichnet, kommentiert).
- Nach dem Verschicken ändert nur der Besitzer Studien-Einstellungen. Reviewer sehen die
  Stationsfenster schreibgeschützt („festgelegt von Finn, Version 3“). Jede Änderung = neue
  Studienversion; die App zeigt, welche Pakete veraltet sind.
- **Review-Key** pro Reviewer (z. B. „Anna, R-7F3K“); jede Entscheidung trägt ihren Absender.
- Studien-Einstellungen sind **digital unterschrieben** (Technik wie Lizenz/Update in ErysReview).
  Veränderungen werden erkannt und angezeigt, nicht verhindert.
- Pakete nach der Segmentierung enthalten Konturen, Kandidaten und Kontrastbilder; Reviewer
  brauchen weder Modell noch GPU. Das Paket nennt Modelle mit Name und Version. **Vorschlag**
- Bilder werden über Name und Prüfsumme erkannt; der Pfad ist lokal. Beim Öffnen eines Pakets
  fragt die App einmal, wo die Bilder liegen, oder sie liegen im Paket. **Vorschlag**
- **Konfliktrunde:** nach dem Zusammenführen sieht der Besitzer nur strittige Objekte, das
  Mehrheitsurteil ist vorausgewählt. Export: Einzelurteile, Endergebnis, Kappa.
- Bei „blind“ sieht kein Reviewer die Urteile der anderen; der Besitzer erst in der Konfliktrunde.

### 7 Bildqualität
- Label-Gruppe **„Bildqualität“** an Bildern, in der Station Labels ein- und ausschaltbar: gut / eingeschränkt / unbrauchbar, mit Grund
  (unscharf, Artefakt, Färbung, Anschnitt, frei) und Notiz.
- **Unbrauchbar = ausgeblendet:** bleibt in Studie und Ordner, zählt in keiner Auswertung, in der
  Bilder-Leiste ausgegraut, Filter „ausgeblendete zeigen“, jederzeit rückgängig.
- **Eingeschränkt** zählt mit, im Export markiert.
- Jeder Reviewer darf direkt ausblenden; Abweichungen laufen über die Konfliktrunde.
- Ersetzt „Sort out…“ (verschiebt heute Dateien in `…-aussortiert`). Bedienung: Rechtsklick in
  der Bilder-Leiste, Taste im Bild-Fenster (z. B. Q). **Vorschlag**

### 8 Oberfläche
- **Ablauf = feste Kette** mit einzeln abschaltbaren Stationen:
  Bilder → Erkennung → Kern-Wahrscheinlichkeit → Review → Labels → Messen → Export.
  **Der Ablauf legt fest, was gelabelt und was gebraucht wird** (Finn): Label-Gruppen, Regeln,
  Bildqualität und blind/sichtbar in der Station Labels; Messgrößen in der Station Messen.
  Was eine Wahl voraussetzt, schaltet die Kette selbst dazu und zeigt es an: wer OD einschaltet,
  bekommt I₀-Felder und Färbung als Teil von Messen; wer eine Regel auf eine Messgröße legt,
  schaltet diese Messgröße mit ein. Was keine Wahl braucht, bleibt aus und erscheint nicht in
  Review, Inspektor und Export.
  Jede Karte zeigt den echten Stand (Modelle, Fortschritt, eingeschaltete Messgrößen) und
  aktualisiert sich nach jeder Änderung. Klick öffnet ein **eigenes Stationsfenster**. Kein freier
  Graph-Editor mehr; der Graph bleibt nur Speicherformat.
- **Zwei Einstellungsbereiche:**
  - **Lokal** (Einstellungen-Fenster, dieser Rechner): Sprache, Hell/Dunkel, Konturfarben,
    Panels, Tasten, Bilder-Leiste (Gruppieren, Filter, an/aus), Pfade zu Bildern und Modellen.
  - **Studie** (Stationsfenster im Ablauf, wandert im Paket): alles, was findet, labelt oder misst,
    dazu Name und Vorlage.
  - ⌘K findet jede Einstellung. Ändert eine Einstellung Ergebnisse, sagt das Fenster vor dem
    Speichern, welche Bilder betroffen sind (001: FR-020).
- **Inspektor** zeigt nur das ausgewählte Objekt: Labels pro Gruppe (Regelwert, Urteil; bei blind
  verdeckt), Messgrößen, gefunden von, Kern-Wahrscheinlichkeit, für den Besitzer alle Urteile.
  Keine Einstellungen. **Vorschlag**
- **Bilder-Leiste:**
  - Gruppiert nach **Proband** (Rolle aus dem Dateinamen) mit Fortschritt pro Gruppe; ohne Rolle
    flache Liste. Einstellbar: keine, eine oder zwei Rollen; Filter alle / offen / Konflikte;
    Leiste aus.
  - **Nächstes offenes Bild** per Knopf und Taste (z. B. N), zuerst im selben Probanden.
  - Am Ende eines Probanden **automatisch weiter** zum nächsten, mit Hinweis „P2ME02R2 fertig“.
    Ausgeblendete Bilder zählen nicht.
  - Mit dem Pfeil ganz einklappbar auf einen Streifen mit Proband und Fortschritt.
- Bild-Fenster bleibt, wie es ist.

### 9 Export
Pro Objekt: alle eingeschalteten Messgrößen, pro Label-Gruppe Regelwert und Urteil, Einzelurteile
der Reviewer, Endergebnis, gefunden von, Kern-Wahrscheinlichkeit. Pro Bild: Qualität, Grund, von
wem. Pro Bild, Proband und Gruppe: Zählungen, Anteile, Kappa. **Vorschlag**

### 9a Rohdaten bleiben vollständig (Nachtrag 10.12.2026)
Damit die getane Arbeit später vollständig ausgewertet werden kann, auch mit neuen Schwellen:
- Jede automatische Entscheidung speichert den **stetigen Wert**, die Schwelle wird erst beim
  Lesen angewendet: Kern-Wahrscheinlichkeit, Knick-Steilheit (% pro µm) und Saumbreite,
  Messwert hinter jeder Regel. Kein gespeichertes „ja/nein“ ohne den Wert dahinter.
- **Nichts wird verworfen:** alle Vorschläge aller Modelle, auch ausgeblendete und abgelehnte,
  mit `found_by` und Wert.
- **Jedes Einzelurteil** mit Absender und Zeit, auch überschriebene (`changed_from`).
- **Herkunft** pro Wert: App-, Studien- und Modellversionen, Einstellungen (Grundsatz II).

Später möglich, nicht jetzt gebaut: Register der stellbaren Größen, Versuchsprotokoll,
Bayes-Optimierung von Schwellen und Rangfolge, Kalibrierung der Kern-Wahrscheinlichkeit. Sie
arbeiten auf diesen Rohdaten und lassen sich ohne Verlust nachrüsten, sinnvoll erst mit deutlich
mehr gelabelten Bildern als dem Blind-Satz (7 Bilder, 130 Kerne).

### 10 Kompatibilität
Studien und Review-Dateien von 0.11 werden gelesen und umgewandelt (001: FR-023). Heutige
Entscheidungen werden dem Besitzer als Reviewer zugeordnet; heutige OD-Klassen werden zu einer
Label-Gruppe mit Regel. **Vorschlag**

## Reihenfolge (Vorschlag, nicht bestätigt)
1. Bilder-Leiste (schneller Gewinn, hängt kaum am Datenmodell)
2. Datenmodell: Objekt mit Typ/gehört zu, Label-Gruppen mit Regelwert und Urteil, Absender,
   Messkatalog, Bildqualität, Umwandlung alter Dateien
3. Ablauf als feste Kette, Stationsfenster, zwei Einstellungsbereiche
4. Modelle zusammenführen, Runden nach Übereinstimmung, Prüfmodell bewertend
5. Mehrere Reviewer: Pakete, Keys, Signatur, Konfliktrunde, Kappa
6. „Aus meinen Entscheidungen lernen“

## Offen
- Welche Anwendungen außer Ki67-OD als Nächstes kommen (bestimmt, welche Messbausteine zuerst).
- Ab wann „genug neue Entscheidungen“ zum Lernen sind.
- Ob Pakete die Bilder enthalten oder nur verweisen (Größe gegen Bequemlichkeit).
- Wie eine Kontur zwischen Reviewern verglichen wird, wenn beide neu zeichnen (Überlappung als
  dasselbe Objekt?).
