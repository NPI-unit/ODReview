<!--
Sync Impact Report
- Version: 1.0.0 → 1.1.0 (07.12.2026): Oberfläche Englisch und Deutsch umschaltbar statt nur
  Englisch (Wunsch beim Workflow-Mockup). Betroffen: spec.md FR-024, tasks.md Phase 8.
- Version: (Vorlage) → 1.0.0, erste Fassung
- Neue Grundsätze: I Erkennung wird gemessen, II Messwerte bleiben unverfälscht,
  III Mensch entscheidet, IV Gemeinsame Basis mit ErysReview, V Lokal und einfach
- Neue Abschnitte: Technischer Rahmen, Arbeitsweise, Governance
- Offene Punkte: keine Platzhalter übrig
-->

# ODReview Constitution

## Core Principles

### I. Erkennung wird gemessen

Die Kernerkennung ist der Kern der App. Jede Änderung an Vorverarbeitung, Modellen, Prüfstufe
oder Schwellen MUSS an einem festen, von Hand annotierten Referenzsatz gemessen werden: gefundene
Kerne (auch blasse), falsche Vorschläge, Konturgüte. Die Zahlen stehen im Commit oder im
Änderungsprotokoll. Eine Änderung, die den Referenzsatz verschlechtert, wird nicht übernommen.
Einstellungen werden nie an denselben Bildern gewählt und bewertet, an denen sie getestet werden.

**Begründung:** Im Test vom 03.12.2026 sah jede Variante an einem Bild gut aus; ohne festen
Referenzsatz bleibt unklar, ob eine Änderung hilft.

### II. Messwerte bleiben unverfälscht

OD wird immer am Originalbild gemessen. Anzeige, Kontrastverstärkung und Vorverarbeitung für die
Erkennung verändern keinen Messwert. Jeder exportierte Wert trägt App-Version, Pipeline,
Modellversion und Parameter. Gleiche Eingabe und gleiche Einstellungen liefern dieselben Werte.
Eine Bearbeitung in einem Bild (z. B. eine neu gezeichnete Kontur) darf die Messwerte anderer
Zellen nicht unbemerkt verschieben; I₀-Felder bleiben fest, bis jemand sie bewusst neu setzt.

**Begründung:** Im Test hat eine neue Kontur I₀ des ganzen Bildes um 6 Graustufen verschoben,
mehr als die Positiv-Schwelle.

### III. Mensch entscheidet

Algorithmen schlagen vor, die Nutzerin bzw. der Nutzer entscheidet. Jeder automatische Vorschlag
ist als solcher sichtbar, lässt sich verwerfen und rückgängig machen. Nur bestätigte Kerne gehen
in Zählungen und Zusammenfassungen. Jede Entscheidung im Review wird gespeichert und darf als
Trainingsbeispiel dienen.

### IV. Gemeinsame Basis mit ErysReview

Aussehen, Einstellungsfenster, Hintergrundaufgaben, Installer, Update, Beta-Kanal, Lizenz und
Deinstallation kommen aus einer mit ErysReview geteilten Basis und werden nicht ein zweites Mal
geschrieben. Fachlogik (Erkennung, Messung, Klassifizierung, Review) liegt in Modulen ohne
Qt-Abhängigkeit und ist ohne Oberfläche testbar.

### V. Lokal und einfach

Die App läuft offline auf einem Laborrechner. Bilder und Ergebnisse bleiben neben den Bildern; es
gibt keinen Server. Neue Abhängigkeiten nur, wenn sie eine Anforderung erfüllen, die sich sonst
nicht erfüllen lässt. Funktionen, nach denen niemand gefragt hat, werden nicht gebaut.

## Technischer Rahmen

- Python 3.12, Oberfläche PySide6 (Qt), macOS (Apple Silicon und Intel) und Windows.
- Oberfläche Englisch (Standard) und Deutsch umschaltbar, Texte aus einem Wörterbuch; Farben nur
  aus den Design-Tokens, jede Ansicht hell und dunkel geprüft.
- Kein „·“ als Trenner in Oberflächentexten.
- Rechenteil (PyTorch, Modelle) wird wie in ErysReview bei Bedarf geladen, nicht mit dem Installer.
- Das Quellcode-Repository ist privat, sobald Lizenzprüfung und kompilierte Releases gelten.

## Arbeitsweise

- Vor jeder sichtbaren Änderung ein Mockup mit echten Beispielbildern (hell und dunkel) als
  Artifact; gebaut wird nach Freigabe.
- Jede Fachfunktion bekommt Tests ohne Oberfläche; Erkennungsänderungen zusätzlich den
  Referenzsatz-Lauf (Grundsatz I).
- Versionen nach Semantic Versioning, Betas als `-betaN`; jede Version mit Eintrag im CHANGELOG.
- Studien und Review-Dateien älterer Versionen werden gelesen und, falls nötig, mit Sicherung
  migriert, nie stillschweigend verworfen.

## Governance

Diese Grundsätze gehen allen anderen Absprachen im Projekt vor. Änderungen an ihnen werden hier
eingetragen, mit Begründung und neuer Versionsnummer (MAJOR: Grundsatz gestrichen oder umgedeutet,
MINOR: Grundsatz oder Abschnitt neu, PATCH: Klarstellung). Jeder Plan (`/speckit-plan`) prüft
sich im Abschnitt „Constitution Check“ gegen diese Grundsätze; eine Abweichung braucht eine
schriftliche Begründung im Plan.

**Version**: 1.1.0 | **Ratified**: 2026-12-07 | **Last Amended**: 2026-12-07
