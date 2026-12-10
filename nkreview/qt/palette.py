"""⌘K search (spec 002, E3): commands, images, settings and notes in one list.

Matches English and German, forgives missing letters ("nxt img" finds "Next image") and
puts what was picked last at the top. The window knows nothing about the app: the app
hands it Hits, each with the function that jumps to it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QDialog, QFrame, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QVBoxLayout, QWidget, QHBoxLayout)

from ..i18n import DE, tr

GROUPS = ("Commands", "Images", "Settings", "Notes")
PER_GROUP = 6                 # rows per group while typing; the empty field shows the recent ones


@dataclass
class Hit:
    group: str                # one of GROUPS
    title: str                # English; shown through tr()
    run: Callable[[], None]
    sub: str = ""             # small grey text: folder, page, image name
    keys: str = ""            # shortcut shown on the right
    words: list[str] = field(default_factory=list)   # more text to match (note text, German)

    @property
    def id(self) -> str:
        return f"{self.group}|{self.title}|{self.sub}"


def score(query: str, text: str) -> float | None:
    """Higher is better; None = no match. Whole words beat word starts beat scattered letters."""
    q, t = query.lower().strip(), text.lower()
    if not q:
        return 0.0
    if q in t:
        i = t.index(q)
        return 100 - min(i, 40) + (20 if i == 0 or not t[i - 1].isalnum() else 0)
    # every word of the query must be found, each as a subsequence of the text
    total = 0.0
    for w in q.split():
        if w in t:
            total += 30; continue
        pos, gaps = -1, 0
        for ch in w:
            nxt = t.find(ch, pos + 1)
            if nxt < 0:
                return None
            gaps += nxt - pos - 1 if pos >= 0 else 0
            pos = nxt
        total += max(1.0, 20 - gaps)
    return total


def rank(hits: list[Hit], query: str, recent: list[str]) -> list[Hit]:
    """The hits to show, grouped in GROUPS order; recent ones first in their group."""
    rec = {k: len(recent) - i for i, k in enumerate(recent)}
    if not query.strip():
        return sorted((h for h in hits if h.id in rec), key=lambda h: -rec[h.id])
    scored = []
    for h in hits:
        texts = [h.title, tr(h.title), DE.get(h.title, ""), h.sub, *h.words]
        s = max((v for v in (score(query, x) for x in texts if x) if v is not None), default=None)
        if s is not None:
            scored.append((s + 15 * (h.id in rec), h))
    out = []
    for g in GROUPS:
        best = sorted((x for x in scored if x[1].group == g), key=lambda x: -x[0])[:PER_GROUP]
        out += [h for _, h in best]
    return out


class Palette(QDialog):
    """A search field over a list; Enter runs the chosen hit, Esc closes."""

    def __init__(self, parent: QWidget, hits: list[Hit], recent: list[str]):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setObjectName("palette")
        self.hits, self.recent, self.chosen = hits, recent, None
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
        self.field = QLineEdit(objectName="paletteField")
        self.field.setPlaceholderText(tr("Search commands, images, settings, notes"))
        self.field.textChanged.connect(self._fill)
        self.field.installEventFilter(self)
        v.addWidget(self.field)
        self.list = QListWidget(objectName="paletteList")
        self.list.itemActivated.connect(self._run)
        self.list.itemClicked.connect(self._run)
        v.addWidget(self.list, 1)
        self.foot = QLabel(tr("↑↓ to choose, Enter to open, Esc to close"), objectName="caption")
        self.foot.setContentsMargins(14, 6, 14, 8)
        v.addWidget(self.foot)
        self.resize(640, 460)
        if parent is not None:
            g = parent.window().geometry()
            self.move(g.x() + (g.width() - self.width()) // 2, g.y() + 90)
        self._fill("")

    def _fill(self, query: str) -> None:
        self.list.clear()
        shown = rank(self.hits, query, self.recent)
        group = None
        for h in shown:
            head = tr("Recent") if not query.strip() else tr(h.group)
            if head != group:
                group = head
                it = QListWidgetItem(); it.setFlags(Qt.NoItemFlags)
                lab = QLabel(head.upper(), objectName="paletteHead")
                it.setSizeHint(lab.sizeHint())
                self.list.addItem(it); self.list.setItemWidget(it, lab)
            it = QListWidgetItem(); it.setData(Qt.UserRole, h)
            self.list.addItem(it)
            row = self._row(h)
            it.setSizeHint(row.sizeHint().expandedTo(QSize(0, 32)))
            self.list.setItemWidget(it, row)
        if not shown:
            it = QListWidgetItem(); it.setFlags(Qt.NoItemFlags)
            lab = QLabel(tr("Nothing found") if query.strip() else tr("Type to search"), objectName="paletteHead")
            it.setSizeHint(lab.sizeHint()); self.list.addItem(it); self.list.setItemWidget(it, lab)
        self._step(+1, start=-1)

    def _row(self, h: Hit) -> QWidget:
        w = QWidget(); r = QHBoxLayout(w); r.setContentsMargins(10, 5, 10, 5); r.setSpacing(10)
        t = QLabel(tr(h.title)); t.setAttribute(Qt.WA_TransparentForMouseEvents)
        r.addWidget(t)
        if h.sub:
            s = QLabel(h.sub, objectName="caption"); s.setAttribute(Qt.WA_TransparentForMouseEvents)
            r.addWidget(s)
        r.addStretch(1)
        if h.keys:
            k = QLabel(h.keys, objectName="kbd"); k.setAttribute(Qt.WA_TransparentForMouseEvents)
            r.addWidget(k)
        return w

    def _step(self, d: int, start: int | None = None) -> None:
        i = self.list.currentRow() if start is None else start
        n = self.list.count()
        for _ in range(n):
            i += d
            if not 0 <= i < n:
                return
            if self.list.item(i).data(Qt.UserRole) is not None:
                self.list.setCurrentRow(i); return

    def eventFilter(self, obj, e):
        if obj is self.field and e.type() == e.Type.KeyPress:
            if e.key() in (Qt.Key_Down, Qt.Key_Up):
                self._step(+1 if e.key() == Qt.Key_Down else -1); return True
            if e.key() in (Qt.Key_Return, Qt.Key_Enter):
                self._run(self.list.currentItem()); return True
        return super().eventFilter(obj, e)

    def _run(self, it) -> None:
        h = it.data(Qt.UserRole) if it is not None else None
        if h is None:
            return
        self.chosen = h
        self.accept()


def reveal(root: QWidget, text: str) -> None:
    """Scroll to the field labelled `text` inside `root` and put the cursor in it."""
    from PySide6.QtWidgets import QAbstractButton, QFormLayout, QGroupBox, QScrollArea
    for w in root.findChildren(QWidget):
        own = (w.title() if isinstance(w, QGroupBox) else
               w.text() if isinstance(w, (QLabel, QAbstractButton)) else "")
        if not w.isVisible() or own.replace("&", "").strip().rstrip(":").strip() != text:
            continue
        target = w.buddy() if isinstance(w, QLabel) and w.buddy() else w
        lay = w.parentWidget().layout() if w.parentWidget() else None
        if isinstance(lay, QFormLayout) and target is w:          # a form row: its field is the focus
            r, _role = lay.getWidgetPosition(w)
            item = lay.itemAt(r, QFormLayout.FieldRole) if r >= 0 else None
            if item is not None and item.widget() is not None:
                target = item.widget()
        elif lay is not None and target is w and isinstance(w, QLabel):   # label beside its field
            for k in range(lay.indexOf(w) + 1, lay.count()):
                nxt = lay.itemAt(k).widget()
                if nxt is not None and nxt.focusPolicy() != Qt.NoFocus:
                    target = nxt; break
        p = w.parentWidget()
        while p is not None and not isinstance(p, QScrollArea):
            p = p.parentWidget()
        if p is not None:
            p.ensureWidgetVisible(w, 40, 80)
        target.setFocus(Qt.OtherFocusReason)
        return
