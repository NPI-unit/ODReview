# Startfenster und Startprotokoll (Design, kurz)

**Warum:** Nach dem Doppelklick auf ODReview.app auf dem Desktop erscheint lange nichts. Finn will sofort ein Zeichen, dass die App startet, wie bei ErysReview.

**Ziele:** Startbild direkt nach dem Doppelklick. Es zeigt Symbol, Name, Version und den aktuellen Schritt. Jeder Start schreibt mit, wie lange die Schritte dauern.
**Nicht-Ziele:** Den Start selbst schneller machen. Das kommt erst, wenn das Protokoll zeigt, was bremst.
**Darf nicht:** den Start verhindern. Scheitert das Startbild, startet die App ohne es. Es darf kein Fenster schwarz bleiben (siehe ErysReview 7a6f364): das Bild wird nach jedem Schritt neu gezeichnet.

**Ansätze:**
- ErysReviews `qt/splash.py` übernehmen (QSplashScreen, ein gezeichnetes Bild, nur Qt-Importe). **Gewählt**, weil es dort läuft und beide Apps gleich aussehen sollen.
- Eigenes animiertes Startfenster: verworfen. Die Ereignisschleife ist beim Laden blockiert, also kann sich ohnehin nichts bewegen.
- Erst schneller machen, dann entscheiden: verworfen, weil das ohne Messung Raten wäre.

**Wie:**
- `nkreview/qt/splash.py` übernimmt Farben aus `theme.palette` des gespeicherten Looks und die Sprache aus app.json. Schritte: „Programm wird geladen …“, „Studie wird geöffnet …“, „Fenster wird aufgebaut …“.
- `__main__.py` zeigt das Bild vor `from .qt.app import main` und übergibt es an `main(splash)`.
- Das Protokoll schreibt `start: <schritt> <sekunden>` in die vorhandene Logdatei (`log_to_file`).

**Dem Bauenden überlassen:** die genaue Stelle, an der „Studie wird geöffnet“ gezeigt wird (in `MainWindow.__init__` vor `open_study`).
