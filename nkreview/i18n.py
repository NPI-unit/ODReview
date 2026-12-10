"""Interface language: English (default) or German (constitution 1.1.0, FR-024).

Texts are written in English in the code and passed through tr(); the German
table below maps the English text to its German one. A text without an entry
stays English, so a missing translation never breaks a window.

    from nkreview.i18n import tr
    QLabel(tr("Preview on sample image"))
    tr("{n} images", n=139)
"""

from __future__ import annotations

import json

from .paths import app_support_dir

LANGUAGES = {"en": "English", "de": "Deutsch"}
DEFAULT = "en"

DE = {
    # workflow editor (mockup "ODReview Studie als Workflow", 07.12.2026)
    "Study setup": "Studie einrichten",
    "Made with an older workflow: decisions kept, contours may differ.":
        "Mit einem älteren Ablauf erstellt: Entscheidungen bleiben, Konturen können abweichen.",
    "Done": "Fertig",
    "Open study": "Studie öffnen",
    "Preview on sample image": "Vorschau am Beispielbild",
    "Preview": "Vorschau",
    "Cancel": "Abbrechen",
    "Sample": "Beispiel",
    "Add a step": "Schritt hinzufügen",
    "Search steps": "Schritte suchen",
    "Takes": "Nimmt",
    "Gives": "Gibt",
    "new": "neu",
    "Coming soon": "Bald verfügbar",
    "Later": "Später",
    "{n} images": "{n} Bilder",
    "{n} nuclei": "{n} Kerne",
    "{n} cells": "{n} Zellen",
    "{n} candidates": "{n} Kandidaten",
    "{n} rows": "{n} Zeilen",
    "Steps preview on one sample image. Processing happens in the review window.":
        "Schritte zeigen eine Vorschau an einem Beispielbild. Verarbeitet wird im Review-Fenster.",
    "Start from": "Starten mit",
    "Nuclei OD, as today": "Kern-OD, wie bisher",
    "Two-stage detection": "Zweistufige Erkennung",
    "Replace the steps with this template?": "Die Schritte durch diese Vorlage ersetzen?",
    "Select a step to set it up. The + on a step's output adds a step or a branch.":
        "Einen Schritt wählen, um ihn einzustellen. Das + am Ausgang eines Schritts fügt einen Schritt oder einen Abzweig hinzu.",
    "Step is on": "Schritt ist an",
    "Remove step": "Schritt entfernen",
    "Not previewed": "Noch keine Vorschau",
    "Previewed": "Vorschau da",
    "Updates at once": "Aktualisiert sofort",
    "Preview running on {name}": "Vorschau läuft an {name}",
    "Preview {p} %, step {step}": "Vorschau {p} %, Schritt {step}",
    "Preview done.": "Vorschau fertig.",
    "Stopped.": "Abgebrochen.",
    "1 folder": "1 Ordner",
    "{n} folders": "{n} Ordner",
    "Study Setup…": "Studie einrichten…",
    "Name, language, groups and classification of this study.": "Name, Sprache, Gruppen und Klassifizierung dieser Studie.",
    "Sidebar and Labels": "Seitenleiste und Beschriftung",
    "How images are grouped in the main window, per study.": "Wie Bilder im Hauptfenster gruppiert werden, pro Studie.",
    "Templates": "Vorlagen",
    "Save this study's scheme and settings for the next experiment.":
        "Schema und Einstellungen dieser Studie fürs nächste Experiment speichern.",
    "Appearance": "Darstellung",
    "How contours look in the image. For every study, saved right away; no value changes.":
        "Wie Konturen im Bild aussehen. Für jede Studie, sofort gespeichert; kein Messwert ändert sich.",
    "Images and Names": "Bilder und Namen",
    "Image folders and how file names are read.": "Bildordner und wie Dateinamen gelesen werden.",
    "How nuclei or cells are found in the image.": "Wie Kerne oder Zellen im Bild gefunden werden.",
    "Stains and Background I₀": "Färbung und Hintergrund I₀",
    "Which stain the OD counts, and the brightness it is measured against.":
        "Welche Färbung die OD zählt und gegen welche Helligkeit gemessen wird.",
    "Analysis": "Auswertung",
    "Cut-offs used in the tables.": "Schwellen für die Tabellen.",
    "Study": "Studie",
    "App": "App",
    "Moves to Study setup": "Zieht in „Studie einrichten“ um",
    "Moves to the step “{step}” in File → Study Setup… once that step is built. Until then it is set here.":
        "Zieht in den Schritt „{step}“ unter Datei → Studie einrichten… um, sobald es ihn gibt. Bis dahin wird es hier eingestellt.",
    "Objective and Detect nuclei": "Objektiv und Kerne erkennen",
    "I₀ fields and Measure OD": "I₀-Felder und OD messen",
    "Measure OD and Export": "OD messen und Export",
    "Give the study a name.": "Gib der Studie einen Namen.",
    "Add at least one image folder.": "Füge mindestens einen Bildordner hinzu.",
    "The segmentation settings changed – run File › Segmentation … afterwards. Save?":
        "Die Segmentierungs-Einstellungen haben sich geändert – danach Datei › Segmentierung … ausführen. Speichern?",
    "Study name:": "Name der Studie:",
    "Language:": "Sprache:",
    "The language is for the whole app and saved right away. Windows opened afterwards use it.":
        "Die Sprache gilt für die ganze App und wird sofort gespeichert. Danach geöffnete Fenster nutzen sie.",
    # steps
    "Propose": "Vorschlagen",
    "Detect nuclei": "Kerne erkennen",
    "Classify": "Klassifizieren",
    "Images": "Bilder",
    "Objective": "Objektiv",
    "Contrast": "Kontrast",
    "Segmentation": "Segmentierung",
    "Merge": "Zusammenführen",
    "Check": "Prüfen",
    "Review": "Review",
    "I₀ fields": "I₀-Felder",
    "Unmix": "Entmischen",
    "Measure OD": "OD messen",
    "Export": "Export",
    "Summary": "Zusammenfassung",
    # study settings that remain
    "Settings": "Einstellungen",
    "General": "Allgemein",
    "Name": "Name",
    "Language": "Sprache",
    "Template": "Vorlage",
    "Groups": "Gruppen",
    "Sidebar": "Seitenleiste",
    "Display": "Anzeige",
    # steps (T054)
    "{n} fields": "{n} Felder",
    "As in the study": "Wie in der Studie",
    "Study segmentation": "Segmentierung der Studie",
    "InstanSeg, original image": "InstanSeg, Originalbild",
    "Cellpose 3 nuclei, enhanced": "Cellpose 3 nuclei, verstärkt",
    "InstanSeg, enhanced": "InstanSeg, verstärkt",
    "Cellpose 3 nuclei, fine-tuned": "Cellpose 3 nuclei, nachtrainiert",
    "Per cell": "Pro Zelle",
    "Per image": "Pro Bild",
    "Model": "Modell",
    "Denoise": "Entrauschen",
    "Checker": "Prüfmodell",
    "Rounds": "Runden",
    "Edge margin (px)": "Randabstand (px)",
    "Fields": "Felder",
    "Fields per cell or image": "Felder pro Zelle oder Bild",
    "Field size (px)": "Feldgröße (px)",
    "Ring from (px)": "Ring ab (px)",
    "Ring to (px)": "Ring bis (px)",
    "Size limits of the study": "Größengrenzen der Studie",
    # spec 002: panels
    "Main": "Hauptleiste",
    "Image": "Bild",
    "Workflow": "Ablauf",
    "Inspector": "Inspektor",
    "Reset Layout": "Anordnung zurücksetzen",
    # spec 002: ⌘K search
    "Search": "Suchen",
    "Search commands, images, settings, notes": "Befehle, Bilder, Einstellungen, Notizen suchen",
    "↑↓ to choose, Enter to open, Esc to close": "↑↓ wählen, Enter öffnen, Esc schließen",
    "Recent": "Zuletzt",
    "Commands": "Befehle",
    "Notes": "Notizen",
    "Nothing found": "Nichts gefunden",
    "Type to search": "Tippen zum Suchen",
    "comment": "Kommentar",
    "Approve nucleus": "Kern bestätigen",
    "Reject nucleus": "Kern verwerfen",
    "Mark as unsure": "Als unsicher markieren",
    "Next nucleus": "Nächster Kern",
    "Next image": "Nächstes Bild",
    "Previous image": "Voriges Bild",
    "Fit image to window": "Bild einpassen",
    "Split view": "Geteilte Ansicht",
    "Note for this nucleus": "Notiz zu diesem Kern",
    "Image reviewed": "Bild fertig",
    "Undo": "Rückgängig",
    "Choose Study…": "Studie wählen…",
    "Settings…": "Einstellungen…",
    # spec 002: workflow panel
    "1 change not applied": "1 Änderung nicht übernommen",
    "{n} changes not applied": "{n} Änderungen nicht übernommen",
    "Apply": "Übernehmen",
    "Discard": "Verwerfen",
    "Workflow applied.": "Ablauf übernommen.",
    "The workflow has changes that are not applied yet.": "Der Ablauf hat Änderungen, die noch nicht übernommen sind.",
    "The workflow has changes that were never applied (the app closed unexpectedly). Restore them?":
        "Der Ablauf hat Änderungen, die nie übernommen wurden (die App wurde unerwartet beendet). Wiederherstellen?",
    # nucleus model in the study settings (mockup nuclei-model.html, 10.12.2026)
    "Nucleus model": "Kernmodell",
    "recommended": "empfohlen",
    "Trained on C2C12 Ki67": "Trainiert auf C2C12 Ki67",
    "InstanSeg (general)": "InstanSeg (allgemein)",
    "Cellpose 3 nuclei, retrained on 14 confirmed images (20×). Finds pale nuclei far more often.":
        "Cellpose 3 nuclei, nachtrainiert auf 14 bestätigten Bildern (20×). Findet blasse Kerne viel öfter.",
    "Not trained for this stain. For other cell lines or stains.":
        "Nicht für diese Färbung trainiert. Für andere Zelllinien oder Färbungen.",
    "Model file or Cellpose 3 missing on this computer.": "Modelldatei oder Cellpose 3 fehlt auf diesem Rechner.",
    "All nuclei": "Alle Kerne",
    "Pale nuclei": "Blasse Kerne",
    "Wrong proposals": "Fehlvorschläge",
    "{a} of {b}": "{a} von {b}",
    "Reference test set: 16 images the model never saw.": "Referenz-Prüfteil: 16 Bilder, die das Modell nie gesehen hat.",
    "Trained for 20× C2C12 Ki67 brightfield. On other stains or magnifications check a few images first.":
        "Trainiert für 20× C2C12 Ki67 Hellfeld. Bei anderen Färbungen oder Vergrößerungen erst ein paar Bilder prüfen.",
    # panels may leave the main window only when allowed (10.12.2026)
    "Panels": "Bereiche",
    "Allow panels to be dragged out into their own window": "Bereiche als eigenes Fenster herausziehen erlauben",
    "Off: panels move and form tabs inside the main window only. Panels already outside come back.":
        "Aus: Bereiche lassen sich nur im Hauptfenster verschieben und als Tabs anordnen. Bereiche, die schon draußen sind, kommen zurück.",
    # slim study cards (10.12.2026)
    "last opened": "zuletzt geöffnet",
    "{a} of {b} images reviewed": "{a} von {b} Bildern bearbeitet",
    "not opened yet": "noch nicht geöffnet",
    " + {n} more": " + {n} weitere",
    "no folder": "kein Ordner",
    # drag and drop images or folders (10.12.2026)
    "Drop images or folders": "Bilder oder Ordner ablegen",
    "Hide Sidebar": "Seitenleiste ausblenden",
    "Show Sidebar": "Seitenleiste einblenden",
    "Next Open Image": "Nächstes offenes Bild",
    "Go": "Gehe zu",
    "All images are finished.": "Alle Bilder sind fertig.",
    "{old} finished. Continuing with {new}.": "{old} fertig. Weiter mit {new}.",
    "Continuing with {new}.": "Weiter mit {new}.",
    "{names} finished and not shown.": "{names} fertig und nicht angezeigt.",
    "Show all images": "Alle Bilder zeigen",
    "Trim": "Kürzen",
    "Trim (T)": "Kürzen (T)",
    "Keep Contour (T)": "Kontur behalten (T)",
    "Pale seam at the edge. T trims the contour.": "Blasser Saum am Rand. T kürzt die Kontur.",
    "Pale seam {w} µm wide, OD rises {s} % of the centre per µm (threshold {t} %).":
        "Blasser Saum {w} µm breit, OD steigt um {s} % der Mitte pro µm (Schwelle {t} %).",
    "Whole": "Ganz",
    "Trimmed": "Gekürzt",
    "Area": "Fläche",
    "Mark only": "Nur markieren",
    "Trim automatically": "Automatisch kürzen",
    "Decide in the review": "Im Review entscheiden",
    "Counts: {v}, study setting “{a}”. Your choice here wins.":
        "Zählt: {v}, Studien-Einstellung „{a}“. Deine Wahl hier gilt.",
    "trimmed": "gekürzt",
    "whole": "ganz",
    "Hidden until the image is finished (blind study)": "Verdeckt, bis das Bild abgeschlossen ist (Blind-Studie)",
    "No knee at this nucleus.": "Dieser Kern hat keinen Knick.",
    "knee": "Knick",
    "Knee": "Knick",
    "knee, trimmed": "Knick, gekürzt",
    "Marked contours": "Markierte Konturen",
    "Image Quality…": "Bildqualität …",
    "Image Quality of {name}": "Bildqualität von {name}",
    "Good": "Gut",
    "Limited": "Eingeschränkt",
    "Unusable": "Unbrauchbar",
    "Limited…": "Eingeschränkt …",
    "Unusable…": "Unbrauchbar …",
    "Counts.": "Zählt.",
    "Counts, marked in the export.": "Zählt, im Export markiert.",
    "Hidden: stays in the study and folder, counts nowhere. Undo any time.":
        "Ausgeblendet: bleibt in Studie und Ordner, zählt nirgends. Jederzeit rückgängig.",
    "Blurred": "Unscharf",
    "Artefact": "Artefakt",
    "Staining": "Färbung",
    "Cut edge": "Schnittrand",
    "Other": "Anderes",
    "Reason": "Grund",
    "Note (optional)": "Notiz (optional)",
    "Save": "Speichern",
    "Unusable: {r}. Change with Q.": "Unbrauchbar: {r}. Ändern mit Q.",
    "Unusable. Change with Q.": "Unbrauchbar. Ändern mit Q.",
    "Back": "Zurück",
    "Add images": "Bilder hinzufügen",
    "Add {n} images to “{study}”": "{n} Bilder zu „{study}“ hinzufügen",
    "{n} folder(s) dropped": "{n} Ordner abgelegt",
    "Link the folders – the images stay where they are": "Ordner verknüpfen – die Bilder bleiben, wo sie sind",
    "Copy the images into a study folder": "Bilder in einen Ordner der Studie kopieren",
    "The study reads these folders already.": "Die Studie liest diese Ordner schon.",
    "A folder keeps its name and sub-folders. Images whose name is already there are skipped, nothing is overwritten. The originals stay.":
        "Ein Ordner behält Namen und Unterordner. Bilder, deren Name schon da ist, werden übersprungen, nichts wird überschrieben. Die Originale bleiben.",
    "Add": "Hinzufügen",
    "Copying images …": "Bilder werden kopiert …",
    "Stop": "Anhalten",
    "Copying {a} of {b}: {name}": "Kopiere {a} von {b}: {name}",
    "No images in what was dropped (tif, png, jpg, bmp).": "Im Abgelegten sind keine Bilder (tif, png, jpg, bmp).",
    "Copying stopped: {e}": "Kopieren abgebrochen: {e}",
    "{a} copied, {b} skipped (name already there){c}.": "{a} kopiert, {b} übersprungen (Name schon vorhanden){c}.",
    ", stopped early": ", vorzeitig angehalten",
    "⚠ Linking “{folder}” makes the study read all {n} images in it and its sub-folders, not only the dropped ones.":
        "⚠ Wenn du „{folder}“ verknüpfst, liest die Studie alle {n} Bilder darin und in den Unterordnern, nicht nur die abgelegten.",
    # K computes the enhanced view on request (10.12.2026)
    "Preparing the enhanced view … about 5 s, once per image.": "Kontrastansicht wird vorbereitet … etwa 5 s, einmal pro Bild.",
    "Enhanced contrast": "Kontrastansicht",
}

TABLES = {"de": DE}


def _file():
    return app_support_dir() / "app.json"


def language() -> str:
    """The chosen language (app-wide, in app.json), 'en' if none or unknown."""
    try:
        lang = json.loads(_file().read_text("utf-8")).get("language", DEFAULT)
    except (OSError, ValueError):
        lang = DEFAULT
    return lang if lang in LANGUAGES else DEFAULT


_current = None


def set_language(lang: str) -> None:
    """Store the choice; windows built afterwards use it (open ones keep their texts)."""
    global _current
    if lang not in LANGUAGES:
        raise ValueError(f"Unknown language {lang!r}")
    try:
        d = json.loads(_file().read_text("utf-8"))
    except (OSError, ValueError):
        d = {}
    d["language"] = lang
    _file().parent.mkdir(parents=True, exist_ok=True)
    _file().write_text(json.dumps(d, indent=2), "utf-8")
    _current = lang


def tr(text: str, **fmt) -> str:
    global _current
    if _current is None:
        _current = language()
    out = TABLES.get(_current, {}).get(text, text)
    return out.format(**fmt) if fmt else out
