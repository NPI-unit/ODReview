"""Comment circles as a short discussion (decided 2026-12-10).

A circle in Review.marks is {"x", "y", "r", "text", "thread"}; each thread entry is
{"by": name, "uid": account id, "at": ISO time or None, "text", "edited": ISO time (only once edited)}.
"text" stays the first entry's text, so 0.11 and the search still read something.
Anyone may delete any entry; only its author (same uid) may edit it."""

from __future__ import annotations

import getpass
import hashlib
import platform


def whoami() -> tuple[str, str]:
    """(full name of the computer account, 12-character id of account and computer)."""
    user = getpass.getuser()
    uid = hashlib.sha256(f"{user}@{platform.node()}".encode()).hexdigest()[:12]
    name = user
    try:
        import pwd
        name = pwd.getpwnam(user).pw_gecos.split(",")[0].strip() or user
    except (ImportError, KeyError):
        pass                    # shortcut: Windows shows the login name; the installer will ask for the real one
    return name, uid


def thread(mark: dict) -> list:
    if "thread" not in mark:
        text = mark.get("text", "")
        mark["thread"] = [{"by": "", "uid": "", "at": None, "text": text}] if text.strip() else []
    return mark["thread"]


def _sync(mark: dict) -> None:
    t = thread(mark)
    mark["text"] = t[0]["text"] if t else ""


def is_own(entry: dict, uid: str) -> bool:
    return bool(uid) and entry.get("uid") == uid


def add(mark: dict, text: str, name: str, uid: str, now: str) -> None:
    thread(mark).append({"by": name, "uid": uid, "at": now, "text": text})
    _sync(mark)


def edit(mark: dict, i: int, text: str, uid: str, now: str) -> bool:
    e = thread(mark)[i]
    if not is_own(e, uid):
        return False
    e.update(text=text, edited=now)
    _sync(mark)
    return True


def delete(mark: dict, i: int) -> None:
    del thread(mark)[i]
    _sync(mark)


def all_text(mark: dict) -> str:
    return "\n".join(e["text"] for e in thread(mark))
