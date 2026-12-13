"""Comment circles as a short discussion (decided 2026-12-10).

Run: .venv/bin/python tests/test_comments.py
"""

import helpers  # noqa: F401,E402  (first: temp HOME/APPDATA, Qt offscreen; never the real app data)
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nkreview import comments as cm


def test_old_single_text_becomes_the_first_entry_with_time_unknown():
    m = {"x": 1, "y": 2, "r": 30, "text": "look here"}
    t = cm.thread(m)
    assert t == [{"by": "", "uid": "", "at": None, "text": "look here"}]
    assert cm.thread({"x": 1, "y": 2, "r": 30, "text": ""}) == []


def test_add_edit_own_only_delete_any_and_text_kept_for_old_readers():
    m = {"x": 1, "y": 2, "r": 30, "text": "old"}
    cm.add(m, "mine", "Finn D", "u1", "2026-12-10T14:03:00")
    cm.add(m, "theirs", "Boyi", "u2", "2026-12-10T14:05:00")
    assert [e["text"] for e in m["thread"]] == ["old", "mine", "theirs"] and m["text"] == "old"
    assert cm.is_own(m["thread"][1], "u1") and not cm.is_own(m["thread"][0], "u1")   # unknown author: not mine
    assert cm.edit(m, 1, "mine, changed", "u1", "2026-12-10T15:00:00")
    assert m["thread"][1]["edited"] == "2026-12-10T15:00:00" and m["thread"][1]["text"] == "mine, changed"
    assert not cm.edit(m, 2, "hijacked", "u1", "2026-12-10T15:00:00") and m["thread"][2]["text"] == "theirs"
    cm.delete(m, 0)
    assert m["text"] == "mine, changed"                      # the first entry, for 0.11 and search
    cm.delete(m, 0); cm.delete(m, 0)
    assert m["thread"] == [] and m["text"] == "" and {"x", "y", "r"} <= m.keys()   # the circle stays


def test_who_am_i_is_stable_and_has_a_name():
    name, uid = cm.whoami()
    assert uid == cm.whoami()[1] and len(uid) == 12 and name


def test_number_click_opens_the_card_own_on_the_right_and_it_follows_the_view():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import numpy as np
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QFrame
    from nkreview.qt.comment_card import CommentCard
    from nkreview.qt.view import TOOL_SELECT, ImageView
    QApplication.instance() or QApplication(["test"])
    v = ImageView(); v.resize(800, 600); v.show(); v.set_pixmap(np.zeros((1000, 1000, 3), np.uint8))
    v.set_tool(TOOL_SELECT); v._apply_view(300, 300, 0.5)
    mark = {"x": 300.0, "y": 300.0, "r": 40.0, "text": "old"}
    cm.add(mark, "mine", "Finn D", "u1", "2026-12-10T14:03:00")
    v.set_marks([mark])
    hits = []; v.markClicked.connect(hits.append)
    QTest.mouseClick(v.viewport(), Qt.LeftButton, Qt.NoModifier, v.badge_point(0))
    assert hits == [0]                                     # the number opens it, even with Select
    sent = []
    card = CommentCard(v, sent.append, None, None, None, lambda k: None)
    card.show_for(0, mark, "u1")
    tiles = card.findChildren(QFrame, "commentTile")
    own = [t for t in tiles if t.property("own")]
    other = [t for t in tiles if not t.property("own")]
    assert len(own) == 1 and len(other) == 1
    assert own[0].mapTo(card, own[0].rect().topLeft()).x() > other[0].mapTo(card, other[0].rect().topLeft()).x()
    x0 = card.x(); v._apply_view(250, 300, 0.5); card.place()
    assert card.x() != x0                                  # follows the pan
    g = card.grip; at = g.rect().center(); x1, y1 = card.x(), card.y()
    QTest.mousePress(g, Qt.LeftButton, Qt.NoModifier, at)
    QTest.mouseMove(g, at + QPoint(60, 40))
    QTest.mouseRelease(g, Qt.LeftButton, Qt.NoModifier, at + QPoint(60, 40))
    assert (card.x(), card.y()) == (x1 + 60, y1 + 40)       # moved by its grip
    card.place()
    assert (card.x(), card.y()) == (x1 + 60, y1 + 40)       # and stays there when the view redraws
    card.editor.setPlainText("  new one "); card.b_send.click()
    assert sent == ["new one"] and card.editor.toPlainText() == ""
    QTest.keyClick(card, Qt.Key_Escape)
    assert not card.isVisible() and not card.link.isVisible()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok   ", name)
